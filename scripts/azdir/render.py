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
``data/``                      a copy of the catalogue for the browser UI

All paths inside the generated HTML are relative, so the site works from a
sub-directory (``/AzDirectory/``) and from ``file://`` as well.
"""

from __future__ import annotations

import html
import json
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from .classify import ARCH_LABELS, KIND_LABELS, PLATFORM_LABELS, format_label
from .config import (
    APPS_DATA_DIR,
    CATALOG_FILE,
    CATEGORIES_FILE,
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
from .util import clip, human_size, iso_now, load_yaml, read_json, write_text

PLATFORM_ORDER = ["windows", "linux", "macos", "android", "ios", "bsd", "java", "web", "source"]

PLATFORM_BLURB = {
    "windows": "Everything that ships as an .exe, .msi, .msix or .appx installer.",
    "linux": "AppImages, DEB, RPM, Snap and Flatpak packages for Linux.",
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
}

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
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:site_name" content="{site_name}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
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
      <a href="{base}stats.html" data-i18n="stats">Stats</a>
      <a href="{base}about.html" data-i18n="about">About</a>
      <a href="{base}contribute.html" data-i18n="contribute">Contribute</a>
      <a href="{upstream}" rel="noopener" target="_blank" class="btn btn-ghost">GitHub</a>
    </nav>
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
        <li><a href="{base}data/stats.json">stats.json</a></li>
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


def monogram_mark(name: str, size: int = 76) -> str:
    """A project monogram taken from the first letter of the name.

    The catalogue deliberately does not render the GitHub owner avatar as the
    application icon: that is the maintainer's identity, not the project's.
    """
    letter = "?"
    for character in str(name or ""):
        if character.isalnum():
            letter = character.upper()
            break
    return (
        f'<svg class="app-icon" viewBox="0 0 24 24" width="{size}" height="{size}" '
        f'role="img" aria-label="{esc(str(name or "application"))}">'
        f'<rect x="1" y="1" width="22" height="22" rx="6" fill="var(--color-canvas-inset)" '
        f'stroke="currentColor" stroke-width="1.1"/>'
        f'<text x="12" y="16.4" text-anchor="middle" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" '
        f'font-size="12" font-weight="700" fill="currentColor">{esc(letter)}</text></svg>'
    )


def platform_badge(platform: str) -> str:
    label = PLATFORM_LABELS.get(platform, platform.title())
    return f'<span class="badge badge-{esc(platform)}">{esc(label)}</span>'


def format_badge(file_format: str) -> str:
    return f'<span class="badge badge-format">{esc(format_label(file_format))}</span>'


def asset_row(asset: dict[str, Any]) -> str:
    platforms = " ".join(platform_badge(p) for p in asset.get("platforms", []))
    arches = ", ".join(ARCH_LABELS.get(a, a) for a in asset.get("arches", []))
    size = human_size(asset.get("size"))
    downloads = asset.get("downloads", 0)
    download_text = f"{downloads:,} downloads" if downloads else "no downloads yet"
    url = asset.get("url", "")
    name = asset.get("name", "")
    return f"""      <tr>
        <td class="asset-name"><a href="{esc(url)}" rel="noopener" target="_blank">{esc(name)}</a></td>
        <td>{platforms}</td>
        <td>{esc(arches) or '-'}</td>
        <td class="num">{esc(size)}</td>
        <td class="num">{downloads:,}</td>
        <td><a class="btn btn-small" href="{esc(url)}" rel="noopener" target="_blank" download>Download</a></td>
      </tr>"""


def render_app_page(record: dict[str, Any], *, base: str = "../../", updated: str = "") -> str:
    """Render the detail page of one application."""
    slug = record["slug"]
    platforms = record.get("platforms", [])
    formats = record.get("formats", [])
    latest = record.get("latest_release") or {}
    releases = record.get("releases", [])

    platform_html = "".join(platform_badge(p) for p in platforms)
    format_html = "".join(format_badge(f) for f in formats)

    # --- download matrix -------------------------------------------------- #
    matrix_rows: list[str] = []
    latest_assets = latest.get("assets", [])
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for asset in latest_assets:
        if not isinstance(asset, dict) or not asset.get("is_binary"):
            continue
        for platform in asset.get("platforms", []) or ["other"]:
            grouped[platform].append(asset)

    for platform in PLATFORM_ORDER:
        assets = grouped.get(platform)
        if not assets:
            continue
        links = []
        for asset in assets:
            arch = asset.get("arches") or []
            arch_label = ", ".join(ARCH_LABELS.get(a, a) for a in arch)
            suffix = f" · {esc(arch_label)}" if arch_label else ""
            links.append(
                f'<li><a href="{esc(asset.get("url", ""))}" rel="noopener" target="_blank" download>'
                f'{esc(format_label(asset.get("format", "")))}{suffix}</a>'
                f'<span class="muted small"> · {esc(human_size(asset.get("size")))}</span></li>'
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
        if not isinstance(asset, dict) or not asset.get("is_binary"):
            continue
        asset_rows.append(asset_row(asset))
    asset_table = (
        "\n".join(asset_rows)
        if asset_rows
        else '<tr><td colspan="6" class="muted">No assets.</td></tr>'
    )

    tags = record.get("tags", [])[:16]
    tag_html = "".join(f'<a class="tag" href="{base}browse.html?q={esc(tag)}">{esc(tag)}</a>' for tag in tags)

    repo_url = record.get("repo_url", "")
    homepage = record.get("homepage", "")
    owner = record.get("owner", "")
    stars = record.get("stars", 0)
    forks = record.get("forks", 0)
    license_name = record.get("license") or "Unknown"
    language = record.get("language") or "-"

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
        "aggregateRating": {
            "@type": "AggregateRating",
            "ratingValue": max(1, min(5, 1 + stars // 20000)),
            "ratingCount": max(1, stars),
        },
    }

    body = f"""
