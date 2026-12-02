"""Runtime-reloaded application configuration using pydantic-settings."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.paths import BASE_DIR, get_data_dir, get_settings_file

NICHE_PRESETS: dict[str, dict[str, Any]] = {
    "GTA 6": {
        "name": "GTA 6 & Open World Gaming",
        "stream_sources": [
            "https://www.youtube.com/@theRadBrad",
            "https://www.youtube.com/@TGG",
            "https://www.youtube.com/@MKIceAndFire",
        ],
        "keywords": [
            "GTA 6 gameplay walkthrough",
            "GTA 6 highlights",
        ],
        "title_template": "GTA 6 INSANE Moment #{number} #GTA6 #Shorts",
        "desc_template": (
            "GTA 6 Best Clips #{number}\n\n"
            "More details:\n{link}\n\n"
            "{attribution}\n"
            "#GTA6 #GrandTheftAuto6 #Shorts #Gaming"
        ),
        "tags": ["GTA 6", "GTA VI", "Grand Theft Auto 6", "GTA 6 clips", "gaming shorts"],
        "default_layout": "blurred",
    },
    "KAI_AND_SPEED": {
        "name": "Streamers & Reaction Highlights",
        "stream_sources": [],
        "keywords": ["gaming funny stream moments"],
        "title_template": "FUNNIEST STREAM MOMENT #{number} #Shorts",
        "desc_template": (
            "Stream Highlights #{number}\n\n"
            "{link}\n\n"
            "{attribution}\n"
            "#Shorts #StreamClips #FunnyMoments"
        ),
        "tags": ["stream clips", "funny moments", "gaming highlights", "Shorts"],
        "default_layout": "stacked_cam_top",
    },
    "VALORANT": {
        "name": "Valorant & Tactical FPS Highlights",
        "stream_sources": [],
        "keywords": ["Valorant radiant clutch stream"],
        "title_template": "VALORANT CLUTCH #{number} #Valorant #Shorts",
        "desc_template": (
            "Valorant Moments #{number}\n\n"
            "{link}\n\n"
            "{attribution}\n"
            "#Valorant #ValorantClips #Clutch #Shorts #Gaming"
        ),
        "tags": ["Valorant", "Valorant clips", "Clutch", "FPS", "Shorts"],
        "default_layout": "blurred",
    },
    "COD_WARZONE": {
        "name": "Call of Duty: Warzone & Rebirth",
        "stream_sources": [],
        "keywords": ["Warzone clutch gameplay"],
        "title_template": "WARZONE 1v4 CLUTCH #{number} #Warzone #Shorts",
        "desc_template": (
            "Warzone Clutch Plays #{number}\n\n"
            "{link}\n\n"
            "{attribution}\n"
            "#Warzone #CallOfDuty #CoD #Gaming #Shorts"
        ),
        "tags": ["Warzone", "Call of Duty", "CoD clips", "Gaming", "Shorts"],
        "default_layout": "blurred",
    },
    "PODCASTS": {
        "name": "Podcasts, Interviews & Commentary",
        "stream_sources": [],
        "keywords": ["podcast interview highlight"],
        "title_template": "KEY INSIGHT #{number} #Podcast #Shorts",
        "desc_template": (
            "Podcast Highlights #{number}\n\n"
            "{link}\n\n"
            "{attribution}\n"
            "#Podcast #Insights #Shorts"
        ),
        "tags": ["Podcast", "Insights", "Shorts"],
        "default_layout": "blurred",
    },
}

SUBTITLE_STYLES: dict[str, dict[str, Any]] = {
    "MrBeast Neon Yellow": {
        "PrimaryColour": "&H0000FFFF",
        "HighlightColour": "&H0000A5FF",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2,
    },
    "Crisp White Outline": {
        "PrimaryColour": "&H00FFFFFF",
        "HighlightColour": "&H0000FFFF",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2,
    },
    "Viral Flame Red": {
        "PrimaryColour": "&H000045FF",
        "HighlightColour": "&H0000FFFF",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2,
    },
    "Cyber Cyan": {
        "PrimaryColour": "&H00FFFF00",
        "HighlightColour": "&H00FFFFFF",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2,
    },
    "Neon Green": {
        "PrimaryColour": "&H0000FF00",
        "HighlightColour": "&H00FFFFFF",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2,
    },
}


class ClipBotSettings(BaseSettings):
    """Application settings loaded from .env + settings.json with safe defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_prefix="CLIPBOT_",
        extra="ignore",
    )

    # Compliance & Source Policy
    source_policy: Literal["own", "licensed", "local_upload"] = "own"
    license_permission_granted: bool = False
    license_attribution: str = ""
    own_channel_urls: list[str] = Field(default_factory=list)

    # Active Niche & Metadata Templates
    current_niche: str = "GTA 6"
    stream_sources: list[str] = Field(default_factory=lambda: list(NICHE_PRESETS["GTA 6"]["stream_sources"]))
    search_keywords: list[str] = Field(default_factory=lambda: list(NICHE_PRESETS["GTA 6"]["keywords"]))
    title_template: str = NICHE_PRESETS["GTA 6"]["title_template"]
    description_template: str = NICHE_PRESETS["GTA 6"]["desc_template"]
    default_tags: list[str] = Field(default_factory=lambda: list(NICHE_PRESETS["GTA 6"]["tags"]))

    # Branding & Affiliate
    channel_name: str = "My Gaming Channel"
    watermark_text: str = "@YourHandle"
    affiliate_link: str = ""

    # Upload & Quota Rules
    privacy_status: Literal["private", "unlisted", "public"] = "private"
    auto_upload_immediately: bool = False
    category_id: str = "20"
    daily_quota_units: int = 10000
    upload_quota_cost: int = 1600
    max_uploads_per_day: int = 6

    # Source Download & Retention
    max_download_minutes: int = 10
    max_download_filesize: str = "500M"
    retain_source_files: bool = False
    max_upload_size_mb: int = 500
    stream_check_interval_minutes: int = 15

    # Clipping & Highlight Detection
    min_source_seconds: float = 20.0
    clip_duration_seconds: int = 55
    min_clip_duration_seconds: int = 20
    max_clip_duration_seconds: int = 180
    min_clip_gap_seconds: int = 30
    audio_spike_threshold: float = 0.75
    clips_per_stream: int = 10

    # Video & Subtitle Formatting
    output_width: int = 1080
    output_height: int = 1920
    output_fps: int = 30
    output_bitrate: str = "5M"
    layout_mode: Literal["blurred", "stacked_cam_top", "stacked_cam_bot"] = "blurred"
    facecam_corner: Literal["bottom-right", "bottom-left", "top-right", "top-left"] = "bottom-right"
    zoom_enabled: bool = True
    use_auto_captions: bool = True
    whisper_model_size: str = "base"
    caption_font_size: int = 40
    caption_margin_v: int = 260
    active_subtitle_style: str = "MrBeast Neon Yellow"


