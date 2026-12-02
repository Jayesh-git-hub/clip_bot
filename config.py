"""Backward-compatible wrapper around core.config (call get_settings() at runtime)."""

from core.config import (
    NICHE_PRESETS,
    SUBTITLE_STYLES,
    ClipBotSettings,
    get_settings,
    save_settings,
)
from core.paths import (
    BASE_DIR,
    get_client_secrets_path,
    get_clips_dir,
    get_shorts_dir,
    get_youtube_token_path,
)

__all__ = [
    "BASE_DIR",
    "NICHE_PRESETS",
    "SUBTITLE_STYLES",
    "ClipBotSettings",
    "get_client_secrets_path",
    "get_clips_dir",
    "get_settings",
    "get_shorts_dir",
    "get_youtube_token_path",
    "save_settings",
]


def __getattr__(name: str):
    """Dynamic attribute fallback so legacy callers reading config.FOO see fresh settings."""
    s = get_settings()
    mapping = {
        "CURRENT_NICHE": s.current_niche,
        "STREAM_SOURCES": s.stream_sources,
        "SEARCH_KEYWORDS": s.search_keywords,
        "TITLE_TEMPLATE": s.title_template,
        "DESCRIPTION_TEMPLATE": s.description_template,
        "TAGS": s.default_tags,
        "AUTO_UPLOAD_IMMEDIATELY": s.auto_upload_immediately,
        "SOURCE_POLICY": s.source_policy,
        "LICENSE_PERMISSION_GRANTED": s.license_permission_granted,
        "LICENSE_ATTRIBUTION": s.license_attribution,
        "OWN_CHANNEL_URLS": s.own_channel_urls,
        "CLIP_DURATION_SECONDS": s.clip_duration_seconds,
        "MIN_CLIP_GAP_SECONDS": s.min_clip_gap_seconds,
        "AUDIO_SPIKE_THRESHOLD": s.audio_spike_threshold,
        "CLIPS_PER_STREAM": s.clips_per_stream,
        "OUTPUT_DIR": str(get_clips_dir()),
        "SHORTS_DIR": str(get_shorts_dir()),
        "OUTPUT_WIDTH": s.output_width,
        "OUTPUT_HEIGHT": s.output_height,
        "OUTPUT_FPS": s.output_fps,
        "OUTPUT_BITRATE": s.output_bitrate,
        "LAYOUT_MODE": s.layout_mode,
        "FACECAM_CORNER": s.facecam_corner,
        "CHANNEL_NAME": s.channel_name,
        "WATERMARK_TEXT": s.watermark_text,
        "AFFILIATE_LINK": s.affiliate_link,
        "YOUTUBE_CLIENT_SECRETS": str(get_client_secrets_path()),
        "YOUTUBE_CREDENTIALS_CACHE": str(get_youtube_token_path()),
        "CATEGORY_ID": s.category_id,
        "PRIVACY_STATUS": s.privacy_status,
        "USE_AUTO_CAPTIONS": s.use_auto_captions,
        "CAPTION_FONT_SIZE": s.caption_font_size,
        "CAPTION_MARGIN_V": s.caption_margin_v,
        "ACTIVE_SUBTITLE_STYLE": s.active_subtitle_style,
        "STREAM_CHECK_INTERVAL_MINUTES": s.stream_check_interval_minutes,
        "MAX_UPLOADS_PER_DAY": s.max_uploads_per_day,
        "UPLOAD_HOUR_NZ": 7,
        "UPLOAD_TIMEZONE": "Pacific/Auckland",
    }
    if name in mapping:
        return mapping[name]
    raise AttributeError(f"module 'config' has no attribute {name!r}")
