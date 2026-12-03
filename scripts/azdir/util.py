"""Small helpers shared by the AzDirectory scripts.

Standard library only on purpose: the GitHub Actions workflow must be able to
run this code without installing anything.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

_SLUG_STRIP = re.compile(r"[^a-z0-9]+")


def utcnow() -> datetime:
    """Timezone-aware "now" in UTC."""
    return datetime.now(timezone.utc)


def iso_now() -> str:
    """ISO-8601 timestamp used in every generated file."""
    return utcnow().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str, *, fallback: str = "unknown", max_length: int = 80) -> str:
    """Turn an arbitrary string into a filesystem/URL friendly slug.

    Unicode is normalised to ASCII (``VLC`` -> ``vlc``) but non-latin names
    fall back to a hash instead of being dropped entirely.
    """
    value = (value or "").strip().lower()
    normalised = unicodedata.normalize("NFKD", value)
    ascii_value = normalised.encode("ascii", "ignore").decode("ascii")
    slug = _SLUG_STRIP.sub("-", ascii_value).strip("-")
    if not slug:
        digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:10]
        slug = f"{fallback}-{digest}"
    return slug[:max_length].strip("-") or fallback


def repo_slug(full_name: str) -> str:
    """``owner/repo`` -> ``owner__repo`` (safe for one-file-per-app layout).

    The ``__`` separator is deliberate: slugifying the whole path would make
    ``owner/repo`` and ``owner-repo/repo`` collide.
    """
    owner, _, repo = full_name.partition("/")
    if not repo:
        return slugify(full_name.replace("/", "__"), fallback="repo", max_length=120)
    return f"{slugify(owner, fallback='owner', max_length=60)}__{slugify(repo, fallback='repo', max_length=60)}"


def normalize_url(value: str) -> str:
    """Return an absolute web address.

    GitHub does not require a scheme in a repository's homepage field, and a
    bare ``example.com`` in an ``href`` is treated as a *relative* link by the
    browser.  Prefix such values so every generated link leaves the site.
    """
    url = (value or "").strip()
    if not url:
        return ""
    lowered = url.lower()
    if "://" in url or lowered.startswith(("mailto:", "/")):
        return url
    return "https://" + url.lstrip("/")


def app_slug(full_name: str) -> str:
    """``owner/repo`` -> ``owner-repo`` (safe for pretty URLs)."""
    owner, _, repo = full_name.partition("/")
    return slugify(f"{owner}-{repo}", fallback="app", max_length=100)


def read_json(path: Path, default: Any = None) -> Any:
    """Read JSON, returning ``default`` when the file does not exist."""
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON: {exc}") from exc


def write_json(path: Path, payload: Any, *, indent: int | None = None, sort_keys: bool = False) -> None:
    """Atomically write JSON (tmp file + replace) so partial writes never land."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=indent, sort_keys=sort_keys, separators=(",", ":") if indent is None else None)
    _atomic_write(path, text + "\n")


