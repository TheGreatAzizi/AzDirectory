"""Tests for the asset classifier.

Run with ``python -m pytest tests`` or ``python tests/test_classify.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from azdir.classify import (  # noqa: E402
    ARCH_ARM64,
    ARCH_X86_64,
    KIND_ARCHIVE,
    KIND_CHECKSUM,
    KIND_EXECUTABLE,
    KIND_INSTALLER,
    KIND_PACKAGE,
    KIND_SOURCE,
    ANY,
    LINUX,
    MACOS,
    WINDOWS,
    classify_asset,
    detect_arches,
    detect_platforms,
)

CASES: list[tuple[str, str, str, str]] = [
    # (file name, expected platform, expected kind, expected arch)
    ("Krita-5.2.2-x86_64.AppImage", LINUX, KIND_EXECUTABLE, ARCH_X86_64),
    ("Krita-5.2.2-arm64.AppImage", LINUX, KIND_EXECUTABLE, ARCH_ARM64),
    ("Obsidian-1.5.3.exe", WINDOWS, KIND_EXECUTABLE, ""),
    ("Obsidian-1.5.3.msi", WINDOWS, KIND_INSTALLER, ""),
    ("VSCode-darwin-arm64.zip", MACOS, KIND_ARCHIVE, ARCH_ARM64),
    ("app.dmg", MACOS, KIND_INSTALLER, ""),
    ("app.pkg", MACOS, KIND_INSTALLER, ""),
    ("tool-x86_64-unknown-linux-gnu.tar.gz", LINUX, "archive", ARCH_X86_64),
    ("tool-linux-arm64.tar.gz", LINUX, "archive", ARCH_ARM64),
    ("tool-win-x64.zip", WINDOWS, "archive", ARCH_X86_64),
    ("tool-windows-amd64.exe", WINDOWS, KIND_EXECUTABLE, ARCH_X86_64),
    ("tool-macos-universal.dmg", MACOS, KIND_INSTALLER, "universal"),
    ("tool-v1.0.0-linux-x86_64.deb", LINUX, KIND_PACKAGE, ARCH_X86_64),
    ("tool-1.0.rpm", LINUX, KIND_PACKAGE, ""),
    ("tool.snap", LINUX, KIND_PACKAGE, ""),
    ("app.apk", "android", KIND_PACKAGE, ""),
    ("app.ipa", "ios", KIND_PACKAGE, ""),
    ("tool.exe.sha256", "", KIND_CHECKSUM, ""),
    ("tool-source.tar.gz", "source", KIND_SOURCE, ""),
    ("tool.zip", ANY, KIND_ARCHIVE, ""),
    ("Tool-v1.0-win32.zip", WINDOWS, "archive", "x86"),
    ("darwin-build.zip", MACOS, "archive", ""),
    # source distributions and other noise
    ("retroarch-sourceonly-1.22.2.tar.xz", "source", KIND_SOURCE, ""),
    ("sigma_all_rules.zip", "", "metadata", ""),
    ("alacritty.1.gz", "", "metadata", ""),
    # python wheels
    ("vllm-0.34.0+cpu-cp38-abi3-manylinux_2_39_x86_64.whl", LINUX, KIND_PACKAGE, ARCH_X86_64),
    ("vllm-0.34.0+cpu-cp38-abi3-macosx_11_0_arm64.whl", MACOS, KIND_PACKAGE, ARCH_ARM64),
    ("numpy-2.0-py3-none-any.whl", ANY, KIND_PACKAGE, ""),
]


def test_cases() -> None:
    failures: list[str] = []
    for name, platform, kind, arch in CASES:
        info = classify_asset(name)
        if info.platforms and platform and info.platforms[0] != platform:
            failures.append(f"{name}: platform {info.platforms} != {platform}")
        elif not platform and info.platforms:
            failures.append(f"{name}: expected no platform, got {info.platforms}")
        if info.kind != kind:
            failures.append(f"{name}: kind {info.kind} != {kind}")
        if arch and arch not in info.arches:
            failures.append(f"{name}: arch {info.arches} missing {arch}")

    if failures:
        print("FAILED:")
        for failure in failures:
            print("  -", failure)
        raise SystemExit(1)
    print(f"ok - {len(CASES)} classifier cases passed")


def test_darwin_is_not_windows() -> None:
    assert WINDOWS not in detect_platforms("build-darwin-x64.tar.gz")
    assert MACOS in detect_platforms("build-darwin-x64.tar.gz")


def test_x86_64_is_not_x86() -> None:
    arches = detect_arches("app-x86_64.AppImage")
    assert ARCH_X86_64 in arches
    assert "x86" not in arches


def test_arm64_is_not_arm() -> None:
    arches = detect_arches("app-arm64.AppImage")
    assert ARCH_ARM64 in arches
    assert "arm" not in arches


def test_checksums_are_not_software() -> None:
    for name in ("foo.exe.sha256", "foo.exe.sig", "checksums.txt", "foo.sbom.json"):
        assert classify_asset(name).is_binary is False, name


if __name__ == "__main__":
    test_cases()
    test_darwin_is_not_windows()
    test_x86_64_is_not_x86()
    test_arm64_is_not_arm()
    test_checksums_are_not_software()
    print("ok - all classifier tests passed")
