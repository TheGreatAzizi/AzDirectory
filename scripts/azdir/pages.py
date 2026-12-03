"""Render the hand written pages from ``web/`` into the site folder.

The templates in ``web/`` are plain HTML files with a couple of markers:

``<!--include:header-->``   replaced by the shared site header
``<!--include:footer-->``   replaced by the shared site footer
``<!--scripts:name.js-->``  replaced by a script tag
``{{title}}`` and friends    replaced by page metadata

This keeps the markup editable by hand while the chrome stays consistent.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import (
    SITE_AUTHOR,
    SITE_DESCRIPTION,
    SITE_NAME,
    SITE_TAGLINE,
    SITE_URL,
    UPSTREAM_REPO,
)
from .render import FOOTER, HEADER
from .util import iso_now, read_json, write_text

#: page file -> metadata
PAGE_META: dict[str, dict[str, Any]] = {
    "index": {
        "title": f"{SITE_NAME} - {SITE_TAGLINE}",
        "description": SITE_DESCRIPTION,
        "path": "index.html",
    },
    "browse": {
        "title": f"Browse the catalogue - {SITE_NAME}",
        "description": "Search every application published on GitHub Releases and filter it by operating system, file format, category, architecture, licence or language.",
        "path": "browse.html",
    },
    "releases": {
        "title": f"Latest releases - {SITE_NAME}",
        "description": "The newest release of every application in the AzDirectory catalogue, newest first, with an Atom feed for release watchers.",
        "path": "releases.html",
    },
    "about": {
        "title": f"About - {SITE_NAME}",
        "description": f"What {SITE_NAME} is, how the operating system and file format classification works and how the catalogue is kept up to date.",
        "path": "about.html",
    },
    "api": {
        "title": f"JSON API - {SITE_NAME}",
        "description": "The public JSON API of AzDirectory: the compact catalogue, the full application records, statistics and metadata.",
        "path": "api.html",
    },
    "contribute": {
        "title": f"Contribute - {SITE_NAME}",
        "description": "Add a missing project, fix a wrong classification or improve the classifier of AzDirectory.",
        "path": "contribute.html",
    },
    "policy": {
        "title": f"Policy - {SITE_NAME}",
        "description": "The privacy, data-source, accuracy, licence and attribution policy of AzDirectory.",
        "path": "policy.html",
    },
    "stats": {
        "title": f"Statistics - {SITE_NAME}",
        "description": "How many applications AzDirectory knows per operating system, file format, category and architecture.",
        "path": "stats.html",
    },
    "404": {
        "title": f"Page not found - {SITE_NAME}",
        "description": "That page does not exist in the AzDirectory catalogue.",
        "path": "404.html",
    },
}

SCRIPT_MARKER = re.compile(r"<!--scripts:([a-zA-Z0-9._-]+)-->")
PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


def render_templates(
    web_dir: Path,
    site_dir: Path,
    *,
    updated: str | None = None,
    verbose: bool = True,
) -> list[str]:
    """Render every template in ``web_dir`` into ``site_dir``."""
    generated: list[str] = []

    for name, meta in PAGE_META.items():
        template_path = web_dir / f"{name}.html"
        if not template_path.exists():
            continue
        template = template_path.read_text(encoding="utf-8")

        base = ""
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
            updated=updated or "",
        )

        scripts = SCRIPT_MARKER.sub(
            lambda match: f'<script src="{base}assets/js/{match.group(1)}"></script>',
            template,
        )
        scripts = scripts.replace(
            "<!--include:header-->", f'{header}\n<main id="main">'
        ).replace(
            "<!--include:footer-->", f"</main>\n{footer}"
        )

        canonical = f"{SITE_URL}/{meta.get('path', '')}"
        # "index.html" and its directory are the same document, so the short
        # address is the one search engines should show.
        if canonical.endswith("/index.html"):
            canonical = canonical[: -len("index.html")]
        values = {
            "title": meta.get("title", SITE_NAME),
            "description": meta.get("description", SITE_DESCRIPTION),
            "canonical": canonical,
            "base": base,
            "updated": updated or "",
            "site_name": SITE_NAME,
            "author": SITE_AUTHOR,
        }
        scripts = PLACEHOLDER.sub(lambda match: values.get(match.group(1), match.group(0)), scripts)

        # The template already carries the full <head>, so only the fragment is
        # written - the page chrome is added here.
        page = f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{values["title"]}</title>
<meta name="description" content="{values["description"]}">
<meta name="author" content="{SITE_AUTHOR}">
<link rel="canonical" href="{values["canonical"]}">
<link rel="alternate" type="application/atom+xml" title="{SITE_NAME} - latest releases" href="{base}releases.xml">
<meta property="og:type" content="website">
<meta property="og:title" content="{values["title"]}">
<meta property="og:description" content="{values["description"]}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:url" content="{values["canonical"]}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{values["title"]}">
<meta name="twitter:description" content="{values["description"]}">
<meta name="theme-color" content="#0b1220">
<link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{base}assets/css/main.css">
<script>window.AZDIR = {{ base: "{base}", site: "{SITE_NAME}", url: "{SITE_URL}" }};</script>
</head>
<body data-base="{base}">
<a class="skip-link" href="#main">Skip to content</a>
{scripts}
<script src="{base}assets/js/i18n.js"></script>
<script src="{base}assets/js/common.js"></script>
</body>
</html>
"""
        target = site_dir / meta.get("path", f"{name}.html")
        write_text(target, page)
        generated.append(meta.get("path", f"{name}.html"))

    # Copy the static assets (css, js, images).
    assets_source = web_dir / "assets"
    assets_target = site_dir / "assets"
    if assets_source.exists():
        import shutil

        if assets_target.exists():
            shutil.rmtree(assets_target)
        shutil.copytree(assets_source, assets_target)

    if verbose:
        print(f"rendered {len(generated)} static pages: {', '.join(generated)}", flush=True)
    return generated
