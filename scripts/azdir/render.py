"""Render the static AzDirectory website.

The website is a *static* site - no framework, no build step beyond this
module.  Everything is plain HTML/CSS/JS so it can be hosted on GitHub Pages
(or any static host) without a runtime.

What is rendered
----------------
``app/<slug>/index.html``      one page per application (full SEO friendly HTML)
``os/<slug>/index.html``       one listing page per operating system
``format/<slug>/index.html``   one listing page per file format
``category/<slug>/index.html`` one listing page per category
``sitemap.xml``                sitemap for search engines
``robots.txt``                 crawler rules, points at the sitemap
``CNAME``                      custom domain of the GitHub Pages deployment
``data/``                      a copy of the catalogue for the browser UI

All paths inside the generated HTML are relative, so the site works from a
sub-directory and from ``file://`` as well.
"""

from __future__ import annotations

import html
import json
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from .catalog import CATEGORY_DEFINITIONS, data_file_name, slim_record
from .classify import ARCH_LABELS, KIND_LABELS, PLATFORM_LABELS, classify_asset, format_label
from .config import (
    APPS_DATA_DIR,
    CATALOG_FILE,
    CATEGORIES_FILE,
    CUSTOM_DOMAIN,
    DATA_DIR,
    META_FILE,
    SITE_AUTHOR,
    SITE_DESCRIPTION,
    SITE_DIR,
    SITE_LANG,
    SITE_NAME,
    SITE_TAGLINE,
    SITE_URL,
    STATS_FILE,
    UPSTREAM_REPO,
)
from .util import clip, human_size, iso_now, load_yaml, normalize_url, read_json, write_json, write_text

PLATFORM_ORDER = ["windows", "linux", "macos", "android", "ios", "bsd", "java", "web", "source"]


def asset_download_url(release: dict[str, Any], file_name: str) -> str:
    """Download URL of a file that was trimmed down to its name.

    GitHub serves a release asset at
    ``<repository>/releases/download/<tag>/<file name>``.  The file name is
    percent-encoded because asset names regularly contain spaces, ``+`` and
    ``#``.  The ``repo_url`` of the record is the reliable base: the ``url`` of
    a release points at ``/releases/tag/<tag>``, which is not the download
    path.
    """
    tag = release.get("tag", "")
    repo_url = (release.get("repo_url") or "").rstrip("/")
    if not repo_url:
        url = (release.get("url") or "").rstrip("/")
        # "<repo>/releases/tag/<tag>" -> "<repo>/releases"
        if "/tag/" in url:
            repo_url = url.split("/tag/", 1)[0]
        else:
            repo_url = url
    if not repo_url:
        return ""
    return f"{repo_url}/releases/download/{quote(tag, safe='')}/{quote(file_name, safe='')}"


PLATFORM_BLURB = {
    "windows": "Everything that ships as an .exe, .msi, .msix or .appx installer.",
    "linux": "AppImages, DEB, RPM, Snap and Flatpak packages, plus bootable Linux distribution images.",
    "macos": "DMG images, PKG installers and macOS universal binaries.",
    "android": "APK and Android App Bundle packages.",
    "ios": "IPA packages for iPhone and iPad.",
    "bsd": "FreeBSD, OpenBSD and NetBSD packages.",
    "solaris": "Solaris, illumos and AIX packages.",
    "java": "Cross platform JAR builds.",
    "web": "WebAssembly builds that run inside a browser.",
    "source": "Source archives, useful for building from scratch.",
    "any": "Portable builds without any operating system in the file name.",
}

FORMAT_BLURB = {
    "exe": "Windows executables. Double click to run, no installation needed.",
    "msi": "Windows Installer packages. The standard way to install software on Windows.",
    "msix": "Modern Windows packages with sandboxing and automatic updates.",
    "appx": "Windows AppX packages used by the Microsoft Store.",
    "appimage": "Linux AppImages. Run them from anywhere, no root required.",
    "deb": "Debian and Ubuntu packages.",
    "rpm": "Packages for Fedora, RHEL, openSUSE and other RPM based distributions.",
    "snap": "Snap packages with automatic updates.",
    "flatpak": "Flatpak packages that run in a sandbox.",
    "dmg": "macOS disk images. Open them and drag the app to Applications.",
    "pkg": "macOS installer packages.",
    "apk": "Android application packages.",
    "ipa": "iOS application packages.",
    "tar.gz": "Compressed archives, the most common way to ship Linux binaries.",
    "zip": "ZIP archives, often used for portable Windows builds.",
    "iso": "Bootable operating system images. Write one to a USB stick with Balena Etcher or Rufus, or attach it to a virtual machine.",
    "img": "Raw disk images for single board computers and virtual machines.",
    "img.gz": "Gzip compressed disk images, the usual format for single board computer and media-centre images.",
    "img.xz": "xz compressed disk images - Armbian, DietPi and similar projects publish them this way.",
    "img.bz2": "bzip2 compressed disk images.",
    "img.zst": "zstd compressed disk images.",
    "vhd": "Hyper-V virtual disk images.",
    "vhdx": "Hyper-V virtual disk images (the newer VHDX format).",
    "vmdk": "VMware virtual disk images.",
    "vdi": "VirtualBox disk images.",
    "qcow2": "QEMU / KVM copy-on-write disk images.",
    "ova": "Open Virtualization Appliance archives: import them into VirtualBox, VMware or Proxmox.",
    "ovf": "Open Virtualization Format appliance descriptions.",
    "wim": "Windows Imaging Format files, used to capture and deploy Windows installations.",
}

#: Inline star mark used on cards and application pages.  A drawn mark keeps
#: the catalogue free of emoji glyphs that render differently per platform.
STAR_ICON = (
    '<svg class="meta-icon" viewBox="0 0 16 16" width="12" height="12" '
    'aria-hidden="true" focusable="false"><path d="M8 1.6l1.9 3.9 4.3.6-3.1 3 '
    '.7 4.3L8 11.4l-3.8 2 .7-4.3-3.1-3 4.3-.6z" fill="none" '
    'stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>'
)

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

FORMAT_GROUP = {
    "exe": "windows",
    "msi": "windows",
    "msix": "windows",
    "msixbundle": "windows",
    "appx": "windows",
    "appxbundle": "windows",
    "msu": "windows",
    "msp": "windows",
    "cab": "windows",
    "com": "windows",
    "bat": "windows",
    "cmd": "windows",
    "ps1": "windows",
    "appimage": "linux",
    "deb": "linux",
    "rpm": "linux",
    "snap": "linux",
    "flatpak": "linux",
    "flatpakref": "linux",
    "run": "linux",
    "sh": "linux",
    "dmg": "macos",
    "pkg": "macos",
    "mpkg": "macos",
    "apk": "android",
    "aab": "android",
    "ipa": "ios",
    "jar": "java",
    "war": "java",
    "wasm": "web",
    # Bootable installation media belong on the platform pages of the OS they
    # install (plus the neutral "any" page for images that ship no OS name).
    "iso": "any",
    "img": "any",
    "img.gz": "any",
    "img.xz": "any",
    "img.bz2": "any",
    "img.zst": "any",
    "vhd": "any",
    "vhdx": "any",
    "vmdk": "any",
    "vdi": "any",
    "qcow2": "any",
    "ova": "any",
    "wim": "windows",
}


