#!/usr/bin/env python3
"""Scan GitHub Releases and rebuild the AzDirectory catalogue.

Examples
--------
    python scripts/scan.py                       # incremental scan
    python scripts/scan.py --no-discovery        # only re-scan the seed list
    python scripts/scan.py --discovery-all      # walk every discovery query in one run
    python scripts/scan.py --max-repos 50        # quick local run
    python scripts/scan.py --repos owner/name    # one specific repository
    GITHUB_TOKEN=ghp_xxx python scripts/scan.py  # 5000 requests/hour instead of 60
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from azdir.config import CACHE_DIR, DATA_DIR, DISCOVERY_STATE_FILE  # noqa: E402
from azdir.github import GitHubClient, GitHubError  # noqa: E402
from azdir.pipeline import ScanOptions, run_scan  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan GitHub Releases for AzDirectory.")
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "", help="GitHub token")
    parser.add_argument("--data-dir", default=str(DATA_DIR), help="output directory")
    parser.add_argument("--state-file", default=str(DISCOVERY_STATE_FILE), help="discovery state file")
    parser.add_argument("--max-repos", type=int, default=500, help="maximum repositories per run")
    parser.add_argument("--max-seconds", type=int, default=2400, help="time budget for the run")
    parser.add_argument("--discovery-per-query", type=int, default=100, help="repositories fetched per discovery query")
    parser.add_argument("--rescan-hours", type=int, default=24, help="re-scan a repository after this many hours")
    parser.add_argument("--no-discovery", action="store_true", help="disable auto-discovery")
    parser.add_argument(
        "--discovery-group",
        default="",
        help="run only the discovery queries of this group (e.g. 'os' for the operating system hunt)",
    )
    parser.add_argument(
        "--discovery-ids",
        default="",
        help="run only these discovery ids (comma separated, e.g. 'topic-iso,topic-livecd')",
    )
    parser.add_argument(
        "--discovery-all",
        action="store_true",
        help="walk every discovery query of every group in one run (the weekly run visits only one), so many new repositories are found at once",
    )
    parser.add_argument("--no-cache", action="store_true", help="ignore the local HTTP cache")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would change, do not write data/ or the state file",
    )
    parser.add_argument("--cache-ttl", type=int, default=21600, help="cache lifetime in seconds")
    parser.add_argument(
        "--repos",
        default="",
        help="scan exactly these repositories (comma separated 'owner/name'), ignoring discovery and the rescan window",
    )
    parser.add_argument("--quiet", action="store_true", help="less output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    options = ScanOptions(
        data_dir=Path(args.data_dir),
        state_file=Path(args.state_file),
        max_repos=args.max_repos,
        max_seconds=args.max_seconds,
        discovery_per_query=args.discovery_per_query,
        rescan_hours=args.rescan_hours,
        discover=not args.no_discovery,
        discovery_group=args.discovery_group,
        discovery_ids=args.discovery_ids,
        discovery_all=args.discovery_all,
        dry_run=args.dry_run,
        repos=[name for name in (args.repos or "").split(",") if name.strip()],
        verbose=not args.quiet,
    )

    client = GitHubClient(
        token=args.token,
        cache_dir=None if args.no_cache else CACHE_DIR,
        cache_ttl=args.cache_ttl,
        verbose=not args.quiet,
    )

    try:
        report = run_scan(client, options)
    except GitHubError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print("")
    print(f"scanned      : {report.scanned} repositories")
    print(f"added        : {report.added}")
    print(f"updated      : {report.updated}")
    print(f"removed      : {report.removed}")
    print(f"discovered   : {report.discovered} candidates")
    print(f"skipped      : {report.skipped}")
    print(f"errors       : {report.errors}")
    print(f"catalogue    : {report.apps} applications, {report.releases} releases, {report.assets} assets")
    print(f"duration     : {report.duration:.1f}s")
    for message in report.messages[:10]:
        print(f"note         : {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
