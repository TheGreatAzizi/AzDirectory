# Contributing to AzDirectory

Thanks for helping to make this reference better. There are three easy ways to
contribute.

## 1. Add a missing project

Open an issue with:

* the repository URL (`owner/name`),
* which operating systems it publishes builds for,
* an example release file name (optional but very helpful).

Or add it yourself to [`seeds/seeds.yml`](seeds/seeds.yml) and open a pull
request:

```yaml
- repo: owner/name
  category: developer-tools
  tags: [cli, rust]
```

The `category` is optional - when it is missing the scanner guesses one from
the topics and the description. The available categories are listed in
[`seeds/categories.yml`](seeds/categories.yml).

## 2. Fix a wrong classification

Open an issue and tell us:

* the URL of the application page,
* which release file was classified incorrectly,
* what the correct operating system, architecture or format should be.

Pull requests that improve [`scripts/azdir/classify.py`](scripts/azdir/classify.py)
are the most valuable contribution of all. Please add a test case to
[`tests/test_classify.py`](tests/test_classify.py) for every rule you change.
Category rules in [`scripts/azdir/config.py`](scripts/azdir/config.py) are
covered the same way by
[`tests/test_categories.py`](tests/test_categories.py).

```bash
python tests/test_classify.py
python tests/test_categories.py
```

## 3. Improve the website

The website is plain HTML, CSS and JavaScript in [`web/`](web/).

```bash
python scripts/build_site.py --serve --open
```

The browser UI reads `data/catalog.json`, so any change to the data format
has to be made in [`scripts/azdir/catalog.py`](scripts/azdir/catalog.py) and
[`scripts/azdir/render.py`](scripts/azdir/render.py) as well.

## Pull request checklist

* [ ] `python tests/test_classify.py` passes
* [ ] `python tests/test_categories.py` passes
* [ ] `python scripts/validate.py` passes
* [ ] `python scripts/build_site.py` renders without errors
* [ ] the pull request description explains *why* the change is needed

## Repository secrets

The workflows work without any secret - the automatic `GITHUB_TOKEN` already
allows 5000 API requests per hour. One optional secret improves the setup:

| Secret | Purpose |
| --- | --- |
| `GH_PAT` | A personal access token (`repo` + `workflow` scope). The scan workflow uses it for the commit it pushes, because a push that uses the automatic `GITHUB_TOKEN` does not start other workflows. The site is rebuilt by a schedule as well, so the deploy happens either way. |

The website itself is a plain static site and needs no secret at runtime.

## Code style

* Python: standard library only, type hints, docstrings on public functions.
* JavaScript: ES5-compatible syntax, no build step, no external dependencies.
* CSS: custom properties for colours, BEM-ish class names.

## Reporting a security issue

Please do not open a public issue for a security problem. Contact the
maintainer directly instead.
