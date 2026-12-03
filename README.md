<div align="center">

# AzDirectory

**The complete reference of the software that is published on GitHub Releases.**

[![Website](https://img.shields.io/badge/🌐-dir.theazizi.ir-2f81f7?style=flat-square)](https://dir.theazizi.ir/)
[![Validate](https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/validate.yml/badge.svg)](https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/validate.yml)
[![Scan](https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/scan.yml/badge.svg)](https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/scan.yml)
[![Pages](https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/pages.yml/badge.svg)](https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/pages.yml)
[![Python](https://img.shields.io/badge/python-stdlib%20only-3776ab?style=flat-square&logo=python&logoColor=white)](#local-development)
[![Licence](https://img.shields.io/badge/license-AzDirectory%20CL%20v1.1-e08c2a?style=flat-square)](#licence)

</div>

AzDirectory reads the release pages of GitHub repositories and turns them into a
browsable, searchable catalogue. Every release file is classified by
**operating system**, **CPU architecture** and **file format** — so a question
like *“which Windows `.exe` download managers exist on GitHub?”* has a real
answer instead of a search-engine guess.

> Not an AppImage list. Windows `.exe` / `.msi` / `.msix`, Linux `AppImage` /
> `.deb` / `.rpm` / `.snap` / Flatpak, macOS `.dmg` / `.pkg`, Android `.apk`,
> iOS `.ipa`, Java `.jar`, WebAssembly and plain archives are all indexed.
> Distributions are too: Ubuntu, Kali, Armbian, CoreELEC, Kairos, Talos and the
> rest are filed under the operating systems they install, by way of the
> `.iso` / `.img` images they publish.

| | |
|---|---|
| 🔗 **Website** | <https://dir.theazizi.ir/> |
| 📡 **Public JSON API** | <https://dir.theazizi.ir/data/catalog.json> |
| 📦 **Releases feed** | <https://dir.theazizi.ir/releases.xml> |
| 🧭 **Repository** | <https://github.com/TheGreatAzizi/AzDirectory> |
| 📚 **API documentation** | <https://dir.theazizi.ir/api.html> |

---

## Why this project exists

GitHub Releases is the largest software distribution channel in open source, but
it is also the hardest one to *browse*:

* the quality of a release page depends entirely on how its maintainer writes it,
* the same project publishes a dozen files and only three of them are the ones a
  visitor actually wants,
* there is no way to ask “show me every Linux `arm64` package manager”.

AzDirectory answers that with a database, not an opinion. A scheduled GitHub
Actions workflow reads thousands of release pages, looks at every **file name**
and records the operating system, architecture and format it implies. The
website is a plain static site built from that database — no server, no
tracking, no cookies, no build step.

Every entry links straight back to the original release on GitHub, so the
project being catalogued always gets the traffic.

---

## Screenshots

<p align="center">
  <img src="docs/screenshot-home.png" alt="AzDirectory homepage" width="49%">
  <img src="docs/screenshot-browse.png" alt="Browse page with operating-system filters and search results" width="49%">
</p>

---

## What you can do with it

| | |
|---|---|
| **Search** | Full-text search across names, descriptions, topics, languages, formats and platforms. Words do not have to sit next to each other, so `video linux` finds a video editor whose builds target Linux. |
| **Command palette** | Press `Ctrl` + `K` anywhere on the site to jump to an application without leaving the page. |
| **Filter** | By operating system, file format, category, architecture, language and licence — all combinable, all reflected in the URL. |
| **Browse by facet** | [`/os/`](https://dir.theazizi.ir/browse.html) · [`/format/`](https://dir.theazizi.ir/browse.html) · [`/category/`](https://dir.theazizi.ir/browse.html) pages list every application of one facet, ranked by stars. |
| **Sort & export** | Sort by relevance, stars, downloads, name or last release, and export the current result set as CSV. |
| **Follow** | An Atom feed of the newest release of every project, plus a “random application” button for the undecided. |
| **Read the data** | The whole catalogue is public JSON — no API key, no rate limit. See the [API page](https://dir.theazizi.ir/api.html). |

### The public API

| Endpoint | Contents |
|---|---|
| `data/catalog.json` | One record per application, every field, no release history. The complete public catalogue. |
| `data/catalog.slim.json` | The same applications without repository badges, timestamps and release counters - about a third smaller. This is what the website itself loads. |
| `data/catalog.csv` | The catalogue as a spreadsheet: one row per application, opens in Excel, LibreOffice or pandas. |
| `data/list/os/<platform>.json` | Only the applications of one operating system, ranked by stars. Pre-grouped, so a listing page never downloads the whole catalogue. Also `list/format/<format>.json` and `list/category/<slug>.json`. |
| `data/facets.json` | Every filter value with its display label and the number of applications - platforms, formats, categories, architectures, languages, licences. |
| `data/apps.json` | Every application slug with the path of its full record. |
| `data/apps/<owner>__<repo>.json` | The full record of one application: every release, every classified file, with download URLs and counters. |
| `data/releases.json` | The newest release of every application, newest first. |
| `data/stats.json` | Aggregated counters by platform, format, category, architecture, language and licence. |
| `data/activity.json` | Releases per month, used by the statistics chart. |
| `data/meta.json` | When the catalogue was generated, and by which tool. |
| `data/index.json` | A manifest of every endpoint with its record count - the machine readable version of the [API page](https://dir.theazizi.ir/api.html). |
| `releases.xml` | Atom feed of the latest releases. |
| `sitemap.xml` | Every application and listing page. |

```bash
# the whole catalogue, and the lean file the website uses
curl -s https://dir.theazizi.ir/data/catalog.json | jq '.[0]'
curl -s https://dir.theazizi.ir/data/catalog.slim.json | jq 'length'

# only the applications of one facet - no filtering on your side
curl -s https://dir.theazizi.ir/data/list/os/linux.json | jq '.[0:3] | .[] | .name'
curl -s https://dir.theazizi.ir/data/list/format/appimage.json | jq 'length'
curl -s https://dir.theazizi.ir/data/list/category/games.json | jq 'length'

# the filter values, for building a UI
curl -s https://dir.theazizi.ir/data/facets.json | jq '.format[0:3]'

# a spreadsheet
curl -sO https://dir.theazizi.ir/data/catalog.csv
```

There is no query string to learn and no pagination: every response is a static
file served with permissive CORS headers, so the same URLs work from `fetch`,
`curl`, a spreadsheet and a feed reader alike.

---

## Catalogue at a glance

Numbers below come from the latest scan and are refreshed automatically — the
live version is on the [statistics page](https://dir.theazizi.ir/stats.html).

| | |
|---|---|
| Indexed applications | **1,012** |
| Releases | **24,635** |
| Classified files | **213,666** |
| Recorded downloads | **3.65 billion** |
| Operating systems | **10** platform buckets + **19** real distributions and images |
| File formats | **49** |
| Categories | **18** |
| Architectures | **7** (x86_64, ARM64, x86, ARM, RISC-V, universal, any) |
| Languages | **40** programming languages |
| Licences | **16** detected |

---

## How the classification works

The scanner never downloads a release file. It only reads the file name, which
is enough because release file names are highly conventional.

1. **The extension gives the first hint.**
   `.exe` is Windows, `.dmg` is macOS, `.AppImage` is Linux, `.apk` is Android,
   `.deb` / `.rpm` are Linux packages.
2. **The file name refines the guess.**
   `App-1.0-win-x64.zip` is a Windows build, `App-1.0-linux-arm64.tar.gz` is a
   Linux build, `App-1.0-apple-darwin.tar.gz` is a macOS build. The regular
   expressions use look-around guards, so `darwin` is never read as `win` and
   `macos` is never read as `mac`.
3. **Architecture tokens** are extracted as well: `x86_64`, `amd64`, `x64`,
   `arm64`, `aarch64`, `riscv64`, `i686`, `armv7`, `universal`.
4. **Noise is removed.** Checksums (`.sha256`), signatures (`.sig`, `.asc`),
   SBOM files, debug symbols, source archives and rule/schema packages never
   count as a downloadable application. A file without any operating system in
   its name is reported as a portable build (`any`) instead of being guessed
   into the wrong bucket.
5. **Bootable images become operating systems.** A repository whose newest
   release contains an `.iso`, `.img` (plain, gzip, xz, bzip2, zstd), `.vhd`,
   `.vhdx`, `.vmdk`, `.vdi`, `.qcow2`, `.ova` or `.wim` is catalogued in the
   *Operating Systems & Images* category.

The rules live in [`scripts/azdir/classify.py`](scripts/azdir/classify.py) and
are covered by [`tests/test_classify.py`](tests/test_classify.py). Categories
are guessed from GitHub topics and the repository description, with a curated
override list in [`seeds/seeds.yml`](seeds/seeds.yml); that logic is pinned down
by [`tests/test_categories.py`](tests/test_categories.py).

---

## Repository layout

```
scripts/azdir/
  classify.py     file name  -> platform / architecture / format
  github.py       caching, rate-limit aware GitHub REST client
  catalog.py      repository + releases -> catalogue entry
  pipeline.py     the scan pipeline (discovery, scanning, writing)
  render.py       application pages, listing pages, sitemap, robots.txt, CNAME
  pages.py        the hand written pages from web/
  config.py       categories, keywords, site metadata
scripts/
  scan.py         CLI: scan GitHub Releases
  build_site.py   CLI: render the website
  validate.py     CLI: check the catalogue
  show.py         CLI: print the catalogue in a readable way
  reclassify.py   offline rewrite of the stored data
  repair_download_counters.py  offline recount of download totals
.github/workflows/
  scan.yml        the weekly scan
  scan-os.yml     manual operating-system hunt
  pages.yml       render and deploy the website
  validate.yml    tests, data validation and a render dry run
seeds/
  seeds.yml       curated repositories (the ones that must always be there)
  categories.yml  category definitions
  discovery.yml   auto-discovery search queries, grouped by topic
data/             the generated database - committed, this is the source of truth
  catalog.json    compact list of every application
  apps/<owner>__<repo>.json   full record of one application
  stats.json      aggregated counters
  meta.json       generation metadata
  state/          discovery progress between runs
web/              the hand written website: HTML, CSS, ES5 JavaScript
tests/            classifier and category regression tests
site/             the generated website (not committed, built by CI)
docs/             screenshots used by this README
```

---

## Local development

The scanner and the site generator are **Python standard library only** — there
is nothing to install.

```bash
git clone https://github.com/TheGreatAzizi/AzDirectory.git
cd AzDirectory

# run the tests (no dependencies)
python tests/test_classify.py
python tests/test_categories.py
python scripts/validate.py

# render the website and open it in a browser
python scripts/build_site.py --serve --open
```

Scanning GitHub Releases needs a token for more than 60 requests per hour:

```bash
GITHUB_TOKEN=ghp_xxx python scripts/scan.py --max-repos 50
```

Useful scanner flags:

```bash
python scripts/scan.py --no-discovery          # only re-scan the seed list
python scripts/scan.py --discovery-all         # walk every discovery query in one run
python scripts/scan.py --max-repos 500         # repositories per run
python scripts/scan.py --max-seconds 2400      # time budget of the run
python scripts/scan.py --rescan-hours 6        # refresh a repo after 6 hours
python scripts/scan.py --dry-run               # report, do not write
python scripts/scan.py --discovery-group os    # run one discovery group
python scripts/scan.py --repos owner/name      # scan exactly this repository
```

Every scheduled run visits **one** discovery query - the position is remembered
in `data/state/discovery.json`, so the whole list is covered one query at a
time. `--discovery-all` walks all 62 queries of every group in a single run,
which is the switch to use when you want the catalogue to grow quickly rather
than gradually.

`python -m http.server` inside `site/` serves the generated website just as
well. Relative paths are used everywhere, so the site also works from `file://`.

---

## Automation

| Workflow | Trigger | What it does |
|---|---|---|
| [`scan.yml`](.github/workflows/scan.yml) | Thursdays and Fridays, 02:17 UTC (both days so a failed run retries) + manual | Scans GitHub Releases, rebuilds `data/`, validates it, commits the result. |
| [`scan-os.yml`](.github/workflows/scan-os.yml) | **Manual only** | Hunts for operating systems: runs every discovery query of the `os` group instead of the weekly round-robin, then commits what it finds. |
| [`pages.yml`](.github/workflows/pages.yml) | Push to `main`, every 6 hours, after a successful scan, + manual | Renders `site/` and deploys it to GitHub Pages. |
| [`validate.yml`](.github/workflows/validate.yml) | Every push and pull request + manual | Classifier tests, category tests, catalogue validation, and a full render as a dry run. |

**To publish the site**, set
**Settings → Pages → Build and deployment → Source** to **GitHub Actions**.
The custom domain (currently `dir.theazizi.ir`) is written into the build by
[`scripts/azdir/render.py`](scripts/azdir/render.py), so it survives every
deployment.

The automatic `GITHUB_TOKEN` raises the API limit from 60 to 5000 requests per
hour. To go further, add a personal access token as the **`GH_PAT`** repository
secret — the scan workflow uses it for the commit it pushes back, which in turn
lets the site rebuild immediately instead of waiting for the six-hour schedule.

---

## How the catalogue grows

1. **The seed list** ([`seeds/seeds.yml`](seeds/seeds.yml)) contains the
   projects that must always be there; every entry can pin a category.
2. **Auto-discovery** ([`seeds/discovery.yml`](seeds/discovery.yml)) runs a list
   of GitHub search queries. Each run picks the next query, adds what it finds to
   the candidate list and remembers its position in `data/state/discovery.json`.
   Queries carry a `group` tag, and the
   [`scan-os.yml`](.github/workflows/scan-os.yml) workflow runs the whole `os`
   group at once.
3. **The scanner** reads the releases of every candidate, classifies the assets
   and writes the result to `data/`. Repositories without a single downloadable
   binary are dropped automatically, so the catalogue only contains software a
   visitor can actually download.

---

## Testing and data quality

```bash
python tests/test_classify.py     # 52 asset classification cases
python tests/test_categories.py   # category inference and precedence
python tests/test_records.py     # release window, trimming, release feed
python scripts/validate.py        # data/ integrity, duplicates, broken links
python scripts/build_site.py      # full render, must exit 0
```

Every workflow runs these on every push, so a broken classifier or a
malformed record cannot reach the website. The generated site scores 100/100/100
on Lighthouse for accessibility, best practices and SEO on the indexed pages.

If a project is missing, ask the scanner directly - it reports the reason
instead of guessing:

```bash
python scripts/scan.py --repos owner/name          # one repository, verbose
python scripts/scan.py --repos owner/a,owner/b     # a few at once
```

---

## Contributing

Adding a project, fixing a wrong classification or improving the classifier are
all welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for the short version.
Pull requests that improve [`scripts/azdir/classify.py`](scripts/azdir/classify.py)
with a matching test case are the most valuable contribution of all.

Please do not open a public issue for a security problem; contact the
maintainer directly instead.

---

## Licence

AzDirectory Community License v1.1 — based on GNU GPL v3, **non-commercial**,
with mandatory attribution and a link back to this repository. See
[LICENSE](LICENSE) for the full text.

The catalogued projects keep their own licences. AzDirectory only stores metadata
and links to the original repository; it never mirrors release files.

---

<div align="center">

**[Open the catalogue →](https://dir.theazizi.ir/)**

</div>