_CACHE_LOCK = threading.Lock()
_CACHED_SETTINGS: ClipBotSettings | None = None
_CACHED_MTIMES: tuple[float, float, str] | None = None


def _file_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return -1.0


def _load_json_overrides(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def get_settings(force_reload: bool = False) -> ClipBotSettings:
    """Return current settings, invalidating cache whenever settings.json, .env, or data dir changes."""
    global _CACHED_SETTINGS, _CACHED_MTIMES

    data_dir = str(get_data_dir())
    settings_path = get_settings_file()
    env_path = BASE_DIR / ".env"
    mtimes = (_file_mtime(settings_path), _file_mtime(env_path), data_dir)

    with _CACHE_LOCK:
        if not force_reload and _CACHED_SETTINGS is not None and mtimes == _CACHED_MTIMES:
            return _CACHED_SETTINGS

        overrides = _load_json_overrides(settings_path)
        env_kwargs: dict[str, Any] = {}
        if env_path.exists():
            env_kwargs["_env_file"] = str(env_path)
        base = ClipBotSettings(**env_kwargs)
        if overrides:
            # Merge JSON overrides onto env/default settings
            valid_fields = set(ClipBotSettings.model_fields.keys())
            filtered = {k: v for k, v in overrides.items() if k in valid_fields}
            merged = base.model_dump()
            merged.update(filtered)
            _CACHED_SETTINGS = ClipBotSettings.model_validate(merged)
        else:
            _CACHED_SETTINGS = base

        _CACHED_MTIMES = mtimes
        return _CACHED_SETTINGS


def save_settings(updates: dict[str, Any]) -> ClipBotSettings:
    """Persist settings updates to settings.json and SQLite settings table, then invalidate cache."""
    global _CACHED_SETTINGS, _CACHED_MTIMES

    settings_path = get_settings_file()
    current = _load_json_overrides(settings_path)
    valid_fields = set(ClipBotSettings.model_fields.keys())
    for k, v in updates.items():
        if k in valid_fields:
            current[k] = v

    settings_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = settings_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(current, indent=2), encoding="utf-8")
    tmp_path.replace(settings_path)

    # Mirror into SQLite settings table if db module is available
    try:
        from core.db import set_db_settings_bulk

        set_db_settings_bulk(current)
    except (OSError, ValueError):
        pass

    with _CACHE_LOCK:
        _CACHED_SETTINGS = None
        _CACHED_MTIMES = None

    return get_settings(force_reload=True)
