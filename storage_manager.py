"""
Storage Hygiene & Cache Manager anchored to core.paths.
Monitors disk usage across data/clips and data/shorts and prunes temporary source files.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from core.logging_setup import setup_logging
from core.paths import BASE_DIR, get_clips_dir, get_shorts_dir

log = setup_logging("storage")


def get_folder_size(folder_path: str | Path) -> tuple[float, int]:
    """Return (size_in_mb, file_count) recursively for a directory."""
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
            except OSError:
                pass
    return round(total_bytes / (1024 * 1024), 2), count


def get_storage_stats() -> dict:
    """Return storage breakdown across clips, shorts, and downloaded source segments."""
    clips_dir = get_clips_dir()
    shorts_dir = get_shorts_dir()
    clips_mb, clips_count = get_folder_size(clips_dir)
    shorts_mb, shorts_count = get_folder_size(shorts_dir)

    raw_streams = []
    raw_mb = 0.0
    for folder in {clips_dir, BASE_DIR}:
        for pattern in ("*stream*.mp4", "job_*.mp4"):
            for f in folder.glob(pattern):
                if f.is_file():
                    mb = round(f.stat().st_size / (1024 * 1024), 2)
                    raw_streams.append({"path": str(f), "size_mb": mb, "name": f.name})
                    raw_mb += mb

    return {
        "clips_dir": str(clips_dir),
        "clips_size_mb": clips_mb,
        "clips_count": clips_count,
        "shorts_dir": str(shorts_dir),
        "shorts_size_mb": shorts_mb,
        "shorts_count": shorts_count,
        "raw_stream_files": raw_streams,
        "raw_streams_total_mb": round(raw_mb, 2),
        "total_used_mb": round(clips_mb + shorts_mb, 2),
    }


def prune_raw_streams() -> int:
    """Delete downloaded temporary stream/job source MP4s."""
    deleted = 0
    freed_mb = 0.0
    clips_dir = get_clips_dir()
    for folder in {clips_dir, BASE_DIR}:
        for pattern in ("*stream*.mp4", "*_job_*.mp4", "job_*.mp4"):
            for f in folder.glob(pattern):
                if f.is_file():
                    try:
                        mb = f.stat().st_size / (1024 * 1024)
                        f.unlink(missing_ok=True)
                        deleted += 1
                        freed_mb += mb
                    except OSError as exc:
                        log.warning("Could not delete %s: %s", f, exc)
    log.info("Pruned %d raw source file(s), freed %.1f MB.", deleted, freed_mb)
    return deleted


def prune_temp_audio_and_srt() -> int:
    """Delete leftover temporary WAV/PCM/TMP/PNG artifacts."""
    deleted = 0
    for folder in (get_clips_dir(), get_shorts_dir()):
        for ext in ("*.wav", "*.pcm", "*.tmp", "*_hook.png", "*_wm.png"):
            for f in folder.glob(ext):
                try:
                    f.unlink(missing_ok=True)
                    deleted += 1
                except OSError:
                    pass
    return deleted


def prune_all_cache(keep_shorts: bool = True) -> dict[str, int]:
    """Deep clean temporary stream segments, temp audio/PNGs, and optionally raw clip folders."""
    raw_pruned = prune_raw_streams()
    temp_pruned = prune_temp_audio_and_srt()
    clips_pruned = 0
    if not keep_shorts:
        for sub in get_clips_dir().glob("*_clips"):
            if sub.is_dir():
                try:
                    shutil.rmtree(sub)
                    clips_pruned += 1
                except OSError:
                    pass
    return {
        "raw_streams_deleted": raw_pruned,
        "temp_files_deleted": temp_pruned,
        "clip_folders_deleted": clips_pruned,
    }


if __name__ == "__main__":
    print(get_storage_stats())
    prune_raw_streams()
