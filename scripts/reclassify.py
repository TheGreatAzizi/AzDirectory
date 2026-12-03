"""Re-classify the catalogue after a classifier rule change.

The weekly scan only looks at repositories that are not in ``data/apps`` yet,
so a new rule (installation media, for example) never reaches the records that
are already on the site.  This tool walks every stored record, re-runs the
classifier over the stored asset names - no network access - and rewrites the
catalogue exactly the way the scan pipeline does.

    python scripts/reclassify.py [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from azdir.catalog import (  # noqa: E402
    FULL_ASSET_RELEASES,
    compact_record,
    data_file_name,
    infer_category,
)
from azdir.classify import (  # noqa: E402
    PLATFORM_LABELS,
    classify_asset,
)
from azdir.config import APPS_DATA_DIR, CATALOG_FILE, CATEGORIES_FILE, META_FILE, SEEDS_FILE, STATS_FILE  # noqa: E402
from azdir.pipeline import build_stats  # noqa: E402
from azdir.util import clip, iso_now, load_yaml, normalize_url, read_json, write_json  # noqa: E402


def load_seeds(path: Path) -> dict[str, dict[str, Any]]:
    payload = load_yaml(path) or {}
    repos = payload.get("repos", []) or []
    result: dict[str, dict[str, Any]] = {}
    for entry in repos:
        if isinstance(entry, dict) and entry.get("repo"):
            result[str(entry["repo"])] = entry
    return result


def refresh_asset(asset: dict[str, Any], context: str) -> dict[str, Any]:
    """Re-classify one stored asset, keeping its size / download counter."""
    info = classify_asset(
        str(asset.get("name", "")),
        size=int(asset.get("size") or 0),
        downloads=int(asset.get("downloads") or 0),
        url=asset.get("url", ""),
        context=context,
    )
    return info.to_dict()


def asset_summary(names: list[str], context: str) -> dict[str, Any]:
    """Release level summary built from the stored file names."""
    platforms: list[str] = []
    formats: list[str] = []
    for name in names:
        info = classify_asset(name, context=context)
        if not info.is_binary:
            continue
        for platform in info.platforms:
            if platform != "source" and platform not in platforms:
                platforms.append(platform)
        if info.format and info.format not in formats:
            formats.append(info.format)
    formats.sort()
    return {"platforms": platforms, "formats": formats, "asset_count": len(formats)}


def stored_binary_sums(releases: list[dict[str, Any]]) -> tuple[int, int]:
    """(binary assets, downloads) that the stored asset dictionaries provide.

    Releases older than ``FULL_ASSET_RELEASES`` only keep file names, so their
    counters cannot be recomputed - they are carried over unchanged.  The
    difference between the old account and these sums is exactly the part of
    the record that used to live in trimmed releases, which still has to be
    preserved.
    """
    binary = 0
    downloads = 0
    for release in releases:
        for asset in release.get("assets", []):
            if isinstance(asset, dict) and asset.get("is_binary"):
                binary += 1
                downloads += int(asset.get("downloads") or 0)
    return binary, downloads


def reclassify_record(record: dict[str, Any], original: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return a copy of ``record`` with every asset classified again."""
    original = original if original is not None else record
    context = record.get("id", "")
    changed: list[str] = []
    releases: list[dict[str, Any]] = []

    for release in record.get("releases", []):
        raw_assets = release.get("assets", [])
        new_release = {key: value for key, value in release.items() if key not in {
            "assets", "platforms", "formats", "asset_count",
        }}
        if raw_assets and isinstance(raw_assets[0], dict):
            assets = [refresh_asset(asset, context) for asset in raw_assets]
            new_release["assets"] = assets
            new_release["platforms"] = sorted(
                {p for a in assets if a.get("is_binary") for p in a.get("platforms", [])},
            )
            new_release["formats"] = sorted(
                {a["format"] for a in assets if a.get("is_binary")},
            )
            new_release["asset_count"] = len([a for a in assets if a.get("is_binary")])
        else:
            # A trimmed release: only the file names were stored.
            names = [str(name) for name in raw_assets]
            new_release["assets"] = names
            new_release.update(asset_summary(names, context))
        releases.append(new_release)

    ordered = sorted(releases, key=lambda item: item.get("published_at") or "", reverse=True)
    record = {key: value for key, value in record.items() if key not in {
        "platforms", "formats", "arches", "platform_formats", "platform_arches",
        "assets_count", "total_downloads", "releases_count", "releases",
        "latest_release", "last_release_at", "first_release_at",
    }}
    record["releases"] = ordered
    record["releases_count"] = len(ordered)
    record["first_release_at"] = ordered[-1].get("published_at") if ordered else None

    platforms: set[str] = set()
    formats: set[str] = set()
    arches: set[str] = set()
    platform_formats: dict[str, list[str]] = defaultdict(list)
    platform_arches: dict[str, list[str]] = defaultdict(list)
    binary_count = 0
    total_downloads = 0
    trimmed_binary = 0
    for release in ordered:
        for asset in release.get("assets", []):
            if isinstance(asset, dict):
                if not asset.get("is_binary"):
                    continue
                info_platforms = list(asset.get("platforms", []))
                info_arches = list(asset.get("arches", []))
                file_format = asset.get("format", "")
                binary_count += 1
                total_downloads += int(asset.get("downloads") or 0)
            else:
                # Trimmed release: only the file name survived, so the asset is
                # classified again.  Its download counter is unknown.
                info = classify_asset(str(asset), context=context)
                if not info.is_binary:
                    continue
                info_platforms = info.platforms
                info_arches = info.arches
                file_format = info.format
                trimmed_binary += 1
            formats.add(file_format)
            arches.update(info_arches)
            for platform in info_platforms:
                if platform == "source":
                    continue
                platforms.add(platform)
                if file_format not in platform_formats[platform]:
                    platform_formats[platform].append(file_format)
                for arch in info_arches:
                    if arch not in platform_arches[platform]:
                        platform_arches[platform].append(arch)

    record["homepage"] = normalize_url(str(record.get("homepage") or ""))
    record["assets_count"] = binary_count + trimmed_binary
    # Downloads can only be recounted for the releases that still store their
    # asset dictionaries.  Trimmed releases (file names only) contributed a
    # number the scan computed from the full release list, so that part is
    # carried over - but only when the record actually has trimmed releases,
    # otherwise every stored asset is already counted twice.
    trimmed_releases = any(
        release.get("assets") and not isinstance(release["assets"][0], dict)
        for release in ordered
    )
    if trimmed_releases:
        _before_binary, before_downloads = stored_binary_sums(original.get("releases", []))
        carried = max(0, int(original.get("total_downloads") or 0) - before_downloads)
    else:
        carried = 0
    record["total_downloads"] = total_downloads + carried
    record["platforms"] = sorted(platforms, key=lambda p: list(PLATFORM_LABELS).index(p) if p in PLATFORM_LABELS else 99)
    record["formats"] = sorted(formats)
    record["arches"] = sorted(arches)
    record["platform_formats"] = {key: sorted(value) for key, value in sorted(platform_formats.items())}
    record["platform_arches"] = {key: sorted(value) for key, value in sorted(platform_arches.items())}

    latest = None
    for release in ordered:
        if any(isinstance(a, dict) and a.get("is_binary") for a in release.get("assets", [])):
            latest = release
            break
    if latest is None:
        # Fall back to the stored summary when the assets were trimmed.
        for release in ordered:
            if release.get("asset_count"):
                latest = release
                break
    record["last_release_at"] = latest.get("published_at") if latest else None
    if latest:
        record["latest_release"] = {
            "tag": latest.get("tag", ""),
            "name": latest.get("name", ""),
            "published_at": latest.get("published_at"),
            "prerelease": latest.get("prerelease", False),
            # Releases store the tag URL as ``html_url``; ``latest_release``
            # used to publish its own ``url``.  Fall back through both so the
            # "Latest release" button on the app page never ends up empty.
            "url": latest.get("url") or latest.get("html_url") or record.get("repo_url", ""),
            "assets": latest.get("assets", []),
        }
    return record


