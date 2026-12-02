"""Absolute path resolution and filename sanitization helpers."""

from __future__ import annotations

import os
import re
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Return absolute data directory, respecting CLIPBOT_DATA_DIR override."""
    override = os.environ.get("CLIPBOT_DATA_DIR", "").strip()
    p = Path(override).expanduser().resolve() if override else BASE_DIR / "data"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_logs_dir() -> Path:
    p = get_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_clips_dir() -> Path:
    p = get_data_dir() / "clips"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_shorts_dir() -> Path:
    p = get_data_dir() / "shorts"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_db_path() -> Path:
    return get_data_dir() / "clipbot.db"


def get_settings_file() -> Path:
    return get_data_dir() / "settings.json"


def get_log_file() -> Path:
    return get_logs_dir() / "clipbot.log"


def get_client_secrets_path() -> Path:
    override = os.environ.get("CLIPBOT_CLIENT_SECRETS", "").strip()
    if override and Path(override).expanduser().exists():
        return Path(override).expanduser().resolve()
    data_candidate = get_data_dir() / "client_secrets.json"
    if data_candidate.exists():
        return data_candidate
    return BASE_DIR / "client_secrets.json"


def get_youtube_token_path() -> Path:
    override = os.environ.get("CLIPBOT_YOUTUBE_TOKEN", "").strip()
    if override and Path(override).expanduser().exists():
        return Path(override).expanduser().resolve()
    return get_data_dir() / "youtube_token.json"


def get_assets_fonts_dir() -> Path:
    p = BASE_DIR / "assets" / "fonts"
    p.mkdir(parents=True, exist_ok=True)
    return p


_SAFE_CHARS_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(name: str, max_len: int = 80, fallback: str = "clip") -> str:
    """Strip directory traversal and unsafe characters from user-supplied filenames or titles."""
    # Extract only the final path component across both POSIX and Windows separators
    raw = str(name or "").replace("\\", "/").split("/")[-1].strip()
    if not raw or raw in {".", ".."}:
        return fallback
    stem, dot, ext = raw.rpartition(".")
    if not dot:
        stem, ext = raw, ""
    clean_stem = _SAFE_CHARS_RE.sub("_", stem).strip("._-") or fallback
    clean_ext = _SAFE_CHARS_RE.sub("", ext.lower())[:10]
    clean_stem = clean_stem[:max_len]
    return f"{clean_stem}.{clean_ext}" if clean_ext else clean_stem


def safe_join(
    base_dir: Path,
    filename: str,
    allowed_exts: set[str] | None = None,
) -> Path:
    """Resolve a sanitized filename inside base_dir, rejecting traversal and disallowed extensions."""
    base = base_dir.resolve()
    base.mkdir(parents=True, exist_ok=True)
    clean_name = sanitize_filename(filename)
    if allowed_exts is not None:
        suffix = Path(clean_name).suffix.lower()
        normalized_exts = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in allowed_exts}
        if suffix not in normalized_exts:
            raise ValueError(f"File extension '{suffix}' is not allowed. Allowed: {sorted(normalized_exts)}")
    target = (base / clean_name).resolve()
    if base not in target.parents:
        raise ValueError("Resolved path escapes base directory")
    return target
