"""A small, caching GitHub REST client.

Only the standard library is used, the client is rate-limit aware and caches
responses on disk so that repeated scans (and the local development loop) stay
cheap.
"""

from __future__ import annotations

import http.client
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .util import utcnow

USER_AGENT = "AzDirectory/1.0 (+https://github.com/TheGreatAzizi/AzDirectory)"


class GitHubError(RuntimeError):
    """Raised for non-recoverable GitHub API problems."""

    def __init__(self, message: str, *, status: int | None = None, url: str | None = None):
        super().__init__(message)
        self.status = status
        self.url = url


class RateLimitError(GitHubError):
    """Raised when the GitHub API rate limit is exhausted."""


class GitHubClient:
    """Minimal GitHub REST client with caching, retries and rate-limit handling."""

    def __init__(
        self,
        token: str | None = None,
        *,
        api_url: str = "https://api.github.com",
        cache_dir: Path | None = None,
        cache_ttl: int = 3600,
        timeout: int = 60,
        max_retries: int = 4,
        verbose: bool = False,
    ) -> None:
        self.token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
        self.api_url = api_url.rstrip("/")
        self.cache_dir = cache_dir
        self.cache_ttl = cache_ttl
        env_timeout = os.environ.get("AZDIR_REQUEST_TIMEOUT")
        self.timeout = int(env_timeout) if env_timeout else timeout
        self.max_retries = max_retries
        self.verbose = verbose
        self.request_count = 0
        self.cache_hits = 0

    # ------------------------------------------------------------------ #
    # Low level
    # ------------------------------------------------------------------ #

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": USER_AGENT,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _cache_path(self, key: str) -> Path | None:
        if not self.cache_dir:
            return None
        import hashlib

        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return self.cache_dir / digest[:2] / f"{digest}.json"

    def _read_cache(self, key: str, ttl: int | None = None) -> Any | None:
        path = self._cache_path(key)
        if not path or not path.exists():
            return None
        ttl = self.cache_ttl if ttl is None else ttl
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if ttl >= 0:
            age = (utcnow().timestamp() - payload.get("cached_at", 0))
            if age > ttl:
                return None
        self.cache_hits += 1
        return payload.get("data")

    def _write_cache(self, key: str, data: Any) -> None:
        path = self._cache_path(key)
        if not path:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"cached_at": utcnow().timestamp(), "key": key, "data": data}, ensure_ascii=False),
            encoding="utf-8",
        )

    def request(self, path: str, params: dict[str, Any] | None = None, *, ttl: int | None = None) -> Any:
        """Perform a GET request against the GitHub API (with cache)."""
        url = f"{self.api_url}/{path.lstrip('/')}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        cache_key = f"GET {url}"

        cached = self._read_cache(cache_key, ttl)
        if cached is not None:
            return cached

        delay = 1.0
        for attempt in range(self.max_retries):
            request = urllib.request.Request(url, headers=self._headers(), method="GET")
            try:
                self.request_count += 1
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = response.read().decode("utf-8", "replace")
                    data = json.loads(body) if body else None
                self._write_cache(cache_key, data)
                return data
            except urllib.error.HTTPError as exc:
                status = exc.code
                remaining = exc.headers.get("X-RateLimit-Remaining")
                reset = exc.headers.get("X-RateLimit-Reset")
                if status == 403 and remaining == "0":
                    wait = self._seconds_until_reset(reset)
                    if wait is not None and wait < 900:
                        if self.verbose:
                            print(f"  rate limit reached, sleeping {wait:.0f}s", flush=True)
                        time.sleep(wait + 1)
                        continue
                    raise RateLimitError(
                        "GitHub API rate limit exhausted. Set a GITHUB_TOKEN secret in the repository "
                        "to raise the limit from 60 to 5000 requests per hour.",
                        status=status,
                        url=url,
                    ) from exc
                if status == 403 or status == 429:
                    # Secondary rate limit: back off and retry.
                    time.sleep(delay + random.random())
                    delay = min(delay * 2, 60)
                    continue
                if status == 404:
                    raise GitHubError(f"not found: {url}", status=status, url=url) from exc
                if 500 <= status < 600:
                    time.sleep(delay + random.random())
                    delay = min(delay * 2, 60)
                    continue
                raise GitHubError(f"HTTP {status} for {url}", status=status, url=url) from exc
            except urllib.error.URLError as exc:
                time.sleep(delay + random.random())
                delay = min(delay * 2, 60)
                if attempt == self.max_retries - 1:
                    raise GitHubError(f"network error for {url}: {exc}", url=url) from exc
            except (TimeoutError, OSError, http.client.HTTPException) as exc:
                # A socket timeout, a dropped connection or an incomplete read:
                # retry with backoff.
                time.sleep(delay + random.random())
                delay = min(delay * 2, 60)
                if attempt == self.max_retries - 1:
                    raise GitHubError(f"network error for {url}: {exc}", url=url) from exc
        raise GitHubError(f"failed after {self.max_retries} attempts: {url}", url=url)

    @staticmethod
    def _seconds_until_reset(reset_header: str | None) -> float | None:
        if not reset_header:
            return None
        try:
            reset_at = float(reset_header)
        except ValueError:
            return None
        return max(0.0, reset_at - utcnow().timestamp())

    # ------------------------------------------------------------------ #
    # High level
    # ------------------------------------------------------------------ #

    def get_repo(self, full_name: str, *, ttl: int | None = None) -> dict[str, Any]:
        """Fetch repository metadata."""
        return self.request(f"repos/{full_name}", ttl=ttl)

    def _release_page(
        self, full_name: str, page: int, per_page: int, ttl: int | None,
    ) -> list[dict[str, Any]] | None:
        """One page of releases, retried with smaller pages when a page is too big.

        A repository such as ``kairos-io/kairos`` publishes dozens of releases,
        each with a long body and dozens of assets; a ``per_page=100`` response
        can then be larger than a single read can survive.  Falling back to a
        smaller page keeps the repository catalogued instead of failing it.
        """
        try:
            batch = self.request(
                f"repos/{full_name}/releases",
                {"per_page": per_page, "page": page},
                ttl=ttl,
            )
        except RateLimitError:
            raise
        except GitHubError as exc:
            if getattr(exc, "status", None) == 404:
                raise
            if per_page <= 30:
                raise
            return self._release_page(full_name, page, 30, ttl)
        return batch if isinstance(batch, list) else None

    def list_releases(self, full_name: str, *, max_pages: int = 3, per_page: int = 100, ttl: int | None = None) -> list[dict[str, Any]]:
        """Fetch the (non-draft) releases of a repository."""
        releases: list[dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            batch = self._release_page(full_name, page, per_page, ttl)
            if not batch:
                break
            releases.extend(item for item in batch if not item.get("draft"))
            if len(batch) < per_page:
                break
        return releases

    def search_repositories(
        self,
        query: str,
        *,
        per_page: int = 100,
        max_pages: int = 1,
        sort: str = "stars",
        order: str = "desc",
        ttl: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search repositories (used by the auto-discovery step)."""
        results: list[dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            payload = self.request(
                "search/repositories",
                {
                    "q": query,
                    "sort": sort,
                    "order": order,
                    "per_page": per_page,
                    "page": page,
                },
                ttl=ttl,
            )
            items = (payload or {}).get("items", [])
            results.extend(items)
            if len(items) < per_page:
                break
        return results

    def rate_limit(self) -> dict[str, Any]:
        """Return the current rate limit status."""
        return self.request("rate_limit", ttl=0) or {}

    def describe_auth(self) -> str:
        """Short description used in log output."""
        return "authenticated" if self.token else "anonymous (60 requests/hour)"