def esc(value: Any) -> str:
    """HTML escape."""
    return html.escape(str(value if value is not None else ""), quote=True)


def slug_for_platform(platform: str) -> str:
    return platform


# --------------------------------------------------------------------------- #
# Shared page chrome
# --------------------------------------------------------------------------- #

HEAD = """<!DOCTYPE html>
<html lang="{lang}" dir="{dir}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="author" content="{author}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" type="application/atom+xml" title="{site_name} - latest releases" href="{base}releases.xml">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:site_name" content="{site_name}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="theme-color" content="#0b1220">
<link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{base}assets/css/main.css">
<script>window.AZDIR = {{ base: "{base}", site: "{site_name}", url: "{site_url}" }};</script>
</head>
<body data-base="{base}">
<a class="skip-link" href="#main">Skip to content</a>
{header}
<main id="main">
{content}
</main>
{footer}
<script src="{base}assets/js/i18n.js"></script>
<script src="{base}assets/js/common.js"></script>
{scripts}
</body>
</html>
"""

HEADER = """<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="{base}index.html">
      <img src="{base}assets/logo.svg" alt="" width="34" height="34">
      <span class="brand-text"><strong>{site_name}</strong><small>{site_tagline}</small></span>
    </a>
    <button class="nav-toggle" aria-expanded="false" aria-controls="site-nav" data-i18n-attr="aria-label:menu"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M3 6h14M3 10h14M3 14h14"/></svg></button>
    <nav id="site-nav" class="site-nav">
      <a href="{base}browse.html" data-i18n="browse">Browse</a>
      <a href="{base}releases.html" data-i18n="releases_nav">Releases</a>
      <a href="{base}stats.html" data-i18n="stats">Stats</a>
      <a href="{base}about.html" data-i18n="about">About</a>
      <a href="{upstream}" rel="noopener" target="_blank" class="btn btn-ghost">GitHub</a>
    </nav>
    <button class="cmdk-trigger" type="button" data-cmdk-open aria-haspopup="dialog">
      <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true" focusable="false"><circle cx="7" cy="7" r="4.4"/><path d="M10.3 10.3L14 14" stroke-linecap="round"/></svg>
      <span class="cmdk-trigger-label">Search</span>
      <kbd>Ctrl K</kbd>
    </button>
  </div>
</header>"""

FOOTER = """<footer class="site-footer">
  <div class="container footer-grid">
    <div>
      <h3>{site_name}</h3>
      <p>{site_description}</p>
    </div>
    <div>
      <h4 data-i18n="explore">Explore</h4>
      <ul>
        <li><a href="{base}browse.html" data-i18n="browse">Browse</a></li>
        <li><a href="{base}releases.html" data-i18n="releases_nav">Releases</a></li>
        <li><a href="{base}browse.html?os=windows">Windows</a></li>
        <li><a href="{base}browse.html?os=linux">Linux</a></li>
        <li><a href="{base}browse.html?os=macos">macOS</a></li>
        <li><a href="{base}stats.html" data-i18n="stats">Stats</a></li>
      </ul>
    </div>
    <div>
      <h4 data-i18n="project">Project</h4>
      <ul>
        <li><a href="{base}about.html" data-i18n="about">About</a></li>
        <li><a href="{base}policy.html" data-i18n="policy">Policy</a></li>
        <li><a href="{base}api.html" data-i18n="api">API</a></li>
        <li><a href="{base}contribute.html" data-i18n="contribute">Contribute</a></li>
        <li><a href="{upstream}" rel="noopener" target="_blank">Source code</a></li>
      </ul>
    </div>
    <div>
      <h4 data-i18n="data">Data</h4>
      <ul>
        <li><a href="{base}data/catalog.json">catalog.json</a></li>
        <li><a href="{base}data/catalog.csv">catalog.csv</a></li>
        <li><a href="{base}data/releases.json">releases.json</a></li>
        <li><a href="{base}data/facets.json">facets.json</a></li>
        <li><a href="{base}data/index.json">API index</a></li>
        <li><a href="{base}data/stats.json">stats.json</a></li>
        <li><a href="{base}releases.xml">Atom feed</a></li>
        <li><a href="{base}sitemap.xml">sitemap.xml</a></li>
      </ul>
      <p class="muted small">Updated {updated}</p>
    </div>
  </div>
  <div class="container footer-bottom">
    <p>Data comes from GitHub Releases. Every project keeps its own licence.</p>
    <p><a href="{upstream}" rel="noopener" target="_blank">{site_name}</a> · <a href="{upstream}/blob/main/LICENSE" rel="noopener" target="_blank">AzDirectory Community License v1.1</a></p>
  </div>
</footer>"""


def render_page(
    *,
    title: str,
    description: str,
    content: str,
    base: str = "",
    canonical: str = "",
    scripts: str = "",
    updated: str = "",
    lang: str = SITE_LANG,
) -> str:
    """Render a full HTML document."""
    header = HEADER.format(
        base=base,
        site_name=SITE_NAME,
        site_tagline=SITE_TAGLINE,
        upstream=UPSTREAM_REPO,
    )
    footer = FOOTER.format(
        base=base,
        site_name=SITE_NAME,
        site_description=SITE_DESCRIPTION,
        upstream=UPSTREAM_REPO,
        updated=updated,
    )
    return HEAD.format(
        lang=lang,
        dir="rtl" if lang == "fa" else "ltr",
        title=esc(title),
        description=esc(description),
        author=SITE_AUTHOR,
        canonical=esc(canonical or f"{SITE_URL}/"),
        base=base,
        site_name=SITE_NAME,
        site_url=SITE_URL,
        header=header,
        content=content,
        footer=footer,
        scripts=scripts,
    )


# --------------------------------------------------------------------------- #
# Application page
# --------------------------------------------------------------------------- #


def monogram_mark(
    name: str,
    size: int = 76,
    *,
    class_name: str = "app-icon",
    decorative: bool = False,
) -> str:
    """A project monogram taken from the first letter of the name.

    The catalogue deliberately does not render the GitHub owner avatar as the
    application icon: that is the maintainer's identity, not the project's.
    """
    letter = "?"
    for character in str(name or ""):
        if character.isalnum():
            letter = character.upper()
            break
    a11y = (
        'aria-hidden="true" focusable="false"'
        if decorative
        else f'role="img" aria-label="{esc(str(name or "application"))}"'
    )
    return (
        f'<svg class="{esc(class_name)}" viewBox="0 0 24 24" width="{size}" height="{size}" '
        f'{a11y}>'
        f'<rect x="1" y="1" width="22" height="22" rx="6" fill="var(--color-canvas-inset)" '
        f'stroke="currentColor" stroke-width="1.1"/>'
        f'<text x="12" y="16.4" text-anchor="middle" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" '
        f'font-size="12" font-weight="700" fill="currentColor">{esc(letter)}</text></svg>'
    )


