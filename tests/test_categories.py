"""Tests for the repository category classifier.

The category is guessed from GitHub topics and the repository description.
These cases pin down the precedence rules and the fallback list, so a broad
word can never quietly move a project out of a category it already matched.

Run with ``python tests/test_categories.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from azdir.catalog import infer_category  # noqa: E402

CASES: list[tuple[list[str], str, str | None, str]] = [
    # (topics, description, seed category, expected category)
    # a curated seed always wins
    (["games"], "A download manager", "security", "security"),
    # an exact topic beats the description
    (["games"], "A download manager", None, "games"),
    # the precise description keywords
    ([], "A bootable live image for the Raspberry Pi", None, "operating-systems"),
    ([], "A game launcher for Windows", None, "games"),
    ([], "An offline speech-to-text application", None, "audio"),
    # broad fallback words only apply when nothing precise matched
    (["download"], "A full-featured download manager", None, "internet"),
    ([], "A tiny runtime for JavaScript", None, "developer-tools"),
    ([], "A kanban board for the desktop", None, "productivity"),
    ([], "An application launcher and window switcher", None, "utilities"),
    # "operating systems" in prose used to mis-file packaging runtimes
    ([], "Runs on common Linux-based operating systems", None, "other"),
    # topics are self-assigned; a wrong distro topic must not make an OS
    (["linux-distribution"], "An open-source download manager", None, "internet"),
]

TOPIC_CASES: list[tuple[list[str], str, str]] = [
    # (topics, description, expected category)
    (["appimage"], "A packaging format", "utilities"),
    (["minecraft"], "Generate a world", "games"),
    # topics are self-assigned; a reverse-engineering tag alone is not enough
    # to pull a project out of another category (or into one).
    (["reverse-engineering"], "A general-purpose notes app", "other"),
]


def test_categories() -> None:
    failures = []
    for topics, description, seed, expected in CASES:
        actual = infer_category(topics, description, seed)
        if actual != expected:
            failures.append(
                f"{topics!r} / {description!r} / seed={seed!r}: expected {expected!r}, got {actual!r}"
            )
    if failures:
        print("FAILED:")
        for failure in failures:
            print("  -", failure)
        raise SystemExit(1)
    print(f"ok - {len(CASES)} category cases passed")


def test_topic_categories() -> None:
    failures = []
    for topics, description, expected in TOPIC_CASES:
        actual = infer_category(topics, description)
        if actual != expected:
            failures.append(f"{topics!r}: expected {expected!r}, got {actual!r}")
    if failures:
        print("FAILED:")
        for failure in failures:
            print("  -", failure)
        raise SystemExit(1)
    print(f"ok - {len(TOPIC_CASES)} topic cases passed")


if __name__ == "__main__":
    test_categories()
    test_topic_categories()
    print("ok - all category tests passed")
