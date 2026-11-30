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
UPSTREAM_REPO = "https://github.com/TheGreatAzizi/AzDirectory-"

#: Where the deployed site lives.
SITE_URL = "https://thegreatazizi.github.io/AzDirectory-"

# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #

#: slug -> (english label, persian label, icon key)
CATEGORY_DEFINITIONS: dict[str, dict[str, str]] = {
    "developer-tools": {"en": "Developer Tools", "fa": "ابزارهای توسعه", "icon": "code"},
    "ai-ml": {"en": "AI & Machine Learning", "fa": "هوش مصنوعی و یادگیری ماشین", "icon": "robot"},
    "productivity": {"en": "Productivity", "fa": "بهره‌وری", "icon": "bolt"},
    "multimedia": {"en": "Multimedia", "fa": "چندرسانه‌ای", "icon": "play"},
    "graphics": {"en": "Graphics & Design", "fa": "گرافیک و طراحی", "icon": "palette"},
    "games": {"en": "Games", "fa": "بازی‌ها", "icon": "gamepad"},
    "internet": {"en": "Internet & Network", "fa": "اینترنت و شبکه", "icon": "globe"},
    "communication": {"en": "Communication", "fa": "ارتباطات", "icon": "chat"},
    "security": {"en": "Security & Privacy", "fa": "امنیت و حریم خصوصی", "icon": "shield"},
    "utilities": {"en": "Utilities & System", "fa": "ابزارهای سیستمی", "icon": "wrench"},
    "science": {"en": "Science & Research", "fa": "علم و پژوهش", "icon": "flask"},
    "education": {"en": "Education", "fa": "آموزش", "icon": "book"},
    "servers": {"en": "Servers & Infrastructure", "fa": "سرور و زیرساخت", "icon": "server"},
    "office": {"en": "Office & Documents", "fa": "دفتر و اسناد", "icon": "doc"},
    "audio": {"en": "Audio", "fa": "صدا", "icon": "music"},
    "video": {"en": "Video", "fa": "ویدیو", "icon": "film"},
    "other": {"en": "Other", "fa": "سایر", "icon": "package"},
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
    "network": "internet",
    "networking": "internet",
    "web": "internet",
    "browser": "internet",
    "proxy": "internet",
    "vpn": "internet",
    "firewall": "internet",
    "downloader": "internet",
    "http-client": "internet",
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
    "monitoring": "utilities",
    "cleaner": "utilities",
    "backup": "utilities",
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
}

#: Keywords looked for in a repository description, used as a fallback.
DESCRIPTION_CATEGORY_KEYWORDS: list[tuple[str, str]] = [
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