def app_card_html(record: dict[str, Any]) -> str:
    """A compact application card, used for the "similar applications" rail."""
    platforms = "".join(platform_badge(p) for p in record.get("platforms", [])[:4])
    license_name = record.get("license") or ""
    archived = '<span class="badge badge-archived">archived</span>' if record.get("archived") else ""
    return f"""<a class="app-card" href="../../app/{esc(record.get('slug', ''))}/">
  {monogram_mark(record.get('name', ''), 42, class_name='app-mono', decorative=True)}
  <div class="app-body">
    <h3>{esc(record.get('name', ''))}</h3>
    <p class="app-owner">{esc(record.get('id', ''))}</p>
    <p class="app-desc">{esc(record.get('description', ''))}</p>
    <div class="badges">{platforms}{archived}</div>
    <div class="app-meta">
      <span class="meta-stars">{STAR_ICON}{record.get('stars', 0):,}</span>
      <span>{esc(record.get('language') or '-')}</span>
      {f'<span>{esc(license_name)}</span>' if license_name else ''}
    </div>
  </div>
</a>"""


def platform_label(platform: str) -> str:
    return PLATFORM_LABELS.get(platform, platform.title())


def platform_badge(platform: str) -> str:
    label = platform_label(platform)
    return f'<span class="badge badge-{esc(platform)}">{esc(label)}</span>'


def format_badge(file_format: str) -> str:
    return f'<span class="badge badge-format">{esc(format_label(file_format))}</span>'


def category_label(category: str) -> str:
    """Display label of a category slug, falling back to the slug itself."""
    label = CATEGORY_DEFINITIONS.get(category, "")
    if label:
        return label
    return category.replace("-", " ").title()


def asset_row(asset: dict[str, Any]) -> str:
    platforms = " ".join(platform_badge(p) for p in asset.get("platforms", []))
    arches = ", ".join(ARCH_LABELS.get(a, a) for a in asset.get("arches", []))
    size = human_size(asset.get("size"))
    downloads = asset.get("downloads", 0)
    # A trimmed release never stored its counters, so "0" must not be printed
    # as "no downloads yet".
    download_text = (
        "not counted" if downloads is None
        else f"{downloads:,} downloads" if downloads else "no downloads yet"
    )
    url = asset.get("url", "")
    name = asset.get("name", "")
    return f"""      <tr>
        <td class="asset-name"><a href="{esc(url)}" rel="noopener" target="_blank">{esc(name)}</a></td>
        <td>{platforms}</td>
        <td>{esc(arches) or '-'}</td>
        <td class="num">{esc(size)}</td>
        <td class="num">{esc(download_text)}</td>
        <td class="asset-actions"><a class="btn btn-small" href="{esc(url)}" rel="noopener" target="_blank" download>Download</a><button class="btn btn-small btn-ghost copy-btn" type="button" data-copy="{esc(url)}" aria-label="Copy download link">Copy</button></td>
      </tr>"""


def release_cadence(releases: list[dict[str, Any]], months: int = 12) -> list[dict[str, Any]]:
    """Count indexed releases per calendar month over the last ``months``."""
    today = datetime.now(timezone.utc)
    buckets: list[dict[str, Any]] = []
    index: dict[str, dict[str, Any]] = {}
    for offset in range(months - 1, -1, -1):
        year = today.year
        month = today.month - offset
        while month <= 0:
            month += 12
            year -= 1
        key = f"{year:04d}-{month:02d}"
        bucket = {"key": key, "label": f"{MONTH_SHORT[month - 1]} {year}", "count": 0}
        buckets.append(bucket)
        index[key] = bucket
    for release in releases:
        key = str(release.get("published_at") or "")[:7]
        if key in index:
            index[key]["count"] += 1
    return buckets


def cadence_html(releases: list[dict[str, Any]]) -> str:
    buckets = release_cadence(releases)
    total = sum(bucket["count"] for bucket in buckets)
    if not total:
        return '<p class="muted">No indexed releases in the last twelve months.</p>'
    maximum = max(bucket["count"] for bucket in buckets) or 1
    bars = []
    for bucket in buckets:
        percent = round(bucket["count"] / maximum * 100)
        bars.append(
            f'<span class="cadence-bar" title="{esc(bucket["label"])}: '
            f'{bucket["count"]} release{"s" if bucket["count"] != 1 else ""}">'
            f'<span style="height:{percent}%"></span></span>'
        )
    return f"""<div class="cadence">
      <div class="cadence-chart" role="img" aria-label="Indexed releases per month over the last twelve months">
        {''.join(bars)}
      </div>
      <div class="cadence-axis"><span>{esc(buckets[0]['label'])}</span><span>{esc(buckets[-1]['label'])}</span></div>
      <p class="muted small">{total} indexed release{'s' if total != 1 else ''} in the last twelve months.</p>
    </div>"""


