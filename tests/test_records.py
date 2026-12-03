"""Tests for the record building rules.

These cases cover the two mistakes that silently hid real software:

* ``FULL_ASSET_RELEASES`` counted empty maintenance tags, so the release the
  download matrix points at ended up trimmed to file names and the app page
  showed "No downloadable binaries in the latest release".
* the stored window was the newest 30 *releases*, so a project that stopped
  attaching files but keeps publishing empty tags left the catalogue entirely -
  ``jellyfin/jellyfin`` and friends disappeared that way.

Run with ``python tests/test_records.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from azdir.catalog import (  # noqa: E402
    FULL_ASSET_RELEASES,
    MAX_RELEASES_BEYOND_LATEST,
    SLIM_FIELDS,
    build_app_record,
)
from azdir.render import build_release_feed  # noqa: E402


def release(tag: str, day: int, assets: list[dict] | None = None) -> dict:
    """A GitHub release payload with the fields the catalogue reads."""
    return {
        "tag_name": tag,
        "name": tag,
        "prerelease": False,
        "published_at": f"2026-01-{day:02d}T00:00:00Z",
        "html_url": f"https://github.com/acme/app/releases/tag/{tag}",
        "assets": assets or [],
    }


def asset(name: str) -> dict:
    return {
        "name": name,
        "size": 1024,
        "download_count": 10,
        "url": f"https://github.com/acme/app/releases/download/{name}",
        "kind": "package",
        "format": "deb",
        "platforms": ["linux"],
        "arches": ["x86_64"],
        "is_binary": True,
    }


REPO = {"full_name": "acme/app", "name": "app", "owner": {"login": "acme"}, "description": "Debian package"}


def newest_release_with_full_assets(record: dict) -> dict:
    """The stored entry a consumer can render a download button from."""
    return next(
        item for item in record["releases"]
        if any(isinstance(a, dict) and a.get("is_binary") for a in item.get("assets", []))
    )


def test_empty_tags_do_not_consume_the_full_asset_budget() -> None:
    """The release the download matrix points at must keep its asset data."""
    releases = [
        release("v3", 3, []),                     # newest release, empty tag
        release("v2", 2, []),                     # also empty
        release("v1", 1, [asset("app_1.0_amd64.deb")]),   # the release users want
        release("v0", 0, [asset("app_0.9_amd64.deb")]),
    ]
    record = build_app_record(REPO, releases)
    assert record is not None, "a project with one downloadable release must be catalogued"
    assert record["latest_release"]["tag"] == "v1", record["latest_release"]["tag"]
    full = newest_release_with_full_assets(record)
    assert full["tag"] == "v1", full["tag"]
    assert full["asset_count"] == 1
    assert any(isinstance(a, dict) for a in full["assets"]), "the newest file release must stay full"


def test_the_stored_window_starts_at_the_newest_release_with_files() -> None:
    """Empty tags between downloads must not push the last release out."""
    empty = [release(f"nightly-{index}", 28 - index, []) for index in range(40)]
    with_files = [
        release("v10", 20, [asset("app_10_amd64.deb")]),
        release("v9", 19, [asset("app_9_amd64.deb")]),
    ]
    record = build_app_record(REPO, empty + with_files)
    assert record is not None, "software further down the history must still be catalogued"
    assert record["latest_release"]["tag"] == "v10", record["latest_release"]["tag"]
    assert record["platforms"] == ["linux"], record["platforms"]
    assert record["assets_count"] >= 1, record["assets_count"]
    assert len(record["releases"]) <= MAX_RELEASES_BEYOND_LATEST + 1


def test_a_repository_without_any_download_is_dropped() -> None:
    releases = [release("v3", 3, []), release("v2", 2, []), release("v1", 1, [])]
    assert build_app_record(REPO, releases) is None


def test_the_release_feed_includes_trimmed_releases() -> None:
    """A release kept as file names must still reach the feed."""
    record = build_app_record(
        REPO,
        [release("v2", 2, [asset("app_2_amd64.deb")]), release("v1", 1, [asset("app_1_amd64.deb")])],
    )
    assert record is not None
    # Simulate the trimming that a reclassification applies to old releases.
    for entry in record["releases"][FULL_ASSET_RELEASES:]:
        entry["assets"] = [str(name) for name in entry["assets"]]
    record["latest_release"]["assets"] = ["app_9_amd64.deb"]
    feed = build_release_feed([record])
    assert len(feed) == 1, feed
    assert feed[0]["platforms"] == ["linux"], feed[0]["platforms"]
    assert feed[0]["formats"] == ["deb"], feed[0]["formats"]
    assert feed[0]["url"].endswith("/releases/tag/v2"), feed[0]["url"]


def test_the_release_feed_skips_releases_without_files() -> None:
    record = build_app_record(REPO, [release("v1", 1, [asset("app_1_amd64.deb")])])
    assert record is not None
    record["latest_release"]["assets"] = []
    assert build_release_feed([record]) == []


def test_the_slim_record_keeps_only_what_the_site_reads() -> None:
    """The slim catalogue must stay lean, and stay usable for every filter."""
    from azdir.catalog import slim_record

    record = build_app_record(
        REPO,
        [release("v1", 1, [asset("app_1_amd64.deb")])],
    )
    assert record is not None
    slim = slim_record(record)
    assert set(slim) == set(SLIM_FIELDS), sorted(set(slim) ^ set(SLIM_FIELDS))
    # Nothing the browser UI or the CSV export reads may be missing.
    for field in ("slug", "name", "description", "category", "platforms", "formats",
                  "arches", "stars", "language", "license", "tags", "repo_url",
                  "archived", "total_downloads", "last_release_at"):
        assert field in slim, field


def test_apps_json_points_at_the_real_record_file() -> None:
    """``data/apps.json`` maps a slug to a file that actually exists."""
    from azdir.catalog import data_file_name

    record = build_app_record(
        {"full_name": "Acme/App", "name": "app", "owner": {"login": "acme"}, "description": "Debian package"},
        [release("v1", 1, [asset("app_1_amd64.deb")])],
    )
    assert record is not None
    # The pretty slug and the file name of the record differ, so the mapping
    # has to go through data_file_name - never through the slug.
    assert data_file_name(record["id"]) == "acme__app.json"
    assert data_file_name(record["id"]) != f'{record["slug"]}.json'


if __name__ == "__main__":
    test_empty_tags_do_not_consume_the_full_asset_budget()
    test_the_stored_window_starts_at_the_newest_release_with_files()
    test_a_repository_without_any_download_is_dropped()
    test_the_release_feed_includes_trimmed_releases()
    test_the_release_feed_skips_releases_without_files()
    test_the_slim_record_keeps_only_what_the_site_reads()
    test_apps_json_points_at_the_real_record_file()
    print("ok - all record tests passed")