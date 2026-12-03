"""The AzDirectory scan pipeline.

One scan does four things:

1. read the curated seed list and the auto-discovery queries,
2. ask GitHub for the repositories and their releases,
3. classify every release asset (platform / architecture / format),
4. write the catalogue (``data/``) and the discovery state.

The pipeline is incremental: a scan only re-reads the repositories whose
releases may have changed, and it merges the result with the records that are
already in ``data/apps/`` so the catalogue grows over time.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .catalog import build_app_record, compact_record, data_file_name
from .classify import PLATFORM_LABELS
from .config import (
    APPS_DATA_DIR,
    CATALOG_FILE,
    CATEGORIES_FILE,
    DATA_DIR,
    DISCOVERY_FILE,
    DISCOVERY_STATE_FILE,
    META_FILE,
    SEEDS_FILE,
    STATS_FILE,
)
from .github import GitHubClient, GitHubError, RateLimitError

#: How often a repository that was scanned and *not* catalogued is looked at
#: again.  The normal ``rescan_hours`` window keeps the catalogue fresh; this
#: much longer one stops rejected candidates from eating the weekly budget.
REJECTED_RESCAN_HOURS = 24 * 30
from .util import clip, iso_now, load_yaml, read_json, utcnow, write_json


@dataclass
class ScanOptions:
    seeds_file: Path = SEEDS_FILE
    categories_file: Path = CATEGORIES_FILE
    discovery_file: Path = DISCOVERY_FILE
    data_dir: Path = DATA_DIR
    state_file: Path = DISCOVERY_STATE_FILE
    #: Only run the discovery queries whose ``group`` matches (e.g. ``os`` for
    #: the operating-system hunt).  Empty means "every query".
    discovery_group: str = ""
    #: Only run these discovery ids (comma separated).  Empty means "every
    #: query".  Both filters are used together when both are set.
    discovery_ids: str = ""
    #: Walk *every* discovery query of every group in this run instead of the
    #: weekly single-query round-robin.  That is the "grow the catalogue now"
    #: switch: the regular run only ever visits one query, so it can only ever
    #: add a handful of candidates at a time.
    discovery_all: bool = False
    #: Report what would change and leave ``data/`` and the state file alone.
    dry_run: bool = False
    max_repos: int = 500
    max_seconds: int = 2400
    discovery_per_query: int = 100
    rescan_hours: int = 24
    include_prereleases: bool = True
    discover: bool = True
    #: Scan exactly these ``owner/name`` repositories, ignoring the discovery
    #: step, the state file and the rescan age.  A maintainer uses this to
    #: check why one specific project is (not) on the site.
    repos: list[str] = field(default_factory=list)
    verbose: bool = True


@dataclass
class ScanReport:
    scanned: int = 0
    added: int = 0
    updated: int = 0
    removed: int = 0
    skipped: int = 0
    errors: int = 0
    discovered: int = 0
    apps: int = 0
    releases: int = 0
    assets: int = 0
    duration: float = 0.0
    summary: dict[str, Any] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)
    releases: int = 0
    assets: int = 0
    apps: int = 0
    duration: float = 0.0
    messages: list[str] = field(default_factory=list)


def log(options: ScanOptions, message: str) -> None:
    if options.verbose:
        print(message, flush=True)


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #


def load_seeds(path: Path) -> dict[str, dict[str, Any]]:
    """Return ``{owner/repo: {category: ..., tags: [...]}}``."""
    payload = load_yaml(path) or {}
    entries = payload.get("repos", payload if isinstance(payload, list) else [])
    seeds: dict[str, dict[str, Any]] = {}
    for entry in entries or []:
        if isinstance(entry, str):
            entry = {"repo": entry}
        if not isinstance(entry, dict):
            continue
        repo = (entry.get("repo") or "").strip()
        if not repo or "/" not in repo:
            continue
        seeds[repo.lower()] = {
            "category": entry.get("category"),
            "tags": list(entry.get("tags") or []),
            # A seed may pin the display name ("rancher/os" -> "RancherOS"),
            # which the repository name alone could not produce.
            "name": entry.get("name"),
        }
    return seeds


def load_discovery_queries(path: Path) -> list[dict[str, Any]]:
    payload = load_yaml(path) or {}
    queries = payload.get("queries", []) or []
    result: list[dict[str, Any]] = []
    for index, query in enumerate(queries):
        if isinstance(query, str):
            query = {"q": query}
        if not isinstance(query, dict) or not query.get("q"):
            continue
        result.append(
            {
                "id": query.get("id") or f"query-{index}",
                "q": query["q"],
                "sort": query.get("sort", "stars"),
                #: Queries can be grouped ("os" for the operating system hunt),
                #: so a workflow can run only the part it cares about.
                "group": str(query.get("group") or ""),
            }
        )
    return result


def selected_queries(
    queries: list[dict[str, Any]], *, group: str = "", ids: str = "",
) -> list[dict[str, Any]]:
    """Filter the discovery queries for this run.

    Empty ``group`` and empty ``ids`` mean "every query".  A group such as
    ``os`` selects the queries that hunt for operating systems, which is what
    the manual ``scan-os.yml`` workflow uses.
    """
    wanted_ids = {item.strip() for item in (ids or "").split(",") if item.strip()}
    wanted_group = (group or "").strip()
    if not wanted_ids and not wanted_group:
        return queries
    chosen: list[dict[str, Any]] = []
    for query in queries:
        if wanted_ids and query["id"] not in wanted_ids:
            continue
        if wanted_group and query.get("group") != wanted_group:
            continue
        chosen.append(query)
    return chosen


def load_categories(path: Path) -> list[dict[str, Any]]:
    payload = load_yaml(path) or {}
    categories = payload.get("categories", []) or []
    return [entry for entry in categories if isinstance(entry, dict) and entry.get("slug")]


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #


def load_state(path: Path) -> dict[str, Any]:
    state = read_json(path, default=None)
    if not isinstance(state, dict):
        state = {}
    state.setdefault("repos", {})            # repo -> metadata
    state.setdefault("query_cursor", 0)
    state.setdefault("query_runs", {})
    state.setdefault("runs", 0)
    state.setdefault("last_run", None)
    state.setdefault("last_success", None)
    return state


# --------------------------------------------------------------------------- #
# Scan
# --------------------------------------------------------------------------- #


def release_fingerprint(releases: Iterable[dict[str, Any]]) -> str:
    """Cheap fingerprint used to detect changed releases."""
    parts = []
    for release in releases:
        assets = ",".join(sorted(asset.get("name", "") for asset in release.get("assets", []) or []))
        parts.append(f"{release.get('tag_name', '')}:{assets}")
    return str(hash("|".join(sorted(parts))))


def run_scan(client: GitHubClient, options: ScanOptions) -> ScanReport:
    """Run one scan and write the catalogue."""
    started = time.time()
    report = ScanReport()

    seeds = load_seeds(options.seeds_file)
    categories = load_categories(options.categories_file)
    all_queries = load_discovery_queries(options.discovery_file)
    queries = selected_queries(
        all_queries, group=options.discovery_group, ids=options.discovery_ids,
    )
    state = load_state(options.state_file)

    log(options, f"AzDirectory scan - {len(seeds)} seed repositories, {len(queries)} discovery queries")
    log(options, f"GitHub API access: {client.describe_auth()}")

    # ------------------------------------------------------------------ #
    # 1. discovery
    # ------------------------------------------------------------------ #
    discovered_now: list[str] = []
    if options.discover and queries:
        cursor = int(state.get("query_cursor", 0)) % len(queries)
        # A focused run (``--discovery-group os``) walks every selected query
        # so one manual run covers the whole theme; the regular scan keeps its
        # round-robin behaviour of one query per run.
        focused = bool(options.discovery_group or options.discovery_ids or options.discovery_all)
        order = list(range(len(queries)))
        if not focused:
            order = [cursor]
        for index in order:
            query = queries[index]
            log(options, f"discovering with query [{query['id']}] {query['q']}")
            try:
                results = client.search_repositories(
                    query["q"],
                    per_page=min(100, max(10, options.discovery_per_query)),
                    max_pages=1,
                    sort=query.get("sort", "stars"),
                )
                for item in results:
                    full_name = (item.get("full_name") or "").lower()
                    if not full_name or full_name in seeds:
                        continue
                    if full_name in state["repos"] and state["repos"][full_name].get("source") == "discovery":
                        continue
                    if full_name not in discovered_now:
                        discovered_now.append(full_name)
                report.discovered = len(discovered_now)
                log(options, f"  discovered {len(discovered_now)} new candidate repositories so far")
            except (GitHubError, RateLimitError) as exc:
                report.messages.append(f"discovery failed: {exc}")
                log(options, f"  discovery failed: {exc}")
            state.setdefault("query_runs", {})[query["id"]] = int(state.get("query_runs", {}).get(query["id"], 0)) + 1
            state["query_cursor"] = (index + 1) % len(queries)

    # ------------------------------------------------------------------ #
    # 2. build the work list
    # ------------------------------------------------------------------ #
    known_repos: dict[str, dict[str, Any]] = state["repos"]
    now = utcnow().timestamp()

    # Load already-catalogued apps so we can skip them entirely - the weekly
    # update run should only hunt for *new* repositories, not re-examine the
    # ones that are already on the site.
    apps_dir = options.data_dir / "apps"
    apps_dir.mkdir(parents=True, exist_ok=True)
    existing: dict[str, dict[str, Any]] = {}
    for path in sorted(apps_dir.glob("*.json")):
        record = read_json(path)
        if isinstance(record, dict) and record.get("id"):
            existing[record["id"].lower()] = record

    def is_due(entry: dict[str, Any]) -> bool:
        last = float(entry.get("scanned_at") or 0)
        return (now - last) > options.rescan_hours * 3600

    def rejected_grace_passed(entry: dict[str, Any]) -> bool:
        """A repository that was checked and dropped is looked at again only
        once every ``REJECTED_RESCAN_HOURS``.

        Without this the weekly budget is spent on the few hundred projects
        that were visited once and never published a downloadable file - they
        are checked again and again, while repositories that were never visited
        at all wait behind them in the queue.
        """
        last = float(entry.get("scanned_at") or 0)
        return (now - last) > REJECTED_RESCAN_HOURS * 3600

    worklist: list[tuple[str, str]] = []  # (repo, source)
    for repo in sorted(seeds):
        if repo.lower() in existing:
            continue                      # already on the site - ignore
        worklist.append((repo, "seed"))
    for repo in sorted(discovered_now):
        if repo.lower() in existing:
            continue                      # already on the site - ignore
        worklist.append((repo, "discovery"))
    for repo, entry in sorted(known_repos.items()):
        if repo in seeds or repo in discovered_now:
            continue
        if repo.lower() in existing:
            continue                      # already on the site - ignore
        if entry.get("in_catalog"):
            continue                      # catalogued somewhere else already
        if is_due(entry) and (entry.get("has_releases") or rejected_grace_passed(entry)):
            worklist.append((repo, entry.get("source", "discovery")))

    # An explicit ``--repos`` list replaces the work list completely: no
    # discovery, no rescan window, no "already on the site" shortcut.  It is
    # the tool for "why is this project missing?".
    forced = [name.strip().lower() for name in options.repos if name.strip()]
    if forced:
        unique: list[str] = []
        for repo in forced:
            if repo not in unique:
                unique.append(repo)
        worklist = [(repo, "forced") for repo in unique]
        log(options, f"scanning {len(worklist)} requested repositories ...")
    else:
        # Prioritise seeds, then never-rescanned repositories.  Operating-system
        # seeds come first inside the seeds: the OS hunt workflow has a small
        # repository budget, and it should spend it on distributions rather than
        # on candidates that have already been rejected once.
        def priority(repo: str) -> int:
            seed = seeds.get(repo, {})
            if seed.get("category") == "operating-systems":
                return 0
            return 1

        worklist.sort(key=lambda item: (item[1] != "seed", priority(item[0]), item[0]))

    if len(worklist) > options.max_repos:
        log(options, f"work list truncated to {options.max_repos} repositories ({len(worklist)} candidates)")
        worklist = worklist[: options.max_repos]

    log(options, f"scanning {len(worklist)} repositories ...")

    # ------------------------------------------------------------------ #
    # 3. scan
    # ------------------------------------------------------------------ #
    apps_dir = options.data_dir / "apps"
    apps_dir.mkdir(parents=True, exist_ok=True)

    seen_repos: set[str] = set()
    for repo, source in worklist:
        if time.time() - started > options.max_seconds:
            report.messages.append("time budget reached, stopping early")
            log(options, "time budget reached, stopping the scan early")
            break
        if repo in seen_repos:
            continue
        seen_repos.add(repo)

        try:
            meta = client.get_repo(repo)
            releases = client.list_releases(repo, max_pages=2)
        except GitHubError as exc:
            if getattr(exc, "status", None) == 404:
                known_repos.pop(repo, None)
                existing.pop(repo, None)
                report.skipped += 1
                continue
            report.errors += 1
            report.messages.append(f"{repo}: {exc}")
            log(options, f"  ! {repo}: {exc}")
            continue
        except Exception as exc:  # never let one repository break the whole scan
            report.errors += 1
            report.messages.append(f"{repo}: unexpected error: {exc}")
            log(options, f"  ! {repo}: unexpected error: {exc}")
            continue

        report.scanned += 1
        fingerprint = release_fingerprint(releases)
        previous = known_repos.get(repo, {})
        changed = previous.get("fingerprint") != fingerprint

        if not changed and repo in existing and source != "seed":
            known_repos[repo] = {
                **previous,
                "scanned_at": now,
                "fingerprint": fingerprint,
                "stars": int(meta.get("stargazers_count") or 0),
                "source": source,
            }
            # Nothing changed in the releases, but the repository metadata may
            # have (stars, description, topics).
            record = existing[repo]
            record["stars"] = int(meta.get("stargazers_count") or 0)
            record["forks"] = int(meta.get("forks_count") or 0)
            record["watchers"] = int(meta.get("subscribers_count") or 0)
            record["open_issues"] = int(meta.get("open_issues_count") or 0)
            record["description"] = clip(meta.get("description") or "", 400)
            record["topics"] = list(meta.get("topics") or [])
            record["tags"] = sorted(set(record["topics"]) | set(seeds.get(repo, {}).get("tags") or []))
            record["icon_url"] = f"https://github.com/{meta.get('owner', {}).get('login', '')}.png?size=200"
            continue

        seed_info = seeds.get(repo, {})
        record = build_app_record(
            meta,
            releases,
            seed_category=seed_info.get("category"),
            seed_tags=seed_info.get("tags"),
            seed_name=seed_info.get("name"),
        )

        known_repos[repo] = {
            "source": source,
            "scanned_at": now,
            "fingerprint": fingerprint,
            "stars": int(meta.get("stargazers_count") or 0),
            "has_releases": bool(releases),
            "in_catalog": bool(record),
        }

        if record is None:
            if repo in existing:
                existing.pop(repo, None)
                report.removed += 1
            log(options, f"  - {repo}: no downloadable software, not catalogued")
            continue

        log(options, f"  + {repo}: {record['name']} ({record['assets_count']} binary files)")

        report.releases += len(record["releases"])
        report.assets += record["assets_count"]
        if repo in existing:
            report.updated += 1
        else:
            report.added += 1
        existing[repo] = record

    # ------------------------------------------------------------------ #
    # 4. write the catalogue
    # ------------------------------------------------------------------ #
    # A repository can be renamed on GitHub.  The old name and the new name
    # then both point at the same releases, so the catalogue is deduplicated
    # by the canonical repository id.
    deduplicated: dict[str, dict[str, Any]] = {}
    for record in existing.values():
        key = str(record.get("id", "")).lower()
        current = deduplicated.get(key)
        if current is None:
            deduplicated[key] = record
            continue
        candidate_rank = (record.get("releases_count", 0), record.get("stars", 0), record.get("assets_count", 0))
        current_rank = (current.get("releases_count", 0), current.get("stars", 0), current.get("assets_count", 0))
        if candidate_rank > current_rank:
            deduplicated[key] = record

    records = list(deduplicated.values())
    records.sort(key=lambda item: (-item.get("stars", 0), item.get("id", "").lower()))

    # A dry run reports what would change and leaves data/ untouched, so the
    # workflow input of the same name does what it promises.
    if options.dry_run:
        log(options, f"dry run: {len(records)} applications would be written, "
                     f"{report.added} of them new")
        report.apps = len(records)
        report.duration = time.time() - started
        report.summary = catalogue_summary(records)
        return report

    # Remove stale files.
    keep = {data_file_name(record["id"]) for record in records}
    for path in sorted(apps_dir.glob("*.json")):
        if path.name not in keep:
            path.unlink(missing_ok=True)

    for record in records:
        write_json(apps_dir / data_file_name(record["id"]), record, indent=1)

    compact = [compact_record(record) for record in records]
    write_json(CATALOG_FILE, compact)

    stats = build_stats(records)
    write_json(STATS_FILE, stats)

    meta_payload = {
        "generated_at": iso_now(),
        "generator": "AzDirectory",
        "version": "1.0.0",
        "apps": len(records),
        "categories": categories,
        "platforms": {key: value for key, value in PLATFORM_LABELS.items()},
        "source_repository": "https://github.com/TheGreatAzizi/AzDirectory",
    }
    write_json(META_FILE, meta_payload)

    state["runs"] = int(state.get("runs", 0)) + 1
    state["last_run"] = iso_now()
    state["last_success"] = iso_now()
    state["repos"] = known_repos
    write_json(options.state_file, state)

    report.apps = len(records)
    report.duration = time.time() - started
    report.summary = catalogue_summary(records)
    return report


def catalogue_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts the scanner prints at the end of a run."""

    def grouped(key: str) -> dict[str, int]:
        values: dict[str, int] = {}
        for record in records:
            for value in record.get(key) or []:
                values[value] = values.get(value, 0) + 1
        return dict(sorted(values.items()))

    return {
        "apps": len(records),
        "platforms": grouped("platforms"),
        "formats": grouped("formats"),
        "categories": grouped("category"),
        "stats": build_stats(records),
    }