def render_app_page(
    record: dict[str, Any],
    *,
    base: str = "../../",
    updated: str = "",
    similar: list[dict[str, Any]] | None = None,
) -> str:
    """Render the detail page of one application."""
    slug = record["slug"]
    platforms = record.get("platforms", [])
    formats = record.get("formats", [])
    latest = record.get("latest_release") or {}
    releases = record.get("releases", [])

    platform_html = "".join(platform_badge(p) for p in platforms)
    format_html = "".join(format_badge(f) for f in formats)
    archived_html = '<span class="badge badge-archived">archived</span>' if record.get("archived") else ""

    # --- download matrix -------------------------------------------------- #
    # The newest release keeps the full asset metadata, but a release that was
    # trimmed to file names still has everything a download link needs: the
    # repository URL plus the tag and the file name give
    # ``<repository>/releases/download/<tag>/<file name>``, and the classifier
    # tells us which platform, architecture and format that name implies.
    matrix_rows: list[str] = []
    latest_assets = latest.get("assets", [])
    latest = dict(latest)
    latest["repo_url"] = record.get("repo_url", "")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for asset in latest_assets:
        if isinstance(asset, dict):
            if not asset.get("is_binary"):
                continue
            resolved = asset
        else:
            info = classify_asset(str(asset), context=record.get("id", ""))
            if not info.is_binary:
                continue
            resolved = {
                "format": info.format,
                "platforms": info.platforms,
                "arches": info.arches,
                "url": asset_download_url(latest, str(asset)),
                "trimmed": True,
            }
        for platform in resolved.get("platforms") or ["other"]:
            grouped[platform].append(resolved)

    # Every platform that has a file gets a row, in the canonical order and
    # with anything unexpected (portable builds, "solaris") after it.
    platform_order = PLATFORM_ORDER + [
        value for value in grouped if value not in PLATFORM_ORDER
    ]
    for platform in platform_order:
        assets = grouped.get(platform)
        if not assets:
            continue
        links = []
        for asset in assets:
            arch = asset.get("arches") or []
            arch_label = ", ".join(ARCH_LABELS.get(a, a) for a in arch)
            suffix = f" · {esc(arch_label)}" if arch_label else ""
            size = human_size(asset.get("size")) if not asset.get("trimmed") else ""
            links.append(
                f'<li><a href="{esc(asset.get("url", ""))}" rel="noopener" target="_blank" download>'
                f'{esc(format_label(asset.get("format", "")))}{suffix}</a>'
                + (f'<span class="muted small"> · {esc(size)}</span>' if size else "") +
                "</li>"
            )
        matrix_rows.append(
            f"""      <tr>
        <th scope="row">{platform_badge(platform)}</th>
        <td><ul class="download-list">{''.join(links)}</ul></td>
      </tr>"""
        )

    matrix = (
        "\n".join(matrix_rows)
        if matrix_rows
        else '<tr><td colspan="2" class="muted">No downloadable binaries in the latest release.</td></tr>'
    )

    # --- release history -------------------------------------------------- #
    release_rows: list[str] = []
    for release in releases:
        raw_assets = release.get("assets", [])
        # Older releases only store the file names, the newest ones the full
        # asset metadata.
        release_assets = [a for a in raw_assets if isinstance(a, dict) and a.get("is_binary")]
        rel_platforms: list[str] = list(release.get("platforms", []))
        rel_formats: list[str] = list(release.get("formats", []))
        if not rel_platforms:
            for asset in release_assets:
                for platform in asset.get("platforms", []):
                    if platform not in rel_platforms:
                        rel_platforms.append(platform)
        if not rel_formats:
            for asset in release_assets:
                file_format = asset.get("format", "")
                if file_format not in rel_formats:
                    rel_formats.append(file_format)
        asset_count = release.get("asset_count") or len(release_assets) or len(raw_assets)
        if not asset_count and not rel_platforms:
            continue
        published = (release.get("published_at") or "")[:10]
        tag = release.get("tag", "")
        prerelease = ' <span class="badge badge-pre">pre-release</span>' if release.get("prerelease") else ""
        release_rows.append(
            f"""      <tr>
        <td><a href="{esc(release.get('html_url', ''))}" rel="noopener" target="_blank"><code>{esc(tag)}</code></a>{prerelease}</td>
        <td class="num">{esc(published)}</td>
        <td>{' '.join(platform_badge(p) for p in rel_platforms)}</td>
        <td>{' '.join(format_badge(f) for f in rel_formats)}</td>
        <td class="num">{asset_count}</td>
      </tr>"""
        )

    release_table = (
        "\n".join(release_rows)
        if release_rows
        else '<tr><td colspan="5" class="muted">No releases with binaries yet.</td></tr>'
    )

    # --- assets of the latest release ------------------------------------- #
    asset_rows: list[str] = []
    for asset in latest.get("assets", []):
        if isinstance(asset, dict):
            if asset.get("is_binary"):
                asset_rows.append(asset_row(asset))
            continue
        info = classify_asset(str(asset), context=record.get("id", ""))
        if not info.is_binary:
            continue
        asset_rows.append(
            asset_row({
                "name": str(asset),
                "format": info.format,
                "platforms": info.platforms,
                "arches": info.arches,
                "kind": info.kind,
                "url": asset_download_url(latest, str(asset)),
                "downloads": None,
            })
        )
    asset_table = (
        "\n".join(asset_rows)
        if asset_rows
        else '<tr><td colspan="6" class="muted">No assets.</td></tr>'
    )

    tags = record.get("tags", [])[:16]
    tag_html = "".join(f'<a class="tag" href="{base}browse.html?q={esc(tag)}">{esc(tag)}</a>' for tag in tags)

    repo_url = record.get("repo_url", "")
    homepage = normalize_url(record.get("homepage", ""))
    owner = record.get("owner", "")
    stars = record.get("stars", 0)
    forks = record.get("forks", 0)
    license_name = record.get("license") or "Unknown"
    language = record.get("language") or "-"
    correction_url = (
        f"{UPSTREAM_REPO}/issues/new?title="
        + quote(f"Correction: {record.get('name', '')} ({slug})", safe="")
        + "&body="
        + quote(
            f"Application page: {SITE_URL}/app/{slug}/\n"
            f"Repository: {repo_url}\n\nWhat is wrong?\n",
            safe="",
        )
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": record.get("name", ""),
        "applicationCategory": record.get("category", ""),
        "operatingSystem": ", ".join(PLATFORM_LABELS.get(p, p) for p in platforms),
        "description": record.get("description", ""),
        "url": repo_url,
        "codeRepository": repo_url,
        "downloadUrl": latest.get("url", ""),
        "license": license_name,
        "applicationSubCategory": ", ".join(format_label(f) for f in formats),
        "author": {"@type": "Organization", "name": owner},
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "softwareVersion": latest.get("tag", ""),
        "dateModified": record.get("last_release_at", ""),
        # GitHub stars are a real interaction counter.  The catalogue does not
        # invent a star rating, because that would be a fabricated review score.
        "interactionStatistic": {
            "@type": "InteractionCounter",
            "interactionType": "https://schema.org/LikeAction",
            "userInteractionCount": stars,
        },
    }

    similar_html = ""
    if similar:
        cards = "".join(app_card_html(item) for item in similar)
        similar_html = f"""
<section class="container section">
  <h2>Similar applications</h2>
  <p class="section-lead">Projects in the same category, ranked by shared tags and stars.</p>
  <div class="app-grid">{cards}</div>
</section>"""

    body = f"""
<section class="app-hero">
  <div class="container app-hero-grid">
    {monogram_mark(record.get("name", ""), 76)}
    <div class="app-hero-main">
      <p class="crumbs"><a href="{base}index.html">{esc(SITE_NAME)}</a> / <a href="{base}browse.html?category={esc(record.get('category', ''))}">{esc(record.get('category', '').replace('-', ' '))}</a></p>
      <h1>{esc(record.get('name', ''))}</h1>
      <p class="app-owner"><a href="https://github.com/{esc(owner)}" rel="noopener" target="_blank">{esc(owner)}</a> / <a href="{esc(repo_url)}" rel="noopener" target="_blank">{esc(record.get('repo_name', ''))}</a></p>
      <p class="app-description">{esc(record.get('description', '') or 'No description provided.')}</p>
      <div class="badges">{platform_html}{format_html}{archived_html}</div>
      {('<p class="muted small">This repository is archived by its owner. The release links stay available for reference, but the project may no longer be maintained.</p>') if record.get('archived') else ''}
      <div class="app-stats">
        <span><span class="meta-with-icon">{STAR_ICON}{stars:,} stars</span></span><span>{forks:,} forks</span><span>{esc(language)}</span><span>{esc(license_name)}</span>
      </div>
    </div>
    <div class="app-hero-actions">
      <a class="btn btn-primary" href="{esc(latest.get('url') or repo_url)}" rel="noopener" target="_blank">Latest release</a>
      <a class="btn" href="{esc(repo_url)}" rel="noopener" target="_blank">Repository</a>
      {f'<a class="btn btn-ghost" href="{esc(homepage)}" rel="noopener" target="_blank">Website</a>' if homepage else ''}
    </div>
  </div>
</section>

<section class="container section">
  <h2 data-i18n="downloads">Downloads</h2>
  <p class="section-lead">The newest release ({esc(latest.get('tag', 'n/a'))}), grouped by operating system.</p>
  <div class="table-wrap">
    <table class="matrix">
      <tbody>
{matrix}
      </tbody>
    </table>
  </div>
</section>

<section class="container section">
  <h2 data-i18n="latest_assets">Latest release assets</h2>
  <div class="table-wrap">
    <table class="data-table">
      <thead><tr><th>File</th><th>Platform</th><th>Architecture</th><th class="num">Size</th><th class="num">Downloads</th><th>Get</th></tr></thead>
      <tbody>
{asset_table}
      </tbody>
    </table>
  </div>
</section>

<section class="container section">
  <h2 data-i18n="release_history">Release history</h2>
  <div class="table-wrap">
    <table class="data-table">
      <thead><tr><th>Version</th><th class="num">Date</th><th>Platforms</th><th>Formats</th><th class="num">Files</th></tr></thead>
      <tbody>
{release_table}
      </tbody>
    </table>
  </div>
</section>

<section class="container section">
  <h2>Release cadence</h2>
  <p class="section-lead">How often this project published an indexed release over the last twelve months.</p>
  {cadence_html(releases)}
</section>

<section class="container section">
  <h2 data-i18n="about_project">About this project</h2>
  <div class="grid-2">
    <div class="card">
      <h3>Repository</h3>
      <ul class="link-list">
        <li><a href="{esc(repo_url)}" rel="noopener" target="_blank">{esc(repo_url)}</a></li>
        <li><a href="{esc(repo_url)}/releases" rel="noopener" target="_blank">All releases on GitHub</a></li>
        <li><a href="{esc(repo_url)}/issues" rel="noopener" target="_blank">Issues</a></li>
        <li><a href="{esc(correction_url)}" rel="noopener" target="_blank">Report a correction</a></li>
      </ul>
    </div>
    <div class="card">
      <h3>Details</h3>
      <dl class="def-list">
        <dt>First release</dt><dd>{esc((record.get('first_release_at') or '')[:10] or '-')}</dd>
        <dt>Latest release</dt><dd>{esc((record.get('last_release_at') or '')[:10] or '-')}</dd>
        <dt>Releases indexed</dt><dd>{record.get('releases_count', 0)}</dd>
        <dt>Binary files</dt><dd>{record.get('assets_count', 0)}</dd>
        <dt>Total downloads</dt><dd>{record.get('total_downloads', 0):,}</dd>
        <dt>Language</dt><dd>{esc(language)}</dd>
        <dt>License</dt><dd>{esc(license_name)}</dd>
      </dl>
    </div>
  </div>
  {f'<div class="tags">{tag_html}</div>' if tag_html else ''}
</section>
{similar_html}

<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>
"""

    canonical = f"{SITE_URL}/app/{slug}/"
    return render_page(
        title=f"{record.get('name', '')} - {SITE_NAME}",
        description=f"{record.get('description', '') or record.get('name', '')} - download {record.get('name', '')} for {', '.join(PLATFORM_LABELS.get(p, p) for p in platforms)} from GitHub Releases.",
        content=body,
        base=base,
        canonical=canonical,
        updated=updated,
    )


