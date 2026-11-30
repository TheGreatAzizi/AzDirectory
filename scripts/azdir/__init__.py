"""AzDirectory - a complete reference of software published on GitHub releases.

The package is intentionally dependency-free (Python standard library only) so
that it can run inside GitHub Actions without a pip install step.

Modules
-------
util      small filesystem / text helpers
config    paths and shared constants
classify  turn a release asset file name into platform / arch / format
github    a small, caching GitHub REST client
catalog   merge scanned repositories into the catalog
render    render the static site (app pages, listing pages, sitemap)
"""

__version__ = "1.0.0"
