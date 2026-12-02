"""
Phase 1: Policy-Guarded Stream Monitor & Unified Segment Downloader.
Enforces source_policy ('own', 'licensed', 'local_upload'), supports flat-playlist
channel scanning (/streams, /videos), and slices remote media with download_ranges.
"""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yt_dlp

from core import config as core_config
from core import db as core_db
from core.logging_setup import setup_logging
from core.paths import get_clips_dir, sanitize_filename

log = setup_logging("monitor")

NON_ENGLISH_CREATORS = (
    "carryislive",
    "carryminati",
    "technogamerz",
    "totalgaming",
    "hindustangamer",
    "mythpat",
)


class _QuietYtdlpLogger:
    def debug(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


def check_source_policy_allowed(
    source_policy: str | None = None,
    licensed_ok: bool | None = None,
    attribution: str | None = None,
    own_channels: list[str] | None = None,
) -> tuple[bool, str]:
    """Enforce compliance guard before any remote stream discovery."""
    s = core_config.get_settings()
    policy = (source_policy if source_policy is not None else s.source_policy).strip().lower()
    ok = s.license_permission_granted if licensed_ok is None else bool(licensed_ok)
    attr = (s.license_attribution if attribution is None else attribution).strip()
    channels = s.own_channel_urls if own_channels is None else own_channels

    if policy == "local_upload":
        return False, "Remote discovery is blocked under source_policy='local_upload'."
    if policy == "own":
        if not channels:
            return False, (
                "Auto-discovery of third-party creators is blocked under source_policy='own'. "
                "Add your own channel URLs in settings or switch to 'licensed' with permission & attribution."
            )
        return True, "own"
    if policy == "licensed":
        if not ok or not attr:
            return False, (
                "source_policy='licensed' requires explicit permission confirmation AND attribution text."
            )
        return True, "licensed"
    return False, f"Unknown source_policy: {policy}"


def _normalize_channel_feeds(channel_url: str) -> list[str]:
    base = channel_url.strip().rstrip("/")
    if not base:
        return []
    if base.endswith(("/streams", "/videos")):
        return [base]
    return [f"{base}/streams", f"{base}/videos"]


def _collect_channel_entries(ydl: yt_dlp.YoutubeDL, channel_url: str, max_items: int = 5) -> list[dict[str, Any]]:
    """Run yt-dlp flat-playlist scan across a channel's /streams and /videos tabs."""
    collected: list[dict[str, Any]] = []
    for feed_url in _normalize_channel_feeds(channel_url):
        try:
            res = ydl.extract_info(feed_url, download=False)
            entries = (res or {}).get("entries") or []
            for entry in entries[:max_items]:
                if not entry:
                    continue
                vid_id = entry.get("id")
                if not vid_id:
                    continue
                url = entry.get("url") or f"https://www.youtube.com/watch?v={vid_id}"
                if not str(url).startswith("http"):
                    url = f"https://www.youtube.com/watch?v={vid_id}"
                collected.append(
                    {
                        "url": url,
                        "title": entry.get("title") or vid_id,
                        "channel": entry.get("uploader") or entry.get("channel") or channel_url,
                        "id": vid_id,
                        "is_live_now": bool(entry.get("is_live") or entry.get("live_status") == "is_live"),
                        "view_count": int(entry.get("view_count") or 0),
                        "duration": int(entry.get("duration") or 0),
                    }
                )
        except Exception as exc:
            log.warning("Channel playlist scan failed for %s: %s", feed_url, exc)
    return collected


def find_top_gta6_videos(
    keywords_override: list[str] | None = None,
    channels_override: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Discover candidate videos honoring active source_policy, UI channels, and UI keywords.
    Returns unique unprocessed candidates sorted descending by view_count.
    """
    s = core_config.get_settings()
    channels = channels_override if channels_override is not None else (
        s.own_channel_urls if s.source_policy == "own" else s.stream_sources
    )
    keywords = keywords_override if keywords_override is not None else s.search_keywords

    allowed, mode = check_source_policy_allowed(own_channels=channels if s.source_policy == "own" else None)
    if not allowed:
        log.warning("Compliance guard blocked discovery: %s", mode)
        return []

    core_db.init_db()
    candidates: list[dict[str, Any]] = []

    flat_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "playlistend": 5,
        "logger": _QuietYtdlpLogger(),
        "skip_download": True,
        "ignoreerrors": True,
    }

    with yt_dlp.YoutubeDL(flat_opts) as ydl:
        for ch_url in channels:
            candidates.extend(_collect_channel_entries(ydl, ch_url))

    # Keyword search is permitted ONLY under explicit 'licensed' policy
    if mode == "licensed" and keywords:
        search_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "playlistend": 4,
            "logger": _QuietYtdlpLogger(),
            "skip_download": True,
            "ignoreerrors": True,
            "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
        }
        with yt_dlp.YoutubeDL(search_opts) as ydl:
            for kw in keywords:
                if not kw.strip():
                    continue
                try:
                    res = ydl.extract_info(f"ytsearch4:{kw.strip()}", download=False)
                    for entry in (res or {}).get("entries") or []:
                        if not entry:
                            continue
                        vid_id = entry.get("id")
                        if not vid_id:
                            continue
                        title = entry.get("title", "")
                        channel = entry.get("uploader") or entry.get("channel") or "Unknown"
                        if any(tok in channel.lower() or tok in title.lower() for tok in NON_ENGLISH_CREATORS):
                            continue
                        candidates.append(
                            {
                                "url": f"https://www.youtube.com/watch?v={vid_id}",
                                "title": title,
                                "channel": channel,
                                "id": vid_id,
                                "is_live_now": bool(entry.get("is_live") or entry.get("live_status") == "is_live"),
                                "view_count": int(entry.get("view_count") or 0),
                                "duration": int(entry.get("duration") or 0),
                            }
                        )
                except Exception as exc:
                    log.warning("Keyword search failed for '%s': %s", kw, exc)

    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    min_src = int(s.min_source_seconds)
    for item in candidates:
        vid_id = item["id"]
        if vid_id in seen or core_db.is_source_processed(vid_id):
            continue
        dur = int(item.get("duration") or 0)
        is_live = bool(item.get("is_live_now"))
        # Skip short clips only when duration is known and < min_source_seconds
        if not is_live and 0 < dur < min_src:
            continue
        seen.add(vid_id)
        unique.append(item)

    unique.sort(key=lambda x: x.get("view_count", 0), reverse=True)
    log.info("Discovery found %d eligible candidate(s) under policy '%s'.", len(unique), mode)
    return unique


find_live_gta6_streams = find_top_gta6_videos


def build_download_command(
    stream_url: str,
    output_path: str,
    duration_minutes: int = 10,
    start_seconds: int = 0,
    is_live: bool = False,
    video_duration: int = 0,
    max_filesize: str = "500M",
    max_height: int = 1080,
) -> list[str]:
    """Build argument list for sliced yt-dlp downloads (never downloads full multi-hour VODs)."""
    s = core_config.get_settings()
    capped_minutes = max(1, min(int(duration_minutes), int(s.max_download_minutes)))
    capped_seconds = capped_minutes * 60

    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--extractor-args",
        "youtube:player_client=android,web",
        "--format",
        f"bestvideo[height<={max_height}]+bestaudio/best[height<={max_height}]",
        "--merge-output-format",
        "mp4",
        "--max-filesize",
        max_filesize or s.max_download_filesize,
        "--force-keyframes-at-cuts",
        "--output",
        output_path,
    ]

    if is_live:
        cmd.extend(
            [
                "--downloader",
                "ffmpeg",
                "--downloader-args",
                f"ffmpeg:-t {capped_seconds}",
            ]
        )
    else:
        effective_start = int(start_seconds)
        if effective_start <= 0 and video_duration > 1800:
            effective_start = 180
        end_sec = effective_start + capped_seconds
        cmd.extend(["--download-sections", f"*{effective_start}-{end_sec}"])

    cmd.append(stream_url)
    return cmd


def download_stream_segment(
    stream_url: str,
    output_path: str,
    duration_minutes: int = 10,
    start_seconds: int = 0,
    is_live: bool = False,
    video_duration: int = 0,
    max_filesize: str | None = None,
) -> bool:
    """Unified sliced downloader used across Studio, Monitor, Worker, and CLI."""
    s = core_config.get_settings()
    limit_size = max_filesize or s.max_download_filesize
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    for max_h in (1080, 720):
        cmd = build_download_command(
            stream_url=stream_url,
            output_path=output_path,
            duration_minutes=duration_minutes,
            start_seconds=start_seconds,
            is_live=is_live,
            video_duration=video_duration,
            max_filesize=limit_size,
            max_height=max_h,
        )
        log.info("Downloading %dm slice (%dp cap, max %s) from %s", duration_minutes, max_h, limit_size, stream_url)
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=max(120, duration_minutes * 90))
            if res.returncode == 0 and Path(output_path).exists():
                size_mb = Path(output_path).stat().st_size / (1024 * 1024)
                log.info("Downloaded slice %.1f MB -> %s", size_mb, output_path)
                return True
            log.warning("yt-dlp (%dp) failed: %s", max_h, (res.stderr or "")[-250:])
        except subprocess.TimeoutExpired:
            if Path(output_path).exists():
                return True
            log.warning("Download timeout reached at %dp.", max_h)
        except Exception as exc:
            log.error("Download error: %s", exc)
    return False


def monitor_and_download(
    once: bool = False,
    keywords_override: list[str] | None = None,
    channels_override: list[str] | None = None,
) -> int:
    """Discover eligible streams once per cycle and enqueue/process them cleanly."""
    import clipper

    core_db.init_db()
    log.info("Stream monitor started (once=%s).", once)

    while True:
        s = core_config.get_settings()
        candidates = find_top_gta6_videos(
            keywords_override=keywords_override,
            channels_override=channels_override,
        )
        if not candidates:
            log.info("No eligible streams found in this cycle.")
        else:
            top = candidates[0]
            ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
            safe_title = sanitize_filename(top.get("title", "stream"), max_len=45)
            out_file = str(get_clips_dir() / f"{ts}_{safe_title}.mp4")

            ok = download_stream_segment(
                stream_url=top["url"],
                output_path=out_file,
                duration_minutes=s.max_download_minutes,
                is_live=bool(top.get("is_live_now", False)),
                video_duration=int(top.get("duration", 0)),
            )
            if ok:
                core_db.mark_source_processed(top["id"], top.get("title", ""))
                clipper.process_video(
                    out_file,
                    prune_source_after=not s.retain_source_files,
                )

        if once:
            return len(candidates)
        time.sleep(s.stream_check_interval_minutes * 60)


monitor_and_process_streams = monitor_and_download

if __name__ == "__main__":
    monitor_and_download(once="--once" in sys.argv)