def build_stats(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate statistics for the dashboard."""
    by_platform: dict[str, int] = {}
    by_format: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_arch: dict[str, int] = {}
    by_language: dict[str, int] = {}
    by_license: dict[str, int] = {}
    total_downloads = 0
    total_assets = 0
    total_releases = 0

    for record in records:
        total_downloads += record.get("total_downloads", 0)
        total_assets += record.get("assets_count", 0)
        total_releases += record.get("releases_count", 0)
        for platform in record.get("platforms", []):
            by_platform[platform] = by_platform.get(platform, 0) + 1
        for file_format in record.get("formats", []):
            by_format[file_format] = by_format.get(file_format, 0) + 1
        category = record.get("category", "other")
        by_category[category] = by_category.get(category, 0) + 1
        for arch in record.get("arches", []):
            by_arch[arch] = by_arch.get(arch, 0) + 1
        language = record.get("language") or "Other"
        by_language[language] = by_language.get(language, 0) + 1
        license_name = record.get("license") or "Unknown"
        by_license[license_name] = by_license.get(license_name, 0) + 1

    return {
        "generated_at": iso_now(),
        "apps": len(records),
        "releases": total_releases,
        "assets": total_assets,
        "total_downloads": total_downloads,
        "by_platform": dict(sorted(by_platform.items(), key=lambda item: -item[1])),
        "by_format": dict(sorted(by_format.items(), key=lambda item: -item[1])),
        "by_category": dict(sorted(by_category.items(), key=lambda item: -item[1])),
        "by_arch": dict(sorted(by_arch.items(), key=lambda item: -item[1])),
        "by_language": dict(sorted(by_language.items(), key=lambda item: -item[1])[:40]),
        "by_license": dict(sorted(by_license.items(), key=lambda item: -item[1])[:40]),
    }
