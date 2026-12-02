"""Tests for the asset classifier.

Run with ``python -m pytest tests`` or ``python tests/test_classify.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from azdir.classify import (  # noqa: E402
    ARCH_ARM,
    ARCH_ARM64,
    ARCH_X86,
    ARCH_X86_64,
    KIND_ARCHIVE,
    KIND_CHECKSUM,
    KIND_DISK_IMAGE,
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
    format_label,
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
    # operating system installation media (ISO / disk images)
    ("ubuntu-24.04.1-desktop-amd64.iso", LINUX, "disk_image", ARCH_X86_64),
    ("kali-linux-2025.1-installer-amd64.iso", LINUX, "disk_image", ARCH_X86_64),
    ("elementary-os-8.0-stable.20241218rc.iso", LINUX, "disk_image", ""),
    ("Debian-13.0.0-amd64-netinst.iso", LINUX, "disk_image", ARCH_X86_64),
    ("glaucus-s6-x86-64-v3-20241026.iso", LINUX, "disk_image", ARCH_X86_64),
    ("Win11_24H2_English_x64.iso", WINDOWS, "disk_image", ARCH_X86_64),
    ("reactos-bootcd-0.4.16-x86.iso", WINDOWS, "disk_image", ARCH_X86),
    ("haos_ova-18.4.ova", LINUX, "disk_image", ""),
    ("Armbian_community_26.2.1_Nanopictoo2_trixie_current_6.12_minimal.img.xz", LINUX, "disk_image", ""),
    ("CoreELEC-Amlogic-ng.aarch64-22.0-Piers_rc2-Alta.img.gz", LINUX, "disk_image", ARCH_ARM64),
    ("rancheros-v1.5.8-amd64.vhd", LINUX, "disk_image", ARCH_X86_64),
    ("kairos-hadron-v0.6.3-core-amd64-generic-v4.8.0.iso", LINUX, "disk_image", ARCH_X86_64),
    ("redox_0.3.5.iso", ANY, "disk_image", ""),
    ("box.img", ANY, "disk_image", ""),
    ("ubuntu-24.04.1-desktop-amd64.iso.sha256", "", KIND_CHECKSUM, ""),
    # operating systems whose file name only carries a code name or a board
    ("blendOS-2023.01.26-x86_64.iso", LINUX, "disk_image", ARCH_X86_64),
    ("image_2026-09-26-crankshaft-arm64-trixie-lite.img.xz", LINUX, "disk_image", ARCH_ARM64),
    ("motioneyeos-nanopineo2-dev20201026.img.xz", LINUX, "disk_image", ""),
    ("chromiumos_image_r114-r1-rpi4b.img.xz", LINUX, "disk_image", ARCH_ARM64),
    ("openhabian-raspios32-latest-202602082113.img.xz", LINUX, "disk_image", ""),
    ("ubuntu-18.04.4-preinstalled-server-arm64+raspi4.img.xz", LINUX, "disk_image", ARCH_ARM64),
    ("Lakka-RPi.arm-devel-r18096.img.gz", LINUX, "disk_image", ARCH_ARM),
    ("pi64-desktop.zip", LINUX, "archive", ""),
    ("plain-archive.zip", ANY, "archive", ""),
]


def test_os_image_inherits_the_repository_operating_system() -> None:
    """An OS image whose name carries no OS token inherits the publishing repo's."""
    # Talos publishes ``metal-amd64.iso`` - the "talos" only appears in the
    # repository name, but the image is still a Linux installer.
    info = classify_asset("metal-amd64.iso", context="talos-systems/talos")
    assert info.kind == "disk_image"
    assert info.platforms == [LINUX]
    assert info.platforms != [ANY]
    assert "operating system taken from the publishing repository" in info.notes
    # Without the context the honest answer is "platform neutral".
    assert classify_asset("metal-amd64.iso").platforms == [ANY]

    # A normal application is never re-labelled from the repository name.
    assert classify_asset("mytool.zip", context="linux-scripts/mytool").platforms == [ANY]


def test_disk_image_kind_is_installation_media() -> None:
    """Bootable images are a first class asset kind in the catalogue."""
    assert "ISO" in format_label("iso")
    assert format_label("img.xz").startswith("Disk image")
    assert "QCOW2" in format_label("qcow2")
    assert classify_asset("ubuntu-24.04.1-desktop-amd64.iso").is_binary is True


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
    test_os_image_inherits_the_repository_operating_system()
    test_disk_image_kind_is_installation_media()
    print("ok - all classifier tests passed")