def write_catalogue(records: list[dict[str, Any]], categories: list[dict[str, Any]]) -> None:
    APPS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    records = sorted(records, key=lambda item: (-int(item.get("stars") or 0), str(item.get("id", "")).lower()))
    keep = {data_file_name(record["id"]) for record in records}
    for path in sorted(APPS_DATA_DIR.glob("*.json")):
        if path.name not in keep:
            path.unlink(missing_ok=True)
    for record in records:
        write_json(APPS_DATA_DIR / data_file_name(record["id"]), record, indent=1)
    write_json(CATALOG_FILE, [compact_record(record) for record in records])
    write_json(STATS_FILE, build_stats(records))
    write_json(META_FILE, {
        "generated_at": iso_now(),
        "generator": "AzDirectory reclassify",
        "version": "1.0.0",
        "apps": len(records),
        "categories": categories,
        "platforms": dict(PLATFORM_LABELS),
        "source_repository": "https://github.com/TheGreatAzizi/AzDirectory",
    })


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Re-classify the catalogue from stored data.")
    parser.add_argument("--dry-run", action="store_true", help="report, write nothing")
    args = parser.parse_args(argv)

    seeds = load_seeds(SEEDS_FILE)
    categories = load_yaml(CATEGORIES_FILE).get("categories", [])
    records: list[dict[str, Any]] = []
    before_assets = 0
    after_assets = 0
    media: list[tuple[str, str, list[str]]] = []

    for path in sorted(APPS_DATA_DIR.glob("*.json")):
        original = read_json(path)
        if not isinstance(original, dict) or not original.get("id"):
            continue
        record = reclassify_record(original, original)

        # Seed overrides: a display name, a curated category and seed tags.
        # A record without a seed keeps the automatic category, but the keyword
        # list changes over time - re-infer it so a rule change can move a
        # project out of a category it was put in by an older rule.
        seed = seeds.get(record["id"], {})
        if not seed:
            record["category"] = infer_category(
                record.get("topics") or [], record.get("description") or "",
            )
        seed_name = clip(str(seed.get("name") or ""), 120)
        if seed_name:
            record["name"] = seed_name
        if seed.get("category"):
            record["category"] = seed["category"]
        seed_tags = seed.get("tags") or []
        if seed_tags:
            record["tags"] = sorted(set(record.get("tags") or []) | set(seed_tags))

        before_assets += int(original.get("assets_count") or 0)
        after_assets += int(record.get("assets_count") or 0)
        image_assets = [
            a["name"] for release in record.get("releases", [])
            for a in release.get("assets", [])
            if isinstance(a, dict) and a.get("kind") == "disk_image" and a.get("is_binary")
        ]
        if image_assets:
            media.append((record["id"], record["name"], sorted(record.get("platforms", []))))
        records.append(record)

    print(f"records       : {len(records)}")
    print(f"binary assets : {before_assets} -> {after_assets}")
    print(f"installation media records: {len(media)}")
    for repo_id, name, platforms in media:
        print(f"  {name} ({repo_id}) -> {', '.join(platforms) or 'no platform'}")

    if args.dry_run:
        return 0
    write_catalogue(records, categories)
    print("catalogue rewritten")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())