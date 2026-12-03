"""Paths and shared configuration for AzDirectory."""

from __future__ import annotations

import os
from pathlib import Path

#: Repository root (the folder that contains ``scripts/``).
ROOT = Path(__file__).resolve().parents[2]

SCRIPTS_DIR = ROOT / "scripts"
SEEDS_DIR = ROOT / "seeds"
DATA_DIR = ROOT / "data"
APPS_DATA_DIR = DATA_DIR / "apps"
STATE_DIR = DATA_DIR / "state"
SITE_DIR = ROOT / "site"
WEB_DIR = ROOT / "web"
CACHE_DIR = ROOT / ".cache"

SEEDS_FILE = SEEDS_DIR / "seeds.yml"
CATEGORIES_FILE = SEEDS_DIR / "categories.yml"
DISCOVERY_FILE = SEEDS_DIR / "discovery.yml"

CATALOG_FILE = DATA_DIR / "catalog.json"
STATS_FILE = DATA_DIR / "stats.json"
META_FILE = DATA_DIR / "meta.json"
DISCOVERY_STATE_FILE = STATE_DIR / "discovery.json"

GITHUB_API = os.environ.get("AZDIR_GITHUB_API", "https://api.github.com")

#: Name of the site, used in generated pages.
SITE_NAME = "AzDirectory"
SITE_TAGLINE = "The complete reference of software published on GitHub releases"
SITE_DESCRIPTION = (
    "AzDirectory indexes software that developers publish on GitHub Releases and "
    "splits it by operating system (Windows, Linux, macOS, Android, iOS, BSD) "
    "and by package format (EXE, MSI, AppImage, DEB, RPM, DMG, PKG, APK and more)."
)
SITE_LANG = "en"
SITE_AUTHOR = "TheGreatAzizi"

#: The GitHub repository that hosts the project (used for links in the UI).
UPSTREAM_REPO = "https://github.com/TheGreatAzizi/AzDirectory"

#: Where the deployed site lives.  The site is served from its own domain
#: (GitHub Pages custom domain), so every canonical URL, the sitemap, the
#: robots.txt file and the Atom feed are built from this value.
SITE_URL = "https://dir.theazizi.ir"

#: Custom domain of the GitHub Pages site.  The file with this name has to
#: exist in the published root, otherwise GitHub serves the site only from
#: ``<user>.github.io/<repo>`` again after the next deployment.
CUSTOM_DOMAIN = "dir.theazizi.ir"

# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #

#: slug -> English display label of the category.
CATEGORY_DEFINITIONS: dict[str, str] = {
    "developer-tools": "Developer Tools",
    "ai-ml": "AI & Machine Learning",
    "productivity": "Productivity",
    "multimedia": "Multimedia",
    "graphics": "Graphics & Design",
    "games": "Games",
    "internet": "Internet & Network",
    "communication": "Communication",
    "security": "Security & Privacy",
    "utilities": "Utilities & System",
    "science": "Science & Research",
    "education": "Education",
    "servers": "Servers & Infrastructure",
    "office": "Office & Documents",
    "audio": "Audio",
    "video": "Video",
    "operating-systems": "Operating Systems & Images",
    "other": "Other",
}

#: Maps GitHub topics to a category slug.
TOPIC_CATEGORY_MAP = {
    "developer-tools": "developer-tools",
    "devtools": "developer-tools",
    "ide": "developer-tools",
    "editor": "developer-tools",
    "text-editor": "developer-tools",
    "compiler": "developer-tools",
    "debugger": "developer-tools",
    "terminal": "developer-tools",
    "cli": "developer-tools",
    "sdk": "developer-tools",
    "framework": "developer-tools",
    "library": "developer-tools",
    "build-tool": "developer-tools",
    "package-manager": "developer-tools",
    "package-management": "developer-tools",
    "version-control": "developer-tools",
    "git": "developer-tools",
    "static-site-generator": "developer-tools",
    "ai": "ai-ml",
    "artificial-intelligence": "ai-ml",
    "machine-learning": "ai-ml",
    "deep-learning": "ai-ml",
    "llm": "ai-ml",
    "llm-agent": "ai-ml",
    "nlp": "ai-ml",
    "computer-vision": "ai-ml",
    "generative-ai": "ai-ml",
    "chatgpt": "ai-ml",
    "assistant": "ai-ml",
    "productivity": "productivity",
    "notes": "productivity",
    "todo": "productivity",
    "task-management": "productivity",
    "workflow": "productivity",
    "automation": "productivity",
    "calendar": "productivity",
    "kanban": "productivity",
    "multimedia": "multimedia",
    "media-player": "multimedia",
    "media": "multimedia",
    "photo": "graphics",
    "image": "graphics",
    "image-editor": "graphics",
    "photo-editor": "graphics",
    "graphics": "graphics",
    "design": "graphics",
    "vector-graphics": "graphics",
    "cad": "graphics",
    "3d": "graphics",
    "blender": "graphics",
    "game": "games",
    "games": "games",
    "gaming": "games",
    "game-engine": "games",
    "rpg": "games",
    "minecraft": "games",
    "network": "internet",
    "networking": "internet",
    "web": "internet",
    "browser": "internet",
    "proxy": "internet",
    "vpn": "internet",
    "firewall": "internet",
    "downloader": "internet",
    "http-client": "internet",
    "rss-reader": "internet",
    "file-transfer": "internet",
    "chat": "communication",
    "messaging": "communication",
    "communication": "communication",
    "email": "communication",
    "forum": "communication",
    "social": "communication",
    "security": "security",
    "encryption": "security",
    "privacy": "security",
    "antivirus": "security",
    "password-manager": "security",
    "authentication": "security",
    "utilities": "utilities",
    "utility": "utilities",
    "system": "utilities",
    "appimage": "utilities",
    "packaging": "utilities",
    "flatpak": "utilities",
    "snap": "utilities",
    "monitoring": "utilities",
    "cleaner": "utilities",
    "backup": "utilities",
    "window-manager": "utilities",
    "application-launcher": "utilities",
    "science": "science",
    "research": "science",
    "astronomy": "science",
    "biology": "science",
    "chemistry": "science",
    "physics": "science",
    "medical": "science",
    "education": "education",
    "learning": "education",
    "education": "education",
    "course": "education",
    "server": "servers",
    "self-hosted": "servers",
    "hosting": "servers",
    "database": "servers",
    "docker": "servers",
    "kubernetes": "servers",
    "infrastructure": "servers",
    "office": "office",
    "document": "office",
    "pdf": "office",
    "spreadsheet": "office",
    "presentation": "office",
    "audio": "audio",
    "music": "audio",
    "podcast": "audio",
    "sound": "audio",
    "video": "video",
    "streaming": "video",
    "movie": "video",
    # Topics are self-assigned and noisy: a download manager once carried
    # "linux-distribution", and "iso" is also the name of disk *mounting*
    # tools.  Operating systems are recognised from the repository
    # description (DESCRIPTION_CATEGORY_KEYWORDS above) instead, and from the
    # curated seeds.
}