<section class="app-hero">
  <div class="container app-hero-grid">
    {monogram_mark(record.get("name", ""), 76)}
    <div class="app-hero-main">
      <p class="crumbs"><a href="{base}index.html">{esc(SITE_NAME)}</a> / <a href="{base}browse.html?category={esc(record.get('category', ''))}">{esc(record.get('category', '').replace('-', ' '))}</a></p>
      <h1>{esc(record.get('name', ''))}</h1>
      <p class="app-owner"><a href="https://github.com/{esc(owner)}" rel="noopener" target="_blank">{esc(owner)}</a> / <a href="{esc(repo_url)}" rel="noopener" target="_blank">{esc(record.get('repo_name', ''))}</a></p>
      <p class="app-description">{esc(record.get('description', '') or 'No description provided.')}</p>
      <div class="badges">{platform_html}{format_html}</div>
      <div class="app-stats">
        <span><span class="meta-with-icon"><svg class="meta-icon" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 1.6l1.9 3.9 4.3.6-3.1 3 .7 4.3L8 11.4l-3.8 2 .7-4.3-3.1-3 4.3-.6z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>{stars:,} stars</span></span><span>{forks:,} forks</span><span>{esc(language)}</span><span>{esc(license_name)}</span>
      </div>
    </div>
    <div class="app-hero-actions">
      <a class="btn btn-primary" href="{esc(latest.get('url', repo_url))}" rel="noopener" target="_blank">Latest release</a>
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
      <thead><tr><th>File</th><th>Platform</th><th>Architecture</th><th class="num">Size</th><th class="num">Downloads</th><th></th></tr></thead>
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
  <h2 data-i18n="about_project">About this project</h2>
  <div class="grid-2">
    <div class="card">
      <h3>Repository</h3>
      <ul class="link-list">
        <li><a href="{esc(repo_url)}" rel="noopener" target="_blank">{esc(repo_url)}</a></li>
        <li><a href="{esc(repo_url)}/releases" rel="noopener" target="_blank">All releases on GitHub</a></li>
        <li><a href="{esc(repo_url)}/issues" rel="noopener" target="_blank">Issues</a></li>
        <li><a href="{esc(repo_url)}/blob/main/LICENSE" rel="noopener" target="_blank">License</a></li>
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
    </p>
  </div>
</section>

<section class="container section">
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

    # ---- application pages ----------------------------------------------- #
    if clean:
        for folder in ("app", "os", "format", "category"):
            path = site_dir / folder
            if path.exists():
                shutil.rmtree(path)

    for record in records:
        page = render_app_page(record, base="../../", updated=updated_at)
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

    for platform, items in sorted(by_platform.items()):
        label = PLATFORM_LABELS.get(platform, platform.title())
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
    sitemap_urls: list[tuple[str, str]] = [(f"{SITE_URL}/", "daily")]
    for record in records:
        sitemap_urls.append((f"{SITE_URL}/app/{record['slug']}/", "weekly"))
    for platform in by_platform:
        sitemap_urls.append((f"{SITE_URL}/os/{platform}/", "daily"))
    for file_format in by_format:
        sitemap_urls.append((f"{SITE_URL}/format/{file_format}/", "daily"))
    for category in by_category:
        sitemap_urls.append((f"{SITE_URL}/category/{category}/", "daily"))

    sitemap_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, changefreq in sitemap_urls:
        sitemap_lines.append(f"  <url><loc>{esc(url)}</loc><changefreq>{changefreq}</changefreq></url>")
    sitemap_lines.append("</urlset>")
    write_text(site_dir / "sitemap.xml", "\n".join(sitemap_lines) + "\n")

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
