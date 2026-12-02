"""
Phase 1: Stream & Video Monitor / Downloader
Finds top-viewed English GTA 6 streams and gameplay videos by famous creators,
sorts strictly by view count, and downloads high-quality segments for clipping.
"""

import os
import subprocess
import json
import time
import logging
import sys
from datetime import datetime
from pathlib import Path
import yt_dlp

from config import (
    SEARCH_KEYWORDS, STREAM_SOURCES, CLIPS_PER_STREAM,
    OUTPUT_DIR, STREAM_CHECK_INTERVAL_MINUTES,
    SOURCE_POLICY, LICENSE_PERMISSION_GRANTED, LICENSE_ATTRIBUTION, OWN_CHANNEL_URLS
)

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [MONITOR] %(message)s",
    handlers=[
        logging.FileHandler("clipbot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger(__name__)

class QuietLogger:
    def debug(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass

Path(OUTPUT_DIR).mkdir(exist_ok=True)

PROCESSED_FILE = "processed_streams.txt"
NON_ENGLISH_CREATORS = ["carryislive", "carryminati", "technogamerz", "totalgaming", "hindustangamer", "mythpat"]


def get_processed_streams() -> set[str]:
    """Load previously processed video/stream IDs."""
    if os.path.exists(PROCESSED_FILE):
        try:
            with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
                return set(line.strip() for line in f if line.strip())
        except Exception:
            pass
    return set()


def mark_stream_processed(vid_id: str):
    """Mark a video/stream ID as processed so it won't be repeated."""
    try:
        with open(PROCESSED_FILE, "a", encoding="utf-8") as f:
            f.write(f"{vid_id}\n")
    except Exception as e:
        log.warning(f"Could not save processed stream ID: {e}")


def check_source_policy_allowed(
    source_policy: str | None = None,
    licensed_ok: bool | None = None,
    attribution: str | None = None,
) -> tuple[bool, str]:
    """Enforce Phase 0 compliance guard before any remote stream discovery."""
    policy = (source_policy or SOURCE_POLICY).strip().lower()
    ok = LICENSE_PERMISSION_GRANTED if licensed_ok is None else licensed_ok
    attr = (LICENSE_ATTRIBUTION if attribution is None else attribution).strip()

    if policy == "local_upload":
        return False, "Remote discovery is blocked under source_policy='local_upload'."
    if policy == "own":
        if not OWN_CHANNEL_URLS:
            return False, (
                "Auto-discovery of third-party creators is blocked under source_policy='own'. "
                "Add your own channel URLs or switch to 'licensed' with explicit permission & attribution."
            )
        return True, "own"
    if policy == "licensed":
        if not ok or not attr:
            return False, (
                "source_policy='licensed' requires explicit permission confirmation AND attribution text."
            )
        return True, "licensed"
    return False, f"Unknown source_policy: {policy}"


def find_top_gta6_videos() -> list[dict]:
    """
    Search YouTube for candidate videos respecting source_policy.
    Blocks arbitrary third-party keyword discovery unless explicitly licensed.
    """
    allowed, reason = check_source_policy_allowed()
    if not allowed:
        log.warning(f"Compliance guard blocked discovery: {reason}")
        return []
    if SOURCE_POLICY == "own":
        log.info("source_policy='own': third-party keyword search is disabled; configure own channel feeds.")
        return []
    processed = get_processed_streams()
    candidates = []

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "playlistend": 4,
        "logger": QuietLogger(),
        "skip_download": True,
        "ignoreerrors": True,
        "extractor_args": {"youtube": {"player_client": ["android", "web"]}}
    }

    log.info("🔍 Rapidly searching famous creators for top-watched GTA 6 gameplay...")

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for keyword in SEARCH_KEYWORDS:
            search_url = f"ytsearch4:{keyword}"
            try:
                result = ydl.extract_info(search_url, download=False)
                if result and "entries" in result:
                    for entry in result["entries"]:
                        if not entry:
                            continue
                        vid_id = entry.get("id")
                        if not vid_id or vid_id in processed:
                            continue

                        duration = entry.get("duration") or 0
                        is_live = entry.get("is_live", False) or entry.get("live_status") == "is_live"

                        # Filter: must be at least 5 minutes (or live)
                        if not is_live and duration < 300:
                            continue

                        title = entry.get("title", "")
                        channel = entry.get("uploader") or entry.get("channel", "Unknown")

                        # English creators preferred
                        ch_low = channel.lower()
                        title_low = title.lower()
                        if any(non_en in ch_low or non_en in title_low for non_en in NON_ENGLISH_CREATORS):
                            continue

                        views = entry.get("view_count") or 0

                        candidates.append({
                            "url": f"https://youtube.com/watch?v={vid_id}",
                            "title": title,
                            "channel": channel,
                            "id": vid_id,
                            "is_live_now": is_live,
                            "view_count": views,
                            "duration": duration,
                        })
            except Exception as e:
                log.warning(f"Search query failed for '{keyword}': {e}")

    # Deduplicate by video ID
    seen = set()
    unique = []
    for c in candidates:
        if c["id"] not in seen:
            seen.add(c["id"])
            unique.append(c)

    # Sort strictly by view count descending
    unique.sort(key=lambda x: x.get("view_count", 0), reverse=True)

    if unique:
        log.info(f"🏆 Found {len(unique)} candidate videos/streams. Top candidates:")
        for idx, u in enumerate(unique[:5], 1):
            views = u.get("view_count", 0)
            dur_m = u.get("duration", 0) // 60
            log.info(f"   #{idx}: {views:,} views | {dur_m}m | {u['channel']} | {u['title']}")
    else:
        log.info("No new candidate videos found.")

    return unique


# Alias for backward compatibility
find_live_gta6_streams = find_top_gta6_videos


def download_stream_segment(
    stream_url: str,
    output_path: str,
    duration_minutes: int = 10,
    is_live: bool = False,
    video_duration: int = 0
) -> bool:
    """
    Download a segment of a live stream or video using yt-dlp.
    For recorded streams / long videos, skips initial countdowns by starting 3 minutes in.
    Uses Android/Web player client args to guarantee fast unthrottled downloads.
    """
    log.info(f"📥 Downloading {duration_minutes} min from: {stream_url} (is_live={is_live})")

    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--extractor-args", "youtube:player_client=android,web",
        "--format", "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
        "--merge-output-format", "mp4",
        "--output", output_path,
    ]

    if is_live:
        cmd.extend([
            "--downloader", "ffmpeg",
            "--downloader-args", f"ffmpeg:-t {duration_minutes * 60}",
        ])
    else:
        # If video is > 30 mins, start 3 mins in to bypass "Stream Starting Soon" screens
        start_sec = 180 if video_duration > 1800 else 60
        end_sec = start_sec + (duration_minutes * 60)
        cmd.extend([
            "--download-sections", f"*{start_sec}-{end_sec}",
        ])

    cmd.append(stream_url)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=duration_minutes * 90)
        if result.returncode == 0 and os.path.exists(output_path):
            size_mb = os.path.getsize(output_path) / (1024 * 1024)
            log.info(f"✅ Downloaded {size_mb:.1f} MB → {output_path}")
            return True
        else:
            log.warning("Primary download failed. Attempting 720p fallback...")
            cmd_fallback = [
                "yt-dlp",
                "--no-playlist",
                "--extractor-args", "youtube:player_client=android,web",
                "--format", "bestvideo[height<=720]+bestaudio/best[height<=720]",
                "--merge-output-format", "mp4",
                "--output", output_path,
            ]
            if is_live:
                cmd_fallback.extend([
                    "--downloader", "ffmpeg",
                    "--downloader-args", f"ffmpeg:-t {duration_minutes * 60}",
                ])
            else:
                start_sec = 180 if video_duration > 1800 else 60
                end_sec = start_sec + (duration_minutes * 60)
                cmd_fallback.extend(["--download-sections", f"*{start_sec}-{end_sec}"])

            cmd_fallback.append(stream_url)
            res2 = subprocess.run(cmd_fallback, capture_output=True, text=True, timeout=duration_minutes * 90)
            if res2.returncode == 0 and os.path.exists(output_path):
                size_mb = os.path.getsize(output_path) / (1024 * 1024)
                log.info(f"✅ Downloaded {size_mb:.1f} MB (fallback) → {output_path}")
                return True

            log.error(f"Download failed: {result.stderr[-300:]}")
            return False
    except subprocess.TimeoutExpired:
        log.info(f"Download time limit reached → checking {output_path}")
        return os.path.exists(output_path)
    except Exception as e:
        log.error(f"Download error: {e}")
        return False