#: Keywords looked for in a repository description, used as a fallback.
DESCRIPTION_CATEGORY_KEYWORDS: list[tuple[str, str]] = [
    ("linux distribution", "operating-systems"),
    ("linux distro", "operating-systems"),
    ("bootable", "operating-systems"),
    ("installation media", "operating-systems"),
    ("installer image", "operating-systems"),
    ("live image", "operating-systems"),
    ("disk image", "operating-systems"),
    # The hyphenated form is what a distribution says about itself; the plain
    # phrase would match any tool that runs "on common Linux-based operating
    # systems" (AppImageKit, for example).
    ("operating-system", "operating-systems"),
    ("game engine", "games"),
    ("game", "games"),
    ("rpg", "games"),
    ("chatbot", "ai-ml"),
    ("llm", "ai-ml"),
    ("machine learning", "ai-ml"),
    ("neural", "ai-ml"),
    ("image editor", "graphics"),
    ("photo editor", "graphics"),
    ("vector graphics", "graphics"),
    ("3d", "graphics"),
    ("video player", "multimedia"),
    ("media player", "multimedia"),
    ("music player", "audio"),
    ("audio player", "audio"),
    ("podcast", "audio"),
    ("password manager", "security"),
    ("encryption", "security"),
    ("antivirus", "security"),
    ("vpn", "security"),
    ("markdown", "productivity"),
    ("note-taking", "productivity"),
    ("todo", "productivity"),
    ("task", "productivity"),
    ("calendar", "productivity"),
    ("terminal", "developer-tools"),
    ("shell", "developer-tools"),
    ("editor", "developer-tools"),
    ("ide", "developer-tools"),
    ("compiler", "developer-tools"),
    ("framework", "developer-tools"),
    ("library", "developer-tools"),
    ("sdk", "developer-tools"),
    ("database", "servers"),
    ("self-hosted", "servers"),
    ("web server", "servers"),
    ("monitoring", "servers"),
    ("pdf", "office"),
    ("office", "office"),
    ("spreadsheet", "office"),
    ("document", "office"),
    ("email", "communication"),
    ("chat", "communication"),
    ("browser", "internet"),
    ("proxy", "internet"),
    ("downloader", "internet"),
    ("torrent", "internet"),
    ("automation", "productivity"),
    ("science", "science"),
    ("education", "education"),
    ("learning", "education"),
    ("course", "education"),
]

#: Broad keywords used only when the precise rules found nothing.  They run
#: last, so a word like "library" can rescue a project from "other" without
#: ever pulling a game or an editor out of a category it already matched.
FALLBACK_CATEGORY_KEYWORDS: list[tuple[str, str]] = [
    ("reverse engineering", "security"),
    ("reverse-engineer", "security"),
    ("reverse engineer", "security"),
    ("malware", "security"),
    ("pentest", "security"),
    ("speech", "audio"),
    ("kanban", "productivity"),
    ("download manager", "internet"),
    ("rss", "internet"),
    ("file transfer", "internet"),
    ("file sharing", "internet"),
    ("cloud storage", "internet"),
    ("remote desktop", "internet"),
    ("package manager", "developer-tools"),
    ("debugger", "developer-tools"),
    ("runtime", "developer-tools"),
    ("library", "developer-tools"),
    ("template", "developer-tools"),
    ("launcher", "utilities"),
    ("window manager", "utilities"),
    ("keyboard", "utilities"),
    ("toolbox", "utilities"),
    ("toolkit", "utilities"),
    ("file manager", "utilities"),
    ("clipboard", "utilities"),
    ("screenshot", "utilities"),
    ("theme", "utilities"),
    ("driver", "utilities"),
    ("configuration", "utilities"),
    ("minecraft", "games"),
    ("emulator", "games"),
    ("server", "servers"),
]
