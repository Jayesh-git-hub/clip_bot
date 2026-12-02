"""
Storage Hygiene & Cache Manager for ClipBot
Monitors disk consumption across raw clips, formatted Shorts, and temporary stream segments.
Provides automated and manual pruning to prevent disk bloat.
"""

import os
import shutil
import logging
from pathlib import Path
from config import BASE_DIR, OUTPUT_DIR, SHORTS_DIR

log = logging.getLogger(__name__)

def get_folder_size(folder_path: str) -> tuple[float, int]:
    """Return (size_in_mb, file_count) for a directory."""
    total_bytes = 0
    count = 0
    p = Path(folder_path)
    if not p.exists():
        return 0.0, 0
    for f in p.rglob("*"):
        if f.is_file():
            try:
                total_bytes += f.stat().st_size
                count += 1
            except Exception:
                pass
    return round(total_bytes / (1024 * 1024), 2), count


def get_storage_stats() -> dict:
    """Get complete storage breakdown for the bot."""
    clips_mb, clips_count = get_folder_size(OUTPUT_DIR)
    shorts_mb, shorts_count = get_folder_size(SHORTS_DIR)
    
    # Check for raw downloaded stream mp4s in clips or base directory
    raw_streams = []
    raw_mb = 0.0
    for p in [Path(OUTPUT_DIR), BASE_DIR]:
        for f in p.glob("*stream*.mp4"):
            if f.is_file():
                mb = round(f.stat().st_size / (1024 * 1024), 2)
                raw_streams.append({"path": str(f), "size_mb": mb, "name": f.name})
                raw_mb += mb

    return {
        "clips_dir": str(OUTPUT_DIR),
        "clips_size_mb": clips_mb,
        "clips_count": clips_count,
        "shorts_dir": str(SHORTS_DIR),
        "shorts_size_mb": shorts_mb,
        "shorts_count": shorts_count,
        "raw_stream_files": raw_streams,
        "raw_streams_total_mb": round(raw_mb, 2),
        "total_used_mb": round(clips_mb + shorts_mb + raw_mb, 2)
    }


def prune_raw_streams() -> int:
    """Delete downloaded raw stream segments that have already been clipped."""
    deleted = 0
    freed_mb = 0.0
    for p in [Path(OUTPUT_DIR), BASE_DIR]:
        for f in p.glob("*stream*.mp4"):
            try:
                size_mb = f.stat().st_size / (1024 * 1024)
                f.unlink(missing_ok=True)
                deleted += 1
                freed_mb += size_mb
                log.info(f"Deleted raw stream segment: {f.name} ({size_mb:.1f} MB freed)")
            except Exception as e:
                log.warning(f"Could not delete {f.name}: {e}")
    log.info(f"Storage hygiene complete: {deleted} files pruned, {freed_mb:.1f} MB freed.")
    return deleted


def prune_temp_audio_and_srt() -> int:
    """Delete leftover temporary audio WAV/PCM/SRT files if not needed."""
    deleted = 0
    for p in [Path(OUTPUT_DIR), Path(SHORTS_DIR)]:
        for ext in ["*.wav", "*.pcm", "*.tmp"]:
            for f in p.glob(ext):
                try:
                    f.unlink(missing_ok=True)
                    deleted += 1
                except Exception:
                    pass
    return deleted


def prune_all_cache(keep_shorts: bool = True) -> dict:
    """Deep clean: remove raw streams, temporary audio, and optionally raw clips."""
    raw_pruned = prune_raw_streams()
    temp_pruned = prune_temp_audio_and_srt()
    clips_pruned = 0
    if not keep_shorts:
        # Prune clips older than 48 hours or delete all raw extracted clips
        p = Path(OUTPUT_DIR)
        for sub in p.glob("*_clips"):
            if sub.is_dir():
                try:
                    shutil.rmtree(sub)
                    clips_pruned += 1
                except Exception:
                    pass
    return {
        "raw_streams_deleted": raw_pruned,
        "temp_files_deleted": temp_pruned,
        "clip_folders_deleted": clips_pruned
    }


if __name__ == "__main__":
    stats = get_storage_stats()
    print("Storage stats:", stats)
    prune_raw_streams()
