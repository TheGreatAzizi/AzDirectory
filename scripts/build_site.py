#!/usr/bin/env python3
"""Render the static AzDirectory website from the catalogue in ``data/``.

    python scripts/build_site.py                # render into site/
    python scripts/build_site.py --serve        # render and serve on :8000
"""

from __future__ import annotations

import argparse
import http.server
import os
import socketserver
import sys
import threading
import webbrowser
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from azdir.config import DATA_DIR, SITE_DIR  # noqa: E402
from azdir.render import build_site  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render the AzDirectory website.")
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--site-dir", default=str(SITE_DIR))
    parser.add_argument("--no-clean", action="store_true", help="keep previously generated pages")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--serve", action="store_true", help="serve the site locally after rendering")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open", action="store_true", help="open the browser (with --serve)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summary = build_site(
        data_dir=Path(args.data_dir),
        site_dir=Path(args.site_dir),
        clean=not args.no_clean,
        verbose=not args.quiet,
    )
    if not args.quiet:
        print("")
        print(f"applications : {summary['apps']}")
        print("platforms    : " + ", ".join(f"{key}={value}" for key, value in summary["platforms"].items()))
        print("formats      : " + ", ".join(f"{key}={value}" for key, value in summary["formats"].items()))
        print(f"site         : {Path(args.site_dir).resolve()}")

    if args.serve:
        directory = str(Path(args.site_dir).resolve())

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=directory, **kwargs)

            def log_message(self, *args):  # noqa: A003 - silence the access log
                pass

        socketserver.TCPServer.allow_reuse_address = True
        with socketserver.TCPServer(("127.0.0.1", args.port), Handler) as httpd:
            url = f"http://127.0.0.1:{args.port}/"
            print(f"\nserving {directory} at {url} (Ctrl+C to stop)")
            if args.open:
                threading.Timer(0.6, lambda: webbrowser.open(url)).start()
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                print("\nstopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
