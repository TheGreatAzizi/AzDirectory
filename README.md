# AzDirectory

**The complete reference of the software that is published on GitHub Releases.**

AzDirectory scans the release pages of GitHub repositories and turns them into a
browsable, searchable catalogue. Every release file is classified by
**operating system**, **CPU architecture** and **file format** - so you can ask
"which Windows `.exe` tools exist on GitHub?" and get a real answer.

> Not an AppImage list. Windows `.exe` / `.msi` / `.msix`, Linux `AppImage` /
> `.deb` / `.rpm` / `.snap` / Flatpak, macOS `.dmg` / `.pkg`, Android `.apk`,
> iOS `.ipa`, Java `.jar`, WebAssembly and plain archives are all indexed.
> Distributions are too: Ubuntu, Kali, Armbian, CoreELEC, Kairos, Talos and
> the rest are filed under the operating systems they install, by way of the
> `.iso` / `.img` images they publish.

* **Website:** <https://thegreatazizi.github.io/AzDirectory/>
* **Repository:** <https://github.com/TheGreatAzizi/AzDirectory>
* **Public JSON API:** <https://thegreatazizi.github.io/AzDirectory/data/catalog.json>

---

## Features

| | |
|---|---|
| **Operating systems** | Windows, Linux, macOS, Android, iOS, BSD, Java, WebAssembly, portable builds without an OS marker |
| **Formats** | EXE, MSI, MSIX, APPX, AppImage, DEB, RPM, Snap, Flatpak, DMG, PKG, APK, IPA, JAR, WASM, Python wheels, ZIP, tar.gz, 7z and more |
| **Installation media** | Bootable OS images: `.iso`, `.img` (plain, gzip, xz, bzip2, zstd), `.vhd`, `.vhdx`, `.vmdk`, `.vdi`, `.qcow2`, `.ova`, `.ovf` and `.wim` |
| **Architectures** | x86_64, ARM64, x86, ARM, RISC-V, universal, any |
| **Language** | English |
| **OS images** | Distributions, appliance builds and rescue systems, catalogued under their own *Operating Systems & Images* category |
| **Release feed** | The newest release of every project, with an Atom feed and a JSON endpoint |
| **Discovery** | Full-text search, a `Ctrl+K` command palette, filters for OS, format, category, architecture, language and licence, plus CSV export |
| **Freshness** | The database is checked automatically every Thursday and Friday by GitHub Actions |
| **Dependencies** | The scanner uses the Python standard library only - no `pip install` needed |

## How the classification works

The scanner never downloads a release file, it only reads the file name.

1. **The extension** gives the first hint.
   `.exe` is Windows, `.dmg` is macOS, `.AppImage` is Linux, `.apk` is Android,
   `.deb` / `.rpm` are Linux packages.
2. **The file name** refines the guess.
   `App-1.0-win-x64.zip` is a Windows build, `App-1.0-linux-arm64.tar.gz` is a
   Linux build, `App-1.0-apple-darwin.tar.gz` is a macOS build.
   The regular expressions use look-around guards, so `darwin` is never read as
   `win` and `macos` is never read as `mac`.
3. **Architecture tokens** are extracted as well: `x86_64`, `amd64`, `x64`,
   `arm64`, `aarch64`, `riscv64`, `i686`, `armv7`, `universal`.
4. **Noise is removed.** Checksums (`.sha256`), signatures (`.sig`, `.asc`),
   SBOM files, debug symbols, source archives and rule/schema packages never
   count as a downloadable application. A file without any operating system in
   its name is reported as a portable build (`any`) instead of being guessed
   into the wrong bucket.

The rules live in [`scripts/azdir/classify.py`](scripts/azdir/classify.py) and
are covered by [`tests/test_classify.py`](tests/test_classify.py).

## Repository layout

