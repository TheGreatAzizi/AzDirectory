"""Turn raw GitHub repositories + releases into catalog entries.

The output of this module is what the website renders:

* ``data/apps/<slug>.json`` - the full record of one application, including
  every release and every classified asset.
* ``data/catalog.json``     - a compact list of every application, used by the
  browser UI (search, filters, sorting) without loading the full records.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from .classify import (
    KIND_ARCHIVE,
    KIND_DISK_IMAGE,
    KIND_EXECUTABLE,
    KIND_INSTALLER,
    KIND_PACKAGE,
    KIND_SCRIPT,
    PLATFORM_LABELS,
    classify_asset,
    format_label,
)
from .config import (
    CATEGORY_DEFINITIONS,
    DESCRIPTION_CATEGORY_KEYWORDS,
    FALLBACK_CATEGORY_KEYWORDS,
    TOPIC_CATEGORY_MAP,
)
from .util import app_slug, clip, normalize_url, repo_slug

#: Kinds that make a release genuinely useful for an end user.  Bootable
#: installation media counts too: an OS image is exactly what a visitor of a
#: release directory is looking for when they want to install something.
STRONG_KINDS = {
    KIND_EXECUTABLE, KIND_INSTALLER, KIND_PACKAGE, KIND_SCRIPT, KIND_ARCHIVE, KIND_DISK_IMAGE,
}

#: Number of releases kept in the full record.
MAX_RELEASES = 30

#: How many releases older than the newest one that ships a file are still
#: kept in the full record.  A project such as ``jellyfin/jellyfin`` stopped
#: attaching files six years ago but publishes one empty maintenance tag after
#: another: keeping the newest 30 *releases* would then drop the last release
#: that actually carried a download and lose the project completely.  The
#: stored window therefore starts at the newest release with files and runs
#: for this many entries.
MAX_RELEASES_BEYOND_LATEST = 29

#: The newest releases keep the full asset metadata (platform, architecture,
#: kind, download link and counter).  Older releases keep only the file names
#: plus a release level platform/format summary - the download link of an old
#: file is always ``<release url>/download/<tag>/<file name>``.  Only releases
#: that carry files are counted: empty maintenance tags must not consume the
#: budget, otherwise the release the download matrix points at ends up trimmed.
FULL_ASSET_RELEASES = 3

#: Number of releases shown on the compact catalog entry.
MAX_CATALOG_RELEASES = 3

#: Maximum length of the release notes that are stored.
MAX_BODY_LENGTH = 1200


def pretty_name(repo_name: str) -> str:
    """Turn ``my_cool_app`` into ``my cool app``.

    The original capitalisation of the repository name is kept on purpose.
    Brands such as ``yt-dlp``, ``v2rayN``, ``llama.cpp`` or ``fzf`` only look
    right when they are written the way their author wrote them - turning them
    into ``Yt Dlp`` or ``V2rayn`` would be a lie.
    """
    name = repo_name.strip()
    if not name:
        return repo_name
    if "_" in name:
        name = name.replace("_", " ")
    return name


def infer_category(topics: Iterable[str], description: str, seed_category: str | None = None) -> str:
    """Pick the best matching category for a repository."""
    if seed_category and seed_category in CATEGORY_DEFINITIONS:
        return seed_category

    topics = [t.lower() for t in topics]
    for topic in topics:
        if topic in TOPIC_CATEGORY_MAP:
            return TOPIC_CATEGORY_MAP[topic]

    lowered = (description or "").lower()
    for keyword, category in DESCRIPTION_CATEGORY_KEYWORDS:
        if keyword in lowered:
            return category

    for topic in topics:
        for key, category in TOPIC_CATEGORY_MAP.items():
            if key in topic:
                return category

    for keyword, category in FALLBACK_CATEGORY_KEYWORDS:
        if keyword in lowered:
            return category

    return "other"


def classify_release(release: dict[str, Any], *, context: str = "") -> dict[str, Any]:
    """Classify every asset of one release.

    ``context`` is the ``owner/name`` of the repository; it lets bootable
    installation media inherit the operating system of the project that
    published them (``metal-amd64.iso`` from ``talos-systems/talos``).
    """
    assets: list[dict[str, Any]] = []
    for raw in release.get("assets", []) or []:
        info = classify_asset(
            raw.get("name", ""),
            size=int(raw.get("size") or 0),
            downloads=int(raw.get("download_count") or 0),
            url=raw.get("browser_download_url", ""),
            context=context,
        )
        assets.append(info.to_dict())
    return {
        "tag": release.get("tag_name", ""),
        "name": release.get("name") or release.get("tag_name", ""),
        "published_at": release.get("published_at"),
        "created_at": release.get("created_at"),
        "prerelease": bool(release.get("prerelease")),
        "draft": bool(release.get("draft")),
        "html_url": release.get("html_url", ""),
        "body": clip(release.get("body") or "", MAX_BODY_LENGTH),
        "assets": assets,
    }


def trim_release(release: dict[str, Any]) -> dict[str, Any]:
    """Reduce the size of an older release without losing the file names."""
    assets: list[str] = []
    platforms: list[str] = []
    formats: list[str] = []
    for asset in release.get("assets", []):
        if not asset.get("is_binary"):
            continue
        for platform in asset.get("platforms", []):
            if platform not in platforms:
                platforms.append(platform)
        file_format = asset.get("format", "")
        if file_format not in formats:
            formats.append(file_format)
        assets.append(asset.get("name", ""))
    return {
        "tag": release.get("tag", ""),
        "name": release.get("name", ""),
        "published_at": release.get("published_at"),
        "prerelease": release.get("prerelease", False),
        "html_url": release.get("html_url", ""),
        "platforms": platforms,
        "formats": formats,
        "asset_count": len(assets),
        "assets": assets,
    }


def build_app_record(
    repo: dict[str, Any],
    releases: list[dict[str, Any]],
    *,
    seed_category: str | None = None,
    seed_tags: list[str] | None = None,
    seed_name: str | None = None,
) -> dict[str, Any] | None:
    """Build the full catalog record of one application.

    Returns ``None`` when the repository does not publish any downloadable
    software (source only, no releases, ...).
    """
    full_name = repo.get("full_name", "")
    if not full_name:
        return None

    classified_releases: list[dict[str, Any]] = []
    for release in releases:
        classified = classify_release(release, context=full_name)
        classified_releases.append(classified)

    # Keep the newest releases only - but count from the newest release that
    # actually ships a file.  A repository that replaced its downloads with
    # empty maintenance tags (jellyfin, audiobookshelf, ...) still publishes
    # real software further down its history, and dropping it because the
    # newest 30 tags hold no file would lose the project entirely.
    classified_releases.sort(key=lambda item: item.get("published_at") or "", reverse=True)
    newest_with_files = next(
        (
            index for index, release in enumerate(classified_releases)
            if any(asset.get("is_binary") for asset in release.get("assets", []))
        ),
        None,
    )
    if newest_with_files is None:
        # Nothing downloadable anywhere in the fetched window.
        return None
    window_end = min(
        newest_with_files + MAX_RELEASES_BEYOND_LATEST + 1, len(classified_releases),
    )
    classified_releases = classified_releases[newest_with_files:window_end]

    platforms: set[str] = set()
    formats: set[str] = set()
    arches: set[str] = set()
    platform_formats: dict[str, list[str]] = {}
    platform_arches: dict[str, list[str]] = {}
    binary_count = 0
    total_downloads = 0

    for release in classified_releases:
        for asset in release["assets"]:
            if not asset["is_binary"]:
                continue
            binary_count += 1
            total_downloads += asset.get("downloads", 0)
            formats.add(asset["format"])
            arches.update(asset["arches"])
            for platform in asset["platforms"]:
                if platform == "source":
                    continue
                platforms.add(platform)
                platform_formats.setdefault(platform, [])
                if asset["format"] not in platform_formats[platform]:
                    platform_formats[platform].append(asset["format"])
                for arch in asset["arches"]:
                    platform_arches.setdefault(platform, [])
                    if arch not in platform_arches[platform]:
                        platform_arches[platform].append(arch)

    if binary_count == 0:
        return None

    # A repository that only publishes a single generic archive is not a
    # "software release" we want in the catalog.
    strong = [a for r in classified_releases for a in r["assets"] if a["kind"] in STRONG_KINDS and a["is_binary"]]
    if not strong:
        return None

    latest = classified_releases[0] if classified_releases else None
    first_release = classified_releases[-1] if classified_releases else None

    # The newest release is often an empty tag (a maintenance release without
    # files).  The download matrix has to point at the newest release that
    # actually contains something.
    for release in classified_releases:
        if any(asset.get("is_binary") for asset in release["assets"]):
            latest = release
            break

    topics = list(repo.get("topics") or [])
    tags = sorted(set(topics) | set(seed_tags or []))

    license_info = repo.get("license") or {}
    license_spdx = license_info.get("spdx_id") or ""
    if license_spdx in {"NOASSERTION", "", None}:
        license_spdx = ""

    slug = app_slug(full_name)
    owner_login = repo.get("owner", {}).get("login", "")
    # The repository icon endpoint only works for repositories that actually
    # have a custom icon, the owner avatar always does.
    icon_url = f"https://github.com/{owner_login}.png?size=200" if owner_login else ""
    record: dict[str, Any] = {
        "slug": slug,
        "id": full_name,
        "name": seed_name or pretty_name(repo.get("name") or full_name.split("/")[-1]),
        "repo_name": repo.get("name", ""),
        "owner": owner_login,
        "description": clip(repo.get("description") or "", 400),
        "homepage": normalize_url(repo.get("homepage") or ""),
        "repo_url": repo.get("html_url", f"https://github.com/{full_name}"),
        "owner_avatar": repo.get("owner", {}).get("avatar_url", ""),
        "icon_url": icon_url,
        "stars": int(repo.get("stargazers_count") or 0),
        "forks": int(repo.get("forks_count") or 0),
        "watchers": int(repo.get("subscribers_count") or 0),
        "open_issues": int(repo.get("open_issues_count") or 0),
        "language": repo.get("language") or "",
        "license": license_spdx,
        "topics": topics,
        "tags": tags,
        "category": infer_category(topics, repo.get("description") or "", seed_category),
        "archived": bool(repo.get("archived")),
        "created_at": repo.get("created_at"),
        "updated_at": repo.get("updated_at"),
        "pushed_at": repo.get("pushed_at"),
        "releases_count": len(classified_releases),
        "assets_count": binary_count,
        "total_downloads": total_downloads,
        "platforms": sorted(platforms, key=lambda p: list(PLATFORM_LABELS).index(p) if p in PLATFORM_LABELS else 99),
        "formats": sorted(formats),
        "arches": sorted(arches),
        "platform_formats": {key: sorted(value) for key, value in sorted(platform_formats.items())},
        "platform_arches": {key: sorted(value) for key, value in sorted(platform_arches.items())},
        "latest_release": None,
        "first_release_at": first_release.get("published_at") if first_release else None,
        "last_release_at": latest.get("published_at") if latest else None,
        "releases": classified_releases,
    }

    if latest:
        record["latest_release"] = {
            "tag": latest["tag"],
            "name": latest["name"],
            "published_at": latest["published_at"],
            "prerelease": latest["prerelease"],
            "url": latest["html_url"],
            "assets": latest["assets"],
        }

    # Older releases are trimmed down to the file names and a release level
    # platform/format summary.  Only releases that carry a file spend one of
    # the FULL_ASSET_RELEASES slots: the newest release is always kept in full,
    # because that is the one the download matrix and the release feed point
    # at, and an empty tag in between must not push it out.
    trimmed: list[dict[str, Any]] = []
    full_slots = FULL_ASSET_RELEASES
    for index, release in enumerate(classified_releases):
        carries_files = any(a.get("is_binary") for a in release.get("assets", []))
        if index == 0 or (carries_files and full_slots > 0):
            if index != 0:
                full_slots -= 1
            summary = dict(release)
            summary["platforms"] = sorted(
                {p for a in release["assets"] if a.get("is_binary") for p in a.get("platforms", [])}
            )
            summary["formats"] = sorted(
                {a.get("format", "") for a in release["assets"] if a.get("is_binary")}
            )
            summary["asset_count"] = len([a for a in release["assets"] if a.get("is_binary")])
            trimmed.append(summary)
        else:
            trimmed.append(trim_release(release))
    record["releases"] = trimmed

    return record


#: Fields of the slim record.  This is the shape the browser UI works with, so
#: a field only belongs here when a filter, a sort, a search term, a card or
#: the CSV export actually reads it.  Repository badges, the update timestamp
#: and the release counters are deliberately left behind: they cost about a
#: third of the payload and nothing on the site needs them.
SLIM_FIELDS: tuple[str, ...] = (
    "slug", "id", "name", "description", "category", "platforms", "formats",
    "arches", "stars", "language", "license", "tags", "repo_url", "archived",
    "total_downloads", "last_release_at",
)


def slim_record(record: dict[str, Any]) -> dict[str, Any]:
    """The lean representation used by the browser UI and the list endpoints."""
    return {field: record.get(field) for field in SLIM_FIELDS}


def compact_record(record: dict[str, Any]) -> dict[str, Any]:
    """The compact representation stored in ``data/catalog.json``."""
    latest = record.get("latest_release") or {}
    return {
        "slug": record["slug"],
        "id": record["id"],
        "name": record["name"],
        "description": record["description"],
        "category": record["category"],
        "platforms": record["platforms"],
        "formats": record["formats"],
        "arches": record["arches"],
        "stars": record["stars"],
        "forks": record["forks"],
        "language": record["language"],
        "license": record["license"],
        "tags": record["tags"][:12],
        "repo_url": record["repo_url"],
        "homepage": record["homepage"],
        "icon_url": record["icon_url"],
        "owner_avatar": record["owner_avatar"],
        "archived": record["archived"],
        "releases_count": record["releases_count"],
        "assets_count": record["assets_count"],
        "total_downloads": record["total_downloads"],
        "updated_at": record["updated_at"],
        "last_release_at": record["last_release_at"],
        "latest_tag": latest.get("tag", ""),
        "latest_prerelease": latest.get("prerelease", False),
    }


def data_file_name(full_name: str) -> str:
    """File name used for the per-application JSON file."""
    return f"{repo_slug(full_name)}.json"


def format_names(formats: Iterable[str]) -> list[str]:
    """Human readable format names."""
    return [format_label(item) for item in formats]