def write_text(path: Path, text: str) -> None:
    """Atomically write a text file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(path, text)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", newline="\n", delete=False, dir=str(path.parent), prefix=f".{path.name}."
    )
    try:
        with handle:
            handle.write(text)
        os.replace(handle.name, path)
    except BaseException:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


def chunked(items: Iterable[Any], size: int) -> Iterator[list[Any]]:
    """Yield lists of at most ``size`` elements."""
    batch: list[Any] = []
    for item in items:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def human_size(num_bytes: int | None) -> str:
    """Format a byte count for humans (``1.2 MB``)."""
    if not num_bytes:
        return "-"
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def parse_size(value: str | None) -> int | None:
    """Parse ``1.2 GB`` / ``500MB`` / ``1024`` into a byte count."""
    if not value:
        return None
    text = value.strip().lower().replace(",", "")
    match = re.match(r"^([0-9]*\.?[0-9]+)\s*([kmgt]?i?b?)?$", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = (match.group(2) or "b").rstrip("b") or ""
    factors = {"": 1, "k": 1024, "ki": 1024, "m": 1024**2, "mi": 1024**2, "g": 1024**3, "gi": 1024**3, "t": 1024**4, "ti": 1024**4}
    return int(number * factors.get(unit, 1))


def clip(text: str | None, limit: int = 240) -> str:
    """Shorten a string and normalise whitespace."""
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def load_yaml(path: Path) -> Any:
    """Load a YAML file without requiring PyYAML.

    GitHub Actions runners do have PyYAML available, but keeping the scripts
    stdlib-only means they also run on a bare Python install.  The seed files
    therefore use a deliberately small YAML subset which this parser handles:
    nested mappings, block sequences, inline ``[a, b]`` lists, quoted strings,
    comments and ``---`` document markers.
    """
    text = path.read_text(encoding="utf-8")
    try:  # pragma: no cover - PyYAML is used when available because it is stricter
        import yaml  # type: ignore

        return yaml.safe_load(text)
    except ImportError:
        return _mini_yaml(text)


def _mini_yaml(text: str) -> Any:
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        without_comment = _strip_yaml_comment(raw)
        if not without_comment.strip():
            continue
        if without_comment.strip() in {"---", "..."}:
            continue
        indent = len(without_comment) - len(without_comment.lstrip(" "))
        lines.append((indent, without_comment.strip()))
    value, _ = _parse_yaml_block(lines, 0, 0)
    return value


def _strip_yaml_comment(line: str) -> str:
    result: list[str] = []
    in_single = False
    in_double = False
    previous = ""
    for char in line:
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        if char == "#" and not in_single and not in_double and previous in {"", " "}:
            break
        result.append(char)
        previous = char
    return "".join(result).rstrip()


def _parse_yaml_block(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    if index >= len(lines):
        return None, index
    if lines[index][1].startswith("- "):
        return _parse_yaml_sequence(lines, index, indent)
    return _parse_yaml_mapping(lines, index, indent)


def _parse_yaml_sequence(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    while index < len(lines):
        line_indent, content = lines[index]
        if line_indent < indent or not content.startswith("- "):
            break
        body = content[2:].strip()
        index += 1
        if ":" in body and not body.startswith(("'", '"')):
            key, _, value = body.partition(":")
            entry: dict[str, Any] = {}
            value = value.strip()
            if value:
                entry[key.strip()] = _parse_scalar(value)
            else:
                nested, index = _parse_yaml_block(lines, index, line_indent + 2)
                entry[key.strip()] = nested
            while index < len(lines) and lines[index][0] > line_indent and not lines[index][1].startswith("- "):
                sub_indent, sub_content = lines[index]
                sub_key, _, sub_value = sub_content.partition(":")
                sub_value = sub_value.strip()
                index += 1
                if sub_value:
                    entry[sub_key.strip()] = _parse_scalar(sub_value)
                else:
                    nested, index = _parse_yaml_block(lines, index, sub_indent + 2)
                    entry[sub_key.strip()] = nested
            items.append(entry)
        elif body:
            items.append(_parse_scalar(body))
    return items, index


def _parse_yaml_mapping(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[dict[str, Any], int]:
    mapping: dict[str, Any] = {}
    while index < len(lines):
        line_indent, content = lines[index]
        if line_indent < indent:
            break
        if content.startswith("- "):
            break
        key, _, value = content.partition(":")
        key = key.strip().strip("'\"")
        value = value.strip()
        index += 1
        if value:
            mapping[key] = _parse_scalar(value)
        else:
            if index < len(lines) and lines[index][0] > line_indent:
                nested, index = _parse_yaml_block(lines, index, lines[index][0])
                mapping[key] = nested
            else:
                mapping[key] = None
    return mapping, index


def _parse_scalar(value: str) -> Any:
    value = value.strip()
    if not value:
        return ""
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "yes"}:
        return True
    if lowered in {"false", "no"}:
        return False
    if lowered in {"null", "~"}:
        return None
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if re.fullmatch(r"-?\d*\.\d+", value):
        return float(value)
    return value