```
scripts/            the scanner and the site generator (Python, stdlib only)
  azdir/
    classify.py     asset -> platform / architecture / format
    github.py       caching, rate-limit aware GitHub REST client
    catalog.py      repository + releases -> catalogue entry
    pipeline.py     the scan pipeline (discovery, scanning, writing)
    render.py       application pages, listing pages, sitemap
    pages.py        the hand written pages from web/
  scan.py           CLI: scan GitHub Releases
  build_site.py     CLI: render the website
  validate.py       CLI: check the catalogue
seeds/
  seeds.yml         curated list of repositories
  categories.yml    category definitions
  discovery.yml     auto-discovery search queries
data/               the generated database (committed)
  catalog.json      compact list of every application
  apps/<owner>__<repo>.json  full record of every application
  stats.json        aggregated counters
  meta.json         generation metadata
site/               the generated website (not committed)
  data/releases.json   the release feed used by the site
  data/activity.json   releases per month for the statistics chart
  releases.xml         Atom feed of the latest releases
web/                the hand written website (HTML, CSS, JS)
```

## Local development

```bash
git clone https://github.com/TheGreatAzizi/AzDirectory.git
cd AzDirectory-

# run the classifier and category tests
python tests/test_classify.py
python tests/test_categories.py

# scan GitHub Releases (anonymous = 60 requests/hour, use a token for more)
GITHUB_TOKEN=ghp_xxx python scripts/scan.py --max-repos 50

# render the website and open it in a browser
python scripts/build_site.py --serve --open
```

The scanner accepts a few useful flags:

```bash
python scripts/scan.py --no-discovery          # only re-scan the seed list
python scripts/scan.py --max-repos 500         # repositories per run
python scripts/scan.py --max-seconds 2400      # time budget of the run
python scripts/scan.py --rescan-hours 6        # refresh a repo after 6 hours
python scripts/scan.py --dry-run               # report, do not write
```

The website is served from the `site/` folder, so `python -m http.server` in
that folder works just as well.

## GitHub Actions

| Workflow | What it does |
|---|---|
| [`scan.yml`](.github/workflows/scan.yml) | Every Thursday and Friday: scan GitHub Releases, rebuild `data/`, validate it and commit the result. |
| [`scan-os.yml`](.github/workflows/scan-os.yml) | **Manual only** (`workflow_dispatch`): hunt for operating systems - runs every discovery query of the `os` group instead of the weekly round-robin, then commits what it finds. |
| [`pages.yml`](.github/workflows/pages.yml) | Render `site/` and deploy it to GitHub Pages. |
| [`validate.yml`](.github/workflows/validate.yml) | On every push and pull request: run the tests, validate the data and render the site. |

To publish the site, set
**Settings -> Pages -> Build and deployment -> Source** to **GitHub Actions**.

The `GITHUB_TOKEN` that Actions provides automatically raises the API limit
from 60 to 5000 requests per hour. For even more headroom, add a personal
access token as the `GH_TOKEN` repository secret.

## How the catalogue grows

1. **The seed list** (`seeds/seeds.yml`) contains the projects that must always
   be there. Every entry can pin a category.
2. **Auto-discovery** (`seeds/discovery.yml`) runs a list of GitHub search
   queries. Every run picks the next query, adds what it finds to the candidate
   list and remembers its position in `data/state/discovery.json`.
Queries carry a `group` tag, and the [`scan-os.yml`](.github/workflows/scan-os.yml)
workflow runs the whole `os` group at once - that is how you ask for more
operating systems without waiting for the weekly round-robin:

```bash
python scripts/scan.py --discovery-group os      # every os query
python scripts/scan.py --discovery-ids topic-iso # one specific query
```
3. **The scanner** reads the releases of every candidate, classifies the assets
   and writes the result to `data/`.

Repositories without a single downloadable binary are dropped automatically, so
the catalogue only contains software a user can actually download.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). Adding a project, fixing a wrong
classification or improving the classifier are all welcome.

## Licence

The code of AzDirectory is released under the
[AzDirectory Community License v1.1](LICENSE) (based on GNU GPL v3,
non-commercial, with mandatory attribution and linkage).
The catalogued projects keep their own licences - AzDirectory only stores metadata
and links back to the original repository.

[`scheduled`]: https://github.com/TheGreatAzizi/AzDirectory/actions/workflows/scan.yml