# --------------------------------------------------------------------------- #
# Listing pages
# --------------------------------------------------------------------------- #


def render_listing_page(
    *,
    title: str,
    description: str,
    heading: str,
    lead: str,
    kind: str,
    value: str,
    base: str = "../../",
    canonical: str = "",
    updated: str = "",
) -> str:
    """Render a listing page that renders its entries in the browser."""
    body = f"""
<section class="page-head">
  <div class="container">
    <p class="crumbs"><a href="{base}index.html">{esc(SITE_NAME)}</a> / <a href="{base}browse.html">Browse</a></p>
    <h1>{esc(heading)}</h1>
    <p class="lead">{esc(lead)}</p>
    <p class="search-inline">
      <input type="search" id="quick-search" placeholder="Search {esc(heading)}..." aria-label="Search" autocomplete="off">
      <a class="btn btn-ghost" href="{base}browse.html">Open full browser</a>
      <a class="btn btn-ghost" href="{base}data/list/{esc(kind)}/{esc(quote(str(value), safe=''))}.json" download>Download as JSON</a>
    </p>
  </div>
</section>

<section class="container section">
  <h2 class="sr-only">Applications</h2>
  <div id="listing" class="app-grid" data-listing-kind="{esc(kind)}" data-listing-value="{esc(value)}">
    <p class="loading" data-i18n="loading">Loading the catalogue...</p>
  </div>
  <div class="listing-more">
    <button class="btn" id="listing-more" hidden data-i18n="load_more">Load more</button>
  </div>
</section>

<script src="{base}assets/js/browse.js"></script>
"""
    return render_page(
        title=title,
        description=description,
        content=body,
        base=base,
        canonical=canonical or f"{SITE_URL}/{kind}/{value}/",
        scripts="",
        updated=updated,
    )


# --------------------------------------------------------------------------- #
# Cross-catalogue data
# --------------------------------------------------------------------------- #


def build_release_feed(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The newest release of every application, newest first.

    Only releases with a downloadable file count.  A release that was trimmed
    down to its file names still counts: the classifier recovers platform and
    format from the name, and the download link follows from the release URL,
    so an application is not dropped from the feed just because its record was
    compacted.
    """
    items: list[dict[str, Any]] = []
    for record in records:
        latest = record.get("latest_release") or {}
        assets = [
            asset for asset in latest.get("assets", [])
            if isinstance(asset, dict) and asset.get("is_binary")
        ]
        trimmed = [
            name for name in latest.get("assets", [])
            if not isinstance(name, dict)
        ]
        if not assets and not trimmed:
            continue
        platforms: list[str] = []
        formats: list[str] = []
        for asset in assets:
            for platform in asset.get("platforms", []):
                if platform not in platforms:
                    platforms.append(platform)
            file_format = asset.get("format", "")
            if file_format and file_format not in formats:
                formats.append(file_format)
        for name in trimmed:
            info = classify_asset(str(name), context=record.get("id", ""))
            if not info.is_binary:
                continue
            for platform in info.platforms:
                if platform not in platforms:
                    platforms.append(platform)
            if info.format and info.format not in formats:
                formats.append(info.format)
        if not platforms and not formats:
            continue
        platforms.sort(key=lambda p: PLATFORM_ORDER.index(p) if p in PLATFORM_ORDER else 99)
        items.append({
            "slug": record["slug"],
            "name": record.get("name", ""),
            "id": record.get("id", ""),
            "category": record.get("category", "other"),
            "tag": latest.get("tag") or latest.get("name") or "",
            "published_at": latest.get("published_at") or "",
            "url": latest.get("url") or (record.get("repo_url", "") + "/releases"),
            "prerelease": bool(latest.get("prerelease")),
            "assets": len(assets),
            "platforms": platforms,
            "formats": formats,
        })
    items.sort(key=lambda item: item.get("published_at") or "", reverse=True)
    return items


def build_release_activity(records: list[dict[str, Any]], months: int = 12) -> dict[str, Any]:
    """Indexed releases per calendar month, for the statistics page."""
    today = datetime.now(timezone.utc)
    buckets: list[dict[str, Any]] = []
    index: dict[str, dict[str, Any]] = {}
    for offset in range(months - 1, -1, -1):
        year = today.year
        month = today.month - offset
        while month <= 0:
            month += 12
            year -= 1
        key = f"{year:04d}-{month:02d}"
        bucket = {
            "key": key,
            "label": f"{MONTH_SHORT[month - 1]} {year}",
            "short": MONTH_SHORT[month - 1],
            "releases": 0,
            "apps": 0,
        }
        buckets.append(bucket)
        index[key] = bucket
    apps: dict[str, set[str]] = {key: set() for key in index}
    for record in records:
        slug = record.get("slug", "")
        for release in record.get("releases", []):
            key = str(release.get("published_at") or "")[:7]
            if key in index:
                index[key]["releases"] += 1
                apps[key].add(slug)
    for key, bucket in index.items():
        bucket["apps"] = len(apps[key])
    return {
        "generated_at": iso_now(),
        "months": buckets,
        "total": sum(bucket["releases"] for bucket in buckets),
        "applications": len(records),
    }


def render_atom_feed(items: list[dict[str, Any]], updated_at: str) -> str:
    entries: list[str] = []
    for item in items[:60]:
        page_url = f"{SITE_URL}/app/{item['slug']}/"
        platforms = ", ".join(PLATFORM_LABELS.get(p, p) for p in item.get("platforms", []))
        summary = (
            f"{item['name']} published {item['tag'] or 'a new release'}"
            + (f" for {platforms}" if platforms else "")
            + f" ({item['assets']} downloadable file{'s' if item['assets'] != 1 else ''})."
        )
        entries.append(
            f"""  <entry>
    <title>{xml_escape((item['name'] + ' ' + item['tag']).strip())}</title>
    <link rel="alternate" type="text/html" href="{xml_escape(page_url)}"/>
    <link rel="related" href="{xml_escape(item['url'])}"/>
    <id>{xml_escape(page_url)}#{xml_escape(item['tag'] or item['published_at'])}</id>
    <updated>{xml_escape(item['published_at'] or updated_at)}</updated>
    <summary>{xml_escape(summary)}</summary>
  </entry>"""
        )
    feed_updated = items[0]["published_at"] if items else updated_at
    body = "\n".join(entries)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>{xml_escape(SITE_NAME)} - latest releases</title>
  <subtitle>{xml_escape(SITE_DESCRIPTION)}</subtitle>
  <link rel="self" type="application/atom+xml" href="{xml_escape(SITE_URL + '/releases.xml')}"/>
  <link rel="alternate" type="text/html" href="{xml_escape(SITE_URL + '/releases.html')}"/>
  <id>{xml_escape(SITE_URL + '/releases.xml')}</id>
  <updated>{xml_escape(feed_updated)}</updated>
  <author><name>{xml_escape(SITE_AUTHOR)}</name></author>
{body}
</feed>
"""


# --------------------------------------------------------------------------- #
# Public API files
#
# Everything below is written into ``site/data/`` during the render, so the
# public JSON API is part of the deployment and never has to be rebuilt by
# hand.  The rules are simple: a consumer should be able to fetch exactly the
# slice it needs, and the slices the browser itself loads should be small.
# --------------------------------------------------------------------------- #


def write_list_files(
    target_data: Path,
    by_platform: dict[str, list[dict[str, Any]]],
    by_format: dict[str, list[dict[str, Any]]],
    by_category: dict[str, list[dict[str, Any]]],
) -> dict[str, int]:
    """Pre-filtered lists, one file per facet value.

    A listing page that only shows Linux downloads should not have to download
    the whole catalogue and filter in the browser, and neither should a
    consumer.  Each file holds the slim records of one facet value.
    """
    sizes: dict[str, int] = {}
    for folder, groups in (
        ("os", by_platform),
        ("format", by_format),
        ("category", by_category),
    ):
        directory = target_data / "list" / folder
        directory.mkdir(parents=True, exist_ok=True)
        for value, records in groups.items():
            if not value:
                continue
            payload = sorted(
                (slim_record(record) for record in records),
                key=lambda item: int(item.get("stars") or 0),
                reverse=True,
            )
            write_json(directory / f"{value}.json", payload)
            sizes[f"list/{folder}/{value}.json"] = len(payload)
    return sizes


def write_facets_json(
    target_data: Path,
    by_platform: dict[str, list[dict[str, Any]]],
    by_format: dict[str, list[dict[str, Any]]],
    by_category: dict[str, list[dict[str, Any]]],
    by_arch: dict[str, list[dict[str, Any]]],
    by_language: dict[str, list[dict[str, Any]]],
    by_license: dict[str, list[dict[str, Any]]],
) -> None:
    """Every filter value with its label and its application count.

    A consumer building a filter UI reads this instead of counting records, and
    learns the display label of a value such as ``appimage`` at the same time.
    """
    def entries(
        groups: dict[str, list[dict[str, Any]]], label_fn,
    ) -> list[dict[str, Any]]:
        rows = [
            {"value": value, "label": label_fn(value), "apps": len(records)}
            for value, records in groups.items() if value
        ]
        rows.sort(key=lambda row: (-row["apps"], str(row["value"])))
        return rows

    payload = {
        "platform": entries(by_platform, platform_label),
        "format": entries(by_format, format_label),
        "category": entries(by_category, category_label),
        "architecture": entries(
            by_arch, lambda value: ARCH_LABELS.get(value, value),
        ),
        "language": entries(by_language, lambda value: value),
        "license": entries(by_license, lambda value: value or "no license"),
    }
    write_json(target_data / "facets.json", payload)


def write_catalog_csv(target_data: Path, records: list[dict[str, Any]]) -> None:
    """The whole catalogue as CSV, so a download needs no JavaScript."""
    header = [
        "name", "repository", "category", "platforms", "formats", "architectures",
        "stars", "forks", "language", "license", "releases", "files",
        "downloads", "first_release", "last_release", "repo_url", "homepage",
        "archived",
    ]

    def cells(record: dict[str, Any]) -> list[str]:
        return [
            record.get("name", ""),
            record.get("id", ""),
            record.get("category", ""),
            " ".join(record.get("platforms", [])),
            " ".join(record.get("formats", [])),
            " ".join(record.get("arches", [])),
            str(record.get("stars", 0)),
            str(record.get("forks", 0)),
            record.get("language", ""),
            record.get("license", ""),
            str(record.get("releases_count", 0)),
            str(record.get("assets_count", 0)),
            str(record.get("total_downloads", 0)),
            (record.get("first_release_at") or "")[:10],
            (record.get("last_release_at") or "")[:10],
            record.get("repo_url", ""),
            record.get("homepage", ""),
            "yes" if record.get("archived") else "no",
        ]

    lines = [",".join(header)]
    for record in sorted(records, key=lambda item: str(item.get("name", "")).lower()):
        lines.append(
            ",".join(
                '"' + str(cell).replace('"', '""') + '"' for cell in cells(record)
            )
        )
    # A BOM keeps Excel happy with the UTF-8 file.
    write_text(target_data / "catalog.csv", "\ufeff" + "\r\n".join(lines) + "\r\n")


def write_api_index(
    target_data: Path,
    *,
    catalog_size: int,
    slim_size: int,
    list_sizes: dict[str, int],
    updated_at: str,
) -> None:
    """A manifest of every endpoint, with the record count of each file."""
    def count(path: str) -> int:
        name = path.rsplit("/", 1)[-1]
        payload = read_json(target_data / path, default=[])
        return len(payload) if isinstance(payload, list) else 0

    endpoints = [
        {"path": "data/catalog.json", "records": catalog_size,
         "description": "One compact record per application - everything the site knows."},
        {"path": "data/catalog.slim.json", "records": slim_size,
         "description": "The same fields the browser UI reads, without the repository badges."},
        {"path": "data/catalog.csv", "records": catalog_size,
         "description": "The catalogue as a CSV spreadsheet - one row per application."},
        {"path": "data/facets.json", "records": 0,
         "description": "Every filter value with its label and the number of applications."},
        {"path": "data/apps.json", "records": count("apps.json"),
         "description": "Slug to record path: how to fetch the full record of one application."},
        {"path": "data/releases.json", "records": count("releases.json"),
         "description": "The newest release of every application, newest first."},
        {"path": "data/stats.json", "records": 0,
         "description": "Counters by platform, format, category, architecture, language and licence."},
        {"path": "data/activity.json", "records": 0,
         "description": "Releases per month for the last year."},
        {"path": "data/meta.json", "records": 0,
         "description": "When the catalogue was generated and by which tool."},
        {"path": "releases.xml", "records": count("releases.json"),
         "description": "Atom feed of the newest release of every application."},
        {"path": "sitemap.xml", "records": 0, "description": "Every page of the site."},
    ]
    for path in sorted(list_sizes):
        endpoints.append(
            {"path": f"data/{path}", "records": list_sizes[path],
             "description": "Applications of one facet value, ranked by stars."},
        )
    endpoints.append(
        {"path": "data/apps/<owner>__<repo>.json", "records": 0,
         "description": "The full record of one application, with every release and file. The exact file name comes from data/apps.json."},
    )
    write_json(
        target_data / "index.json",
        {"generated_at": updated_at, "count": len(endpoints), "endpoints": endpoints},
    )


def pick_similar(
    record: dict[str, Any],
    pool: list[dict[str, Any]],
    fallback: list[dict[str, Any]],
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Same-category neighbours, ranked by shared tags, language and stars."""
    tags = set(record.get("tags") or [])
    language = record.get("language") or ""
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for peer in pool:
        if peer.get("slug") == record.get("slug"):
            continue
        shared = len(tags & set(peer.get("tags") or []))
        same_language = 1 if language and peer.get("language") == language else 0
        scored.append((shared * 10 + same_language * 3, int(peer.get("stars") or 0), peer))
    scored.sort(key=lambda item: (-item[0], -item[1]))
    chosen = [item[2] for item in scored[:limit]]
    if len(chosen) < limit:
        used = {item.get("slug") for item in chosen} | {record.get("slug")}
        extra = sorted(
            (peer for peer in fallback if peer.get("slug") not in used),
            key=lambda peer: int(peer.get("stars") or 0),
            reverse=True,
        )
        chosen.extend(extra[: limit - len(chosen)])
    return chosen


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #


def build_site(
    *,
    data_dir: Path = DATA_DIR,
    site_dir: Path = SITE_DIR,
    categories_file: Path = CATEGORIES_FILE,
    web_dir: Path | None = None,
    updated: str | None = None,
    clean: bool = True,
    verbose: bool = True,
) -> dict[str, Any]:
    """Render the whole website from the catalogue."""
    from .config import WEB_DIR
    from .pages import render_templates

    web_dir = web_dir or WEB_DIR
    catalog = read_json(data_dir / "catalog.json", default=[]) or []
    records: list[dict[str, Any]] = []
    for path in sorted((data_dir / "apps").glob("*.json")):
        record = read_json(path)
        if isinstance(record, dict) and record.get("slug"):
            records.append(record)

    meta = read_json(data_dir / "meta.json", default={}) or {}
    stats = read_json(data_dir / "stats.json", default={}) or {}
    categories = load_yaml(categories_file) or {}
    category_entries = categories.get("categories", []) if isinstance(categories, dict) else []

    updated_at = updated or meta.get("generated_at") or iso_now()

    def say(message: str) -> None:
        if verbose:
            print(message, flush=True)

    # ---- copy the data for the browser UI -------------------------------- #
    target_data = site_dir / "data"
    if target_data.exists():
        shutil.rmtree(target_data)
    target_data.mkdir(parents=True, exist_ok=True)
    for name in ("catalog.json", "stats.json", "meta.json"):
        source = data_dir / name
        if source.exists():
            shutil.copy2(source, target_data / name)
        else:
            write_text(target_data / name, "{}\n" if name != "catalog.json" else "[]\n")
    target_apps = target_data / "apps"
    target_apps.mkdir(parents=True, exist_ok=True)
    for path in sorted((data_dir / "apps").glob("*.json")):
        shutil.copy2(path, target_apps / path.name)

    # ---- cross-catalogue feeds ------------------------------------------- #
    release_items = build_release_feed(records)
    activity = build_release_activity(records)
    write_json(target_data / "releases.json", release_items)
    write_json(target_data / "activity.json", activity)

    slim = [slim_record(record) for record in catalog]
    write_json(target_data / "catalog.slim.json", slim)
    # The record file is named after the repository (owner__repo), not after the
    # pretty slug of the application page, so the mapping has to be built from
    # the same helper the writer uses - otherwise apps.json points at files
    # that do not exist.
    write_json(target_data / "apps.json", [
        {"slug": item.get("slug", ""), "name": item.get("name", ""),
         "repository": item.get("id", ""),
         "record": f"data/apps/{data_file_name(str(item.get('id', '')))}"}
        for item in sorted(catalog, key=lambda entry: str(entry.get("slug", "")))
    ])

    # ---- application pages ----------------------------------------------- #
    if clean:
        for folder in ("app", "os", "format", "category"):
            path = site_dir / folder
            if path.exists():
                shutil.rmtree(path)

    by_category_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_category_records[record.get("category", "other")].append(record)

    for record in records:
        pool = by_category_records.get(record.get("category", "other"), [])
        page = render_app_page(
            record,
            base="../../",
            updated=updated_at,
            similar=pick_similar(record, pool, records),
        )
        write_text(site_dir / "app" / record["slug"] / "index.html", page)

    # ---- platform listing pages ------------------------------------------ #
    by_platform: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_format: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for record in records:
        for platform in record.get("platforms", []):
            by_platform[platform].append(record)
        for file_format in record.get("formats", []):
            by_format[file_format].append(record)
        by_category[record.get("category", "other")].append(record)

    # ---- the facet slices of the public JSON API --------------------------- #
    # One file per operating system, file format and category: a listing page
    # fetches the slice it renders instead of the whole catalogue, and an
    # outside consumer gets the same slice without filtering anything.
    list_sizes = write_list_files(target_data, by_platform, by_format, by_category)

    by_arch: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_language: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_license: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        for value in record.get("arches", []):
            by_arch[value].append(record)
        by_language[record.get("language") or ""].append(record)
        by_license[record.get("license") or ""].append(record)
    write_facets_json(
        target_data, by_platform, by_format, by_category, by_arch, by_language, by_license,
    )
    write_catalog_csv(target_data, records)
    write_api_index(
        target_data,
        catalog_size=len(catalog),
        slim_size=len(slim),
        list_sizes=list_sizes,
        updated_at=updated_at,
    )

    for platform, items in sorted(by_platform.items()):
        label = platform_label(platform)
        page = render_listing_page(
            title=f"{label} software on GitHub - {SITE_NAME}",
            description=f"Every {label} application published on GitHub Releases, indexed by AzDirectory.",
            heading=f"{label} software",
            lead=PLATFORM_BLURB.get(platform, f"Software that ships {label} builds."),
            kind="os",
            value=platform,
            updated=updated_at,
        )
        write_text(site_dir / "os" / platform / "index.html", page)

    for file_format, items in sorted(by_format.items()):
        label = format_label(file_format)
        page = render_listing_page(
            title=f"{label} downloads on GitHub - {SITE_NAME}",
            description=f"Every application that publishes a {label} file in its GitHub Releases.",
            heading=f"{label} downloads",
            lead=FORMAT_BLURB.get(file_format, f"Applications that ship a {label} file."),
            kind="format",
            value=file_format,
            updated=updated_at,
        )
        write_text(site_dir / "format" / file_format / "index.html", page)

    for category in category_entries:
        slug = category.get("slug", "")
        if not slug:
            continue
        label = category.get("label") or category.get("en") or slug
        page = render_listing_page(
            title=f"{label} open source software - {SITE_NAME}",
            description=f"Open source {label} projects published on GitHub Releases.",
            heading=label,
            lead=category.get("blurb", ""),
            kind="category",
            value=slug,
            updated=updated_at,
        )
        write_text(site_dir / "category" / slug / "index.html", page)

    # ---- sitemap ---------------------------------------------------------- #
    # ``lastmod`` tells a crawler which pages actually changed, so it does not
    # re-fetch 1,000 unchanged application pages on every visit.  An app page
    # changes when its newest release does; listing pages change with the
    # catalogue.
    updated_date = (updated_at or "")[:10]
    sitemap_urls: list[tuple[str, str, str]] = [(f"{SITE_URL}/", "daily", updated_date)]
    for static_page in ("browse.html", "releases.html", "stats.html", "about.html", "api.html", "contribute.html", "policy.html"):
        sitemap_urls.append((f"{SITE_URL}/{static_page}", "weekly", updated_date))
    for record in records:
        last_modified = (record.get("last_release_at") or updated_date)[:10]
        sitemap_urls.append((f"{SITE_URL}/app/{record['slug']}/", "weekly", last_modified))
    for platform in by_platform:
        sitemap_urls.append((f"{SITE_URL}/os/{platform}/", "daily", updated_date))
    for file_format in by_format:
        sitemap_urls.append((f"{SITE_URL}/format/{file_format}/", "daily", updated_date))
    for category in by_category:
        sitemap_urls.append((f"{SITE_URL}/category/{category}/", "daily", updated_date))

    sitemap_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, changefreq, last_modified in sitemap_urls:
        sitemap_lines.append(
            f"  <url><loc>{esc(url)}</loc><lastmod>{last_modified}</lastmod><changefreq>{changefreq}</changefreq></url>"
            if last_modified else
            f"  <url><loc>{esc(url)}</loc><changefreq>{changefreq}</changefreq></url>"
        )
    sitemap_lines.append("</urlset>")
    write_text(site_dir / "sitemap.xml", "\n".join(sitemap_lines) + "\n")

    # ---- feeds and crawler hints ----------------------------------------- #
    write_text(site_dir / "releases.xml", render_atom_feed(release_items, updated_at))
    write_text(
        site_dir / "robots.txt",
        "User-agent: *\nAllow: /\n" f"Sitemap: {SITE_URL}/sitemap.xml\n",
    )

    # ---- custom domain ---------------------------------------------------- #
    # The Pages workflow publishes the ``site/`` directory as an artifact, so a
    # CNAME file in the repository root would be ignored.  Writing it into the
    # artifact keeps GitHub Pages serving the custom domain across deploys;
    # without it the site silently falls back to the *.github.io address.
    write_text(site_dir / "CNAME", CUSTOM_DOMAIN + "\n")

    # ---- hand written pages ---------------------------------------------- #
    if web_dir.exists():
        render_templates(web_dir, site_dir, updated=updated_at, verbose=verbose)

    summary = {
        "apps": len(records),
        "platforms": {key: len(value) for key, value in sorted(by_platform.items())},
        "formats": {key: len(value) for key, value in sorted(by_format.items())},
        "categories": {key: len(value) for key, value in sorted(by_category.items())},
        "stats": stats,
    }
    say(
        f"rendered {len(records)} application pages, "
        f"{len(by_platform)} platform pages, {len(by_format)} format pages, {len(by_category)} category pages"
    )
    return summary
