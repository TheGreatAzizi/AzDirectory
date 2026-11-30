"""Classify release assets by operating system, CPU architecture and format.

This is the heart of AzDirectory.  A release asset is just a file name, so all
the intelligence lives in the rules below:

* the **extension** gives the primary hint (``foo.exe`` is Windows, ``foo.dmg``
  is macOS, ``foo.AppImage`` is Linux, ...),
* the **file name tokens** refine it (``Foo-1.0-win-x64.zip`` is Windows even
  though ``.zip`` is platform neutral, ``Foo-1.0-linux-arm64.tar.gz`` is Linux),
* the **kind** tells whether the file is something a user can actually run
  (executable / installer / package) or just noise (checksums, signatures,
  source archives, debug symbols).

Everything is deliberately conservative: when a file name carries no platform
information the asset stays *platform neutral* instead of being guessed into
the wrong bucket.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

# --------------------------------------------------------------------------- #
# Platforms
# --------------------------------------------------------------------------- #

WINDOWS = "windows"
LINUX = "linux"
MACOS = "macos"
ANDROID = "android"
IOS = "ios"
BSD = "bsd"
JAVA = "java"
WEB = "web"
SOURCE = "source"
ANY = "any"
SOLARIS = "solaris"

PLATFORM_ORDER = [WINDOWS, LINUX, MACOS, ANDROID, IOS, BSD, SOLARIS, JAVA, WEB, SOURCE, ANY]

PLATFORM_LABELS = {
    WINDOWS: "Windows",
    LINUX: "Linux",
    MACOS: "macOS",
    ANDROID: "Android",
    IOS: "iOS",
    BSD: "BSD",
    SOLARIS: "Solaris",
    JAVA: "Java",
    WEB: "Web / WASM",
    SOURCE: "Source code",
    ANY: "Any / portable",
}

PLATFORM_ICONS = {
    WINDOWS: "windows",
    LINUX: "linux",
    MACOS: "apple",
    ANDROID: "android",
    IOS: "apple",
    BSD: "bsd",
    SOLARIS: "sun",
    JAVA: "java",
    WEB: "globe",
    SOURCE: "code",
    ANY: "package",
}

# --------------------------------------------------------------------------- #
# Kinds
# --------------------------------------------------------------------------- #

KIND_EXECUTABLE = "executable"
KIND_INSTALLER = "installer"
KIND_PACKAGE = "package"
KIND_ARCHIVE = "archive"
KIND_SCRIPT = "script"
KIND_SOURCE = "source"
KIND_CHECKSUM = "checksum"
KIND_METADATA = "metadata"

KIND_LABELS = {
    KIND_EXECUTABLE: "Executable",
    KIND_INSTALLER: "Installer",
    KIND_PACKAGE: "Package",
    KIND_ARCHIVE: "Archive",
    KIND_SCRIPT: "Installer script",
    KIND_SOURCE: "Source code",
    KIND_CHECKSUM: "Checksum / signature",
    KIND_METADATA: "Metadata",
}

#: Kinds that represent something a user can install or run.
RUNNABLE_KINDS = {KIND_EXECUTABLE, KIND_INSTALLER, KIND_PACKAGE, KIND_SCRIPT, KIND_ARCHIVE}

# --------------------------------------------------------------------------- #
# Extensions
# --------------------------------------------------------------------------- #

#: extension -> (platform hint or None, kind)
EXTENSION_RULES: dict[str, tuple[str | None, str]] = {
    # -- Windows ------------------------------------------------------------
    "exe": (WINDOWS, KIND_EXECUTABLE),
    "com": (WINDOWS, KIND_EXECUTABLE),
    "msi": (WINDOWS, KIND_INSTALLER),
    "msix": (WINDOWS, KIND_INSTALLER),
    "msixbundle": (WINDOWS, KIND_INSTALLER),
    "appx": (WINDOWS, KIND_INSTALLER),
    "appxbundle": (WINDOWS, KIND_INSTALLER),
    "msu": (WINDOWS, KIND_INSTALLER),
    "msp": (WINDOWS, KIND_INSTALLER),
    "msixpack": (WINDOWS, KIND_INSTALLER),
    "cab": (WINDOWS, KIND_ARCHIVE),
    "bat": (WINDOWS, KIND_SCRIPT),
    "cmd": (WINDOWS, KIND_SCRIPT),
    "ps1": (WINDOWS, KIND_SCRIPT),
    # -- Linux --------------------------------------------------------------
    "appimage": (LINUX, KIND_EXECUTABLE),
    "deb": (LINUX, KIND_PACKAGE),
    "rpm": (LINUX, KIND_PACKAGE),
    "snap": (LINUX, KIND_PACKAGE),
    "flatpak": (LINUX, KIND_PACKAGE),
    "flatpakref": (LINUX, KIND_PACKAGE),
    "run": (LINUX, KIND_EXECUTABLE),
    "desktop": (LINUX, KIND_METADATA),
    # -- macOS --------------------------------------------------------------
    "dmg": (MACOS, KIND_INSTALLER),
    "pkg": (MACOS, KIND_INSTALLER),
    "mpkg": (MACOS, KIND_INSTALLER),
    "out": (None, KIND_METADATA),  # .app / .out is ambiguous, handled by tokens
    # -- Android / iOS ------------------------------------------------------
    "apk": (ANDROID, KIND_PACKAGE),
    "aab": (ANDROID, KIND_PACKAGE),
    "ipa": (IOS, KIND_PACKAGE),
    # -- BSD ----------------------------------------------------------------
    # ``.txz`` is both a FreeBSD package and a tar.xz archive, the file name
    # tokens decide which one it is.
    "txz": (None, KIND_ARCHIVE),
    "tbz": (None, KIND_ARCHIVE),
    "tbz2": (None, KIND_ARCHIVE),
    # -- Java / web / other ecosystems --------------------------------------
    "jar": (JAVA, KIND_EXECUTABLE),
    "war": (JAVA, KIND_ARCHIVE),
    "ear": (JAVA, KIND_ARCHIVE),
    "wasm": (WEB, KIND_EXECUTABLE),
    "whl": (None, KIND_PACKAGE),
    "nupkg": (None, KIND_PACKAGE),
    "gem": (None, KIND_PACKAGE),
    "crate": (None, KIND_ARCHIVE),
    "rpm": (LINUX, KIND_PACKAGE),
    # -- platform neutral archives -----------------------------------------
    "zip": (None, KIND_ARCHIVE),
    "7z": (None, KIND_ARCHIVE),
    "rar": (None, KIND_ARCHIVE),
    "tar": (None, KIND_ARCHIVE),
    "tgz": (None, KIND_ARCHIVE),
    "tar.gz": (None, KIND_ARCHIVE),
    "tar.xz": (None, KIND_ARCHIVE),
    "tar.bz2": (None, KIND_ARCHIVE),
    "tar.zst": (None, KIND_ARCHIVE),
    "tar.z": (None, KIND_ARCHIVE),
    "iso": (None, KIND_ARCHIVE),
    # -- misc ---------------------------------------------------------------
    "sh": (LINUX, KIND_SCRIPT),
    "bin": (None, KIND_ARCHIVE),
    "elf": (LINUX, KIND_EXECUTABLE),
    # Single-file compressors are almost always man pages or documentation,
    # never a downloadable application.
    "gz": (None, KIND_METADATA),
    "bz2": (None, KIND_METADATA),
    "xz": (None, KIND_METADATA),
    "zst": (None, KIND_METADATA),
    "z": (None, KIND_METADATA),
}

#: Extensions that are never interesting for a software catalog.
IGNORED_EXTENSIONS = {
    "sha256", "sha256sum", "sha512", "sha512sum", "sha1", "md5", "sha224", "sha384",
    "sig", "asc", "pem", "cer", "crt", "pub", "minisig", "sbom", "spdx", "cdx",
    "txt", "md", "json", "yml", "yaml", "xml", "csv", "tsv", "toml", "ini", "cfg",
    "conf", "desktop.in", "pdb", "dSYM", "symbols", "map", "debug", "dbg",
    "svg", "png", "jpg", "jpeg", "gif", "webp", "ico", "icns", "bmp", "tiff",
    "psd", "ai", "sketch", "fig", "woff", "woff2", "ttf", "otf", "eot",
    "html", "htm", "css", "js", "mjs", "map", "lock", "sum", "next", "log",
}

CHECKSUM_PATTERNS = re.compile(
    r"(sha\d+|md5|checksums?|sig(nature)?|asc|minisig|sbom|spdx|verify|verification|cosign|provenance)"
    r"(\.(txt|json|asc|sig|pem|sha256|sha512|md5|sha1|sum|sha256sum|sha512sum))?$",
    re.IGNORECASE,
)

SOURCE_PATTERNS = re.compile(
    r"(^|[-_.\s])(source[-_.\s]?code|source[-_.\s]?only|sources?|src|src[-_.\s]?code|"
    r"sdist|source[-_.\s]?dist|orig[-_.\s]?tar)([-_.\s.]|$)",
    re.IGNORECASE,
)

#: File names that are never the software itself (rules, schemas, fixtures...).
NOISE_PATTERNS = re.compile(
    r"(^|[-_.\s])(rules?|schemas?|specs?|examples?|samples?|tests?|bench(mark)?s?|"
    r"fixtures?|locales?|translations?|man[-_.\s]?pages?|documentation|docs?|"
    r"changelogs?|licenses?|credits?|contributors?)([-_.\s.]|$)",
    re.IGNORECASE,
)

DEBUG_PATTERNS = re.compile(r"(^|[-_.\s])(debug|symbols?|dbgsym|debuginfo|dsym)([-_.\s.]|$)", re.IGNORECASE)

# --------------------------------------------------------------------------- #
# Platform tokens (searched in the file name)
# --------------------------------------------------------------------------- #

#: (platform, compiled regex).  The regexes use look-around guards so that
#: "darwin" is never mistaken for "win" and "macos" never for "mac".
PLATFORM_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        WINDOWS,
        re.compile(
            r"(?<![a-z0-9])(windows|win32|win64|win-x64|win_64|win-64|win10|win11|w64|mingw|mingw64|msvc|"
            r"cygwin|nt-x64|nt-x86|windows_x64|windows-x64|windows_amd64)(?![a-z0-9])",
            re.IGNORECASE,
        ),
    ),
    (
        WINDOWS,
        re.compile(r"(?<![a-z0-9])win(?![a-z0-9])", re.IGNORECASE),
    ),
    (
        MACOS,
        re.compile(
            r"(?<![a-z0-9])(macos|mac-os|osx|macosx|darwin|apple|mac64|mac-arm64|mac_x64|mac-intel|"
            r"mac-arm|macos-arm64|macos-x64)(?![a-z0-9])",
            re.IGNORECASE,
        ),
    ),
    (
        MACOS,
        re.compile(r"(?<![a-z0-9])mac(?![a-z0-9])", re.IGNORECASE),
    ),
    (
        LINUX,
        re.compile(
            r"(?<![a-z0-9])(linux|gnu-linux|linux-gnu|linux-musl|musl|alpine|ubuntu|debian|fedora|"
            r"openwrt|nixos|arch-linux|archlinux|manjaro|raspbian|suse|opensuse|gentoo|kali|"
            r"linuxarm|linuxarmhf|linuxarm64|linuxx86|linuxx64|linux-arm|linux-x64)(?![a-z0-9])",
            re.IGNORECASE,
        ),
    ),
    (ANDROID, re.compile(r"(?<![a-z0-9])(android|android-arm64|android-x86_64|termux)(?![a-z0-9])", re.IGNORECASE)),
    (IOS, re.compile(r"(?<![a-z0-9])(ios|iphone|ipad)(?![a-z0-9])", re.IGNORECASE)),
    (BSD, re.compile(r"(?<![a-z0-9])(freebsd|openbsd|netbsd|dragonflybsd|bsd)(?![a-z0-9])", re.IGNORECASE)),
    (JAVA, re.compile(r"(?<![a-z0-9])(java|jre|jdk)(?![a-z0-9])", re.IGNORECASE)),
    (SOLARIS, re.compile(r"(?<![a-z0-9])(solaris|illumos|aix|haiku)(?![a-z0-9])", re.IGNORECASE)),
    (WEB, re.compile(r"(?<![a-z0-9])(wasm|webassembly|web-wasm)(?![a-z0-9])", re.IGNORECASE)),
]

# --------------------------------------------------------------------------- #
# Architecture tokens
# --------------------------------------------------------------------------- #

ARCH_X86_64 = "x86_64"
ARCH_ARM64 = "arm64"
ARCH_X86 = "x86"
ARCH_ARM = "arm"
ARCH_RISCV = "riscv64"
ARCH_UNIVERSAL = "universal"
ARCH_ANY = "any"

ARCH_LABELS = {
    ARCH_X86_64: "x86_64 / AMD64",
    ARCH_ARM64: "ARM64 / AArch64",
    ARCH_X86: "x86 (32-bit)",
    ARCH_ARM: "ARM (32-bit)",
    ARCH_RISCV: "RISC-V 64",
    ARCH_UNIVERSAL: "Universal",
    ARCH_ANY: "Any",
}

ARCH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        ARCH_X86_64,
        re.compile(
            r"(?<![a-z0-9])(x86[_-]?64|amd64|x64|win64|x86-64|64bit|64-bit|intel64|amd64-windows)(?![a-z0-9])",
            re.IGNORECASE,
        ),
    ),
    (
        ARCH_ARM64,
        re.compile(r"(?<![a-z0-9])(arm64|aarch64|armv8|arm64e|arm_64)(?![a-z0-9])", re.IGNORECASE),
    ),
    (ARCH_RISCV, re.compile(r"(?<![a-z0-9])(riscv64|risc-v64)(?![a-z0-9])", re.IGNORECASE)),
    (
        ARCH_X86,
        re.compile(r"(?<![a-z0-9])(i[3-6]86|x86|32bit|32-bit|win32|ia32)(?![a-z0-9])", re.IGNORECASE),
    ),
    (
        ARCH_ARM,
        re.compile(
            r"(?<![a-z0-9])(armv[5-8]|armhf|armel|arm32|armv7l|armv7hl|armeabi|arm-none)(?![a-z0-9])",
            re.IGNORECASE,
        ),
    ),
    (ARCH_UNIVERSAL, re.compile(r"(?<![a-z0-9])(universal|all-in-one|allinone)(?![a-z0-9])", re.IGNORECASE)),
]

#: Architectures that ship a single build for every CPU.
GENERIC_ARCH_PATTERNS = re.compile(r"(?<![a-z0-9])(any|all|noarch|generic)(?![a-z0-9])", re.IGNORECASE)

#: Python wheel tags: ``<python>-<abi>-<platform>-<arch>``.
WHEEL_TAGS = {
    "win": WINDOWS,
    "win32": WINDOWS,
    "win_amd64": WINDOWS,
    "win_ia64": WINDOWS,
    "win_arm64": WINDOWS,
    "manylinux": LINUX,
    "musllinux": LINUX,
    "linux": LINUX,
    "macosx": MACOS,
    "ios": IOS,
    "android": ANDROID,
    "freebsd": BSD,
    "any": ANY,
}

WHEEL_ARCHS = {
    "x86_64": ARCH_X86_64,
    "amd64": ARCH_X86_64,
    "x64": ARCH_X86_64,
    "aarch64": ARCH_ARM64,
    "arm64": ARCH_ARM64,
    "i686": ARCH_X86,
    "i386": ARCH_X86,
    "x86": ARCH_X86,
    "ppc64le": "ppc64le",
    "s390x": "s390x",
    "riscv64": ARCH_RISCV,
    "universal2": ARCH_UNIVERSAL,
    "universal": ARCH_UNIVERSAL,
}

# --------------------------------------------------------------------------- #
# Result container
# --------------------------------------------------------------------------- #


@dataclass
class AssetInfo:
    """Everything we can infer about a single release asset."""

    name: str
    size: int = 0
    downloads: int = 0
    url: str = ""
    kind: str = KIND_METADATA
    format: str = ""
    platforms: list[str] = field(default_factory=list)
    arches: list[str] = field(default_factory=list)
    is_binary: bool = False
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "size": self.size,
            "downloads": self.downloads,
            "url": self.url,
            "kind": self.kind,
            "format": self.format,
            "platforms": self.platforms,
            "arches": self.arches,
            "is_binary": self.is_binary,
            "notes": self.notes,
        }


def split_extension(file_name: str) -> str:
    """Return the lower-case extension of a file name (handles ``tar.gz``)."""
    name = file_name.lower()
    for compound in ("tar.gz", "tar.xz", "tar.bz2", "tar.zst", "tar.z"):
        if name.endswith("." + compound):
            return compound
    if "." not in name:
        return ""
    return name.rsplit(".", 1)[1]


def detect_wheel(file_name: str) -> tuple[list[str], list[str]]:
    """Parse a Python wheel file name into platforms and architectures.

    ``vllm-0.34.0+cpu-cp38-abi3-manylinux_2_39_x86_64.whl`` becomes
    ``(["linux"], ["x86_64"])``.
    """
    stem = file_name[: -len(".whl")] if file_name.lower().endswith(".whl") else file_name
    parts = stem.split("-")
    if len(parts) < 2:
        return [], []

    # The platform tag is the last part of the wheel name and may carry the
    # architecture as well (``manylinux_2_39_x86_64``).
    platform_part = parts[-1].lower()
    platforms: list[str] = []
    arches: list[str] = []

    for token in re.split(r"[._]", platform_part):
        if not token:
            continue
        if token in WHEEL_ARCHS:
            candidate = WHEEL_ARCHS[token]
            if candidate not in arches:
                arches.append(candidate)
            continue
        if token in WHEEL_TAGS:
            candidate = WHEEL_TAGS[token]
            if candidate not in platforms:
                platforms.append(candidate)
            continue
        if token.startswith(("manylinux", "musllinux")):
            if LINUX not in platforms:
                platforms.append(LINUX)
            continue
        if token.startswith("macosx"):
            if MACOS not in platforms:
                platforms.append(MACOS)
            continue

    if ANY in platforms:
        platforms = [ANY]
    return platforms, arches


def detect_platforms(file_name: str, extension: str | None = None) -> list[str]:
    """Detect every operating system a file name refers to."""
    extension = extension if extension is not None else split_extension(file_name)
    platforms: list[str] = []

    hint, _kind = EXTENSION_RULES.get(extension, (None, None))
    if hint:
        platforms.append(hint)

    lowered = file_name.lower()

    for platform, pattern in PLATFORM_PATTERNS:
        if platform in platforms:
            continue
        if pattern.search(lowered):
            platforms.append(platform)

    # ``.txz`` is both a FreeBSD package and a tar.xz archive, ``.pkg`` is both
    # a macOS installer and a FreeBSD package.  The tokens decide.
    if extension in {"txz", "tbz", "tbz2", "pkg", "mpkg"}:
        if BSD in platforms:
            platforms = [p for p in platforms if p not in {MACOS, LINUX}]
        elif extension == "pkg" and MACOS in platforms:
            pass
    if extension == "txz" and MACOS in platforms:
        platforms.remove(MACOS)

    # An Android APK running on a phone is also usable on Linux desktops, but
    # keep the catalog truthful: report the primary platform only.
    if ANDROID in platforms and SOURCE not in platforms:
        platforms = [p for p in platforms if p != LINUX]

    if SOURCE in platforms:
        platforms = [p for p in platforms if p != SOURCE]

    if extension == "whl":
        wheel_platforms, _ = detect_wheel(file_name)
        for platform in wheel_platforms:
            if platform not in platforms:
                platforms.append(platform)

    ordered = [p for p in PLATFORM_ORDER if p in platforms]
    return ordered


def detect_arches(file_name: str) -> list[str]:
    """Detect the CPU architectures a file name refers to."""
    lowered = file_name.lower()
    arches: list[str] = []
    for arch, pattern in ARCH_PATTERNS:
        if arch not in arches and pattern.search(lowered):
            arches.append(arch)

    # ``arm`` must not swallow ``arm64``.
    if ARCH_ARM not in arches and re.search(r"(?<![a-z0-9])arm(?![a-z0-9])", lowered):
        arches.append(ARCH_ARM)

    # Generic ``any``/``all``/``noarch`` only matters when no real arch matched.
    if not arches and GENERIC_ARCH_PATTERNS.search(lowered):
        arches.append(ARCH_ANY)

    # x86 (32 bit) must not be reported together with x86_64 unless explicit.
    if ARCH_X86 in arches and ARCH_X86_64 in arches:
        arches.remove(ARCH_X86)

    order = [ARCH_X86_64, ARCH_ARM64, ARCH_RISCV, ARCH_X86, ARCH_ARM, ARCH_UNIVERSAL, ARCH_ANY]
    return [a for a in order if a in arches]


def is_checksum(file_name: str, extension: str) -> bool:
    """True for checksums, signatures and provenance files."""
    if extension in {"sha256", "sha512", "sha1", "md5", "sha256sum", "sha512sum", "sig", "asc", "minisig", "pem", "sbom", "spdx"}:
        return True
    stem = file_name.rsplit(".", 1)[0] if "." in file_name else file_name
    if CHECKSUM_PATTERNS.search(stem) and extension not in EXTENSION_RULES:
        return True
    return bool(re.fullmatch(r"(?i)(sha256|sha512|md5|checksums?|sums?)(\.(txt|sum|asc|sig))?", file_name.strip()))


def classify_asset(file_name: str, *, size: int = 0, downloads: int = 0, url: str = "") -> AssetInfo:
    """Classify one release asset by file name."""
    extension = split_extension(file_name)
    info = AssetInfo(name=file_name, size=size, downloads=downloads, url=url)

    if is_checksum(file_name, extension):
        info.kind = KIND_CHECKSUM
        info.format = extension or "checksum"
        info.is_binary = False
        return info

    if extension in IGNORED_EXTENSIONS and extension not in EXTENSION_RULES:
        info.kind = KIND_METADATA
        info.format = extension
        return info

    hint, kind = EXTENSION_RULES.get(extension, (None, KIND_METADATA))
    info.kind = kind
    info.format = extension or "unknown"

    lowered = file_name.lower()

    if SOURCE_PATTERNS.search(lowered):
        info.kind = KIND_SOURCE
        info.platforms = [SOURCE]
        info.is_binary = False
        info.notes.append("source archive")
        return info

    if NOISE_PATTERNS.search(lowered):
        info.kind = KIND_METADATA
        info.is_binary = False
        info.notes.append("not a software release")
        return info

    if DEBUG_PATTERNS.search(lowered):
        info.kind = KIND_METADATA
        info.is_binary = False
        info.notes.append("debug symbols")
        return info

    info.platforms = detect_platforms(file_name, extension)
    info.arches = detect_arches(file_name)

    if extension == "whl":
        _wheel_platforms, wheel_arches = detect_wheel(file_name)
        for arch in wheel_arches:
            if arch not in info.arches:
                info.arches.append(arch)

    # A binary without any platform information is a portable build (a ZIP
    # that works everywhere) - it is kept, but it is not counted as Windows,
    # Linux or macOS.
    if not info.platforms and info.kind in RUNNABLE_KINDS:
        info.platforms = [ANY]
        info.notes.append("platform neutral build")

    if info.kind == KIND_ARCHIVE and info.platforms:
        info.notes.append("archive, platform inferred from the file name")

    # A binary is something a user can run or install.
    info.is_binary = info.kind in RUNNABLE_KINDS and info.kind != KIND_SOURCE

    # A source archive is never a binary, even if it is a .zip.
    if info.kind == KIND_SOURCE:
        info.is_binary = False

    return info


def classify_assets(names: Iterable[str]) -> list[AssetInfo]:
    """Convenience wrapper for lists of file names."""
    return [classify_asset(name) for name in names]


def format_label(file_format: str) -> str:
    """Human readable label for a format key."""
    special = {
        "appimage": "AppImage",
        "msi": "MSI",
        "msix": "MSIX",
        "msixbundle": "MSIX bundle",
        "appx": "APPX",
        "appxbundle": "APPX bundle",
        "msu": "Windows Update package",
        "msp": "Windows patch",
        "deb": "DEB",
        "rpm": "RPM",
        "snap": "Snap",
        "flatpak": "Flatpak",
        "flatpakref": "Flatpak ref",
        "run": "Installer script",
        "dmg": "DMG",
        "pkg": "PKG",
        "mpkg": "MPKG",
        "apk": "APK",
        "aab": "Android App Bundle",
        "ipa": "IPA",
        "whl": "Python wheel",
        "nupkg": "NuGet package",
        "gem": "RubyGem",
        "crate": "Crate",
        "exe": "EXE",
        "com": "COM",
        "bat": "BAT",
        "cmd": "CMD",
        "ps1": "PowerShell",
        "jar": "JAR",
        "wasm": "WASM",
        "zip": "ZIP",
        "7z": "7z",
        "rar": "RAR",
        "tar": "TAR",
        "tar.gz": "tar.gz",
        "tar.xz": "tar.xz",
        "tar.bz2": "tar.bz2",
        "tgz": "tgz",
        "txz": "txz",
        "sh": "Shell script",
        "elf": "ELF",
        "iso": "ISO",
        "unknown": "Unknown",
    }
    if file_format in special:
        return special[file_format]
    return (file_format or "unknown").upper()
