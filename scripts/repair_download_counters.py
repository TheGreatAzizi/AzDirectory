"""Repair inflated download counters after a reclassification pass.

A reclassification run that carried the trimmed-release contribution over
even for records that store every asset as a dictionary counted the newest
releases twice.  The scan-written catalogue in ``data/`` is the authority:
this script restores ``total_downloads`` for the records whose stored value
differs from the reference revision, but only when the stored value is larger
(a rule change legitimately *grows* the counter when it discovers binaries,
e.g. Armbian's ``.img.xz`` images).

    python scripts/repair_download_counters.py [--reference ee3becd] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

APPS_DIR = Path("data/apps")


def load_reference(revision: str, relative: str) -> dict | None:
    result = subprocess.run(
        ["git", "show", f"{revision}:{relative}"], capture_output=True, text=False,
    )
    if result.returncode != 0:
        return None
    return json.loads(result.stdout.decode("utf-8", "replace"))


def has_trimmed_releases(record: dict) -> bool:
    """True when some releases only kept their file names."""
    return any(
        release.get("assets") and not isinstance(release["assets"][0], dict)
        for release in record.get("releases", [])
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Repair inflated download counters.")
    parser.add_argument("--reference", default="ee3becd", help="revision with the scan data")
    parser.add_argument("--dry-run", action="store_true", help="report, write nothing")
    args = parser.parse_args(argv)

    repaired = 0
    for path in sorted(APPS_DIR.glob("*.json")):
        relative = str(path).replace("\\", "/")
        reference = load_reference(args.reference, relative)
        if reference is None:
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        before = int(reference.get("total_downloads") or 0)
        current = int(record.get("total_downloads") or 0)
        if current <= before or has_trimmed_releases(record):
            # A record with trimmed releases legitimately counts the newly
            # recognised binaries in its releases, so a larger number there is
            # the rule change doing its job.
            continue
        print(f"{record['id']}: {current} -> {before}")
        record["total_downloads"] = before
        repaired += 1
        if not args.dry_run:
            path.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{'would repair' if args.dry_run else 'repaired'} {repaired} record(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())