def monitor_and_download(once: bool = False):
    """
    Main loop: finds top viewed GTA 6 English gameplay/streams and downloads segments.
    Picks the #1 highest-viewed video immediately without surfing.
    """
    log.info("🎮 GTA 6 ClipBot Monitor started!")
    log.info("🎯 Selecting top-viewed English creator content...")

    while True:
        videos = find_top_gta6_videos()

        if not videos:
            log.info("No new GTA 6 videos found. Retrying in next cycle...")
        else:
            # Pick the #1 highest-viewed video immediately — zero surfing delay
            top_video = videos[0]
            log.info(
                f"🔥 SELECTED TOP-VIEWED VIDEO: '{top_video['title']}' by {top_video['channel']} "
                f"({top_video['view_count']:,} views)"
            )

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_title = "".join(c for c in top_video["title"] if c.isalnum() or c in " -_")[:50]
            output_file = os.path.join(OUTPUT_DIR, f"{timestamp}_{safe_title}.mp4")

            success = download_stream_segment(
                top_video["url"],
                output_file,
                duration_minutes=10,
                is_live=top_video.get("is_live_now", False),
                video_duration=top_video.get("duration", 0)
            )

            if success:
                mark_stream_processed(top_video["id"])
                log.info(f"✅ Download complete. Triggering highlight clipper: {output_file}")
                _trigger_clipper(output_file, sync=once)

        if once:
            log.info("Run-once completed.")
            break

        log.info(f"Next check in {STREAM_CHECK_INTERVAL_MINUTES} minutes...")
        time.sleep(STREAM_CHECK_INTERVAL_MINUTES * 60)


def _trigger_clipper(video_path: str, sync: bool = False):
    """Trigger the clip extractor on a downloaded video."""
    import clipper
    if sync:
        log.info(f"🎬 Processing video synchronously: {video_path}")
        clipper.process_video(video_path)
    else:
        import threading
        thread = threading.Thread(target=clipper.process_video, args=(video_path,), daemon=True)
        thread.start()
        log.info(f"🎬 Clipper started in background for: {video_path}")


# Alias for backward compatibility
monitor_and_process_streams = monitor_and_download

if __name__ == "__main__":
    run_once = "--once" in sys.argv
    monitor_and_download(once=run_once)
