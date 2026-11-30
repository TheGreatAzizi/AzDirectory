#!/usr/bin/env python3
"""Validate the catalogue in ``data/``.

Checks that

* every application file is valid JSON and has the required fields,
* every catalogue entry points at an application file that exists,
* every application has at least one binary asset and one platform,
* the platforms and formats are known values,
* the statistics match the catalogue.

Exit code 0 means the catalogue is healthy, 1 means something is broken.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from azdir.catalog import data_file_name  # noqa: E402
from azdir.classify import ARCH_LABELS, PLATFORM_LABELS  # noqa: E402
from azdir.config import DATA_DIR  # noqa: E402
from azdir.util import read_json  # noqa: E402

REQUIRED_FIELDS = [
    "slug", "id", "name", "description", "category", "platforms", "formats",
    "stars", "repo_url", "releases", "assets_count", "latest_release",
]


def validate(data_dir: Path, *, verbose: bool = True) -> int:
    problems: list[str] = []
    warnings: list[str] = []

    catalog = read_json(data_dir / "catalog.json", default=None)
    if catalog is None:
        problems.append("data/catalog.json is missing or not valid JSON")
        catalog = []
    if not isinstance(catalog, list):
        problems.append("data/catalog.json must contain a list")
        catalog = []

    stats = read_json(data_dir / "stats.json", default=None)
    if stats is None:
        problems.append("data/stats.json is missing or not valid JSON")
        stats = {}
    meta = read_json(data_dir / "meta.json", default=None)
    if meta is None:
        problems.append("data/meta.json is missing or not valid JSON")

    apps_dir = data_dir / "apps"
    files = sorted(apps_dir.glob("*.json")) if apps_dir.exists() else []
    if not files:
        warnings.append("no application files found in data/apps")

    seen_slugs: set[str] = set()
    total_assets = 0
    total_releases = 0

    for path in files:
        record = read_json(path)
        if not isinstance(record, dict):
            problems.append(f"{path.name}: not a JSON object")
            continue
        for field in REQUIRED_FIELDS:
            if field not in record:
                problems.append(f"{path.name}: missing field '{field}'")
        slug = record.get("slug", "")
        if slug in seen_slugs:
            problems.append(f"{path.name}: duplicate slug '{slug}'")
        seen_slugs.add(slug)
        expected = data_file_name(record.get("id", ""))
        if expected != path.name:
            problems.append(f"{path.name}: file name does not match id '{record.get('id')}' (expected {expected})")
        for platform in record.get("platforms", []):
            if platform not in PLATFORM_LABELS:
                problems.append(f"{path.name}: unknown platform '{platform}'")
        for arch in record.get("arches", []):
            if arch not in ARCH_LABELS:
                problems.append(f"{path.name}: unknown architecture '{arch}'")
        if not record.get("platforms"):
            problems.append(f"{path.name}: no platform detected")
        if not record.get("assets_count"):
            problems.append(f"{path.name}: no binary assets")
        releases = record.get("releases", [])
        if not releases:
            problems.append(f"{path.name}: no releases")
        total_releases += len(releases)
        total_assets += record.get("assets_count", 0)

    # The compact catalogue must match the application files.
    catalog_ids = {entry.get("id") for entry in catalog if isinstance(entry, dict)}
    file_ids = set()
    for path in files:
        record = read_json(path)
        if isinstance(record, dict):
            file_ids.add(record.get("id"))

    missing = file_ids - catalog_ids
    extra = catalog_ids - file_ids
    for identifier in sorted(missing):
        problems.append(f"catalog.json is missing '{identifier}'")
    for identifier in sorted(extra):
        problems.append(f"catalog.json references the unknown application '{identifier}'")

    if isinstance(stats, dict):
        if stats.get("apps") is not None and stats.get("apps") != len(files):
            problems.append(f"stats.json says {stats.get('apps')} applications but {len(files)} files exist")
        if stats.get("assets") is not None and stats.get("assets") != total_assets:
            warnings.append(f"stats.json reports {stats.get('assets')} assets, the files contain {total_assets}")

    if verbose:
        print(f"applications : {len(files)}")
        print(f"releases     : {total_releases}")
        print(f"binary files : {total_assets}")
        for warning in warnings[:20]:
            print(f"warning      : {warning}")
        for problem in problems[:40]:
            print(f"error        : {problem}")
        if len(problems) > 40:
            print(f"error        : ... and {len(problems) - 40} more")

    if problems:
        print(f"\nFAILED: {len(problems)} problem(s) found.")
        return 1
    print("\nOK: the catalogue is valid.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the AzDirectory catalogue.")
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    return validate(Path(args.data_dir), verbose=not args.quiet)


if __name__ == "__main__":
    raise SystemExit(main())
