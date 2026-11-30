"""Small helper that prints the catalogue in a readable way (development aid)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from azdir.catalog import data_file_name  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"


def main() -> int:
    catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
    mode = sys.argv[1] if len(sys.argv) > 1 else "any"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 20

    if mode == "any":
        apps = [a for a in catalog if a["platforms"] == ["any"]]
    elif mode == "all":
        apps = list(catalog)
    else:
        apps = [a for a in catalog if mode in a["platforms"]]

    apps.sort(key=lambda a: -a.get("stars", 0))
    print(f"{len(apps)} applications\n")
    for app in apps[:limit]:
        record = json.loads((DATA / "apps" / data_file_name(app["id"])).read_text(encoding="utf-8"))
        latest = record.get("latest_release") or {}
        names = [a["name"] for a in latest.get("assets", []) if a.get("is_binary")][:3]
        print(f"{app['stars']:>7}  {app['id']:<42} {','.join(app['platforms']):<22} {app['formats']}")
        if names:
            print(f"         {latest.get('tag', '')}: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
