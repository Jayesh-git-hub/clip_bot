"""
ClipBot — CLI Entry Point
Supports:
  python main.py --check
  python main.py --video path/to/video.mp4
  python main.py --stream "https://..."
  python main.py --top
  python main.py --upload-now [file]
  python main.py  (runs background worker + scheduled discovery loop)
"""

from __future__ import annotations

import subprocess
import sys
import threading
from datetime import UTC, datetime

from core import config as core_config
from core import db as core_db
from core.logging_setup import setup_logging
from core.paths import get_clips_dir, sanitize_filename

log = setup_logging("main")


def check_dependencies() -> bool:
    ok = True
    for tool in ("ffmpeg", "ffprobe", "yt-dlp"):
        try:
            r = subprocess.run([tool, "-version" if tool != "yt-dlp" else "--version"], capture_output=True)
            if r.returncode != 0:
                log.error("Missing tool: %s", tool)
                ok = False
            else:
                log.info("%s: OK", tool)
        except FileNotFoundError:
            log.error("Tool not found on PATH: %s", tool)
            ok = False

    for mod in ("faster_whisper", "PIL", "pydantic_settings", "googleapiclient"):
        try:
            __import__(mod)
            log.info("Python package %s: OK", mod)
        except ImportError:
            log.error("Missing Python package: %s", mod)
            ok = False
    return ok


def manual_process_video(video_path: str) -> None:
    import clipper

    core_db.init_db()
    shorts = clipper.process_video(video_path)
    log.info("Processed %s -> %d short(s)", video_path, len(shorts))


def process_stream_url(stream_url: str, start_seconds: int = 0, duration_minutes: int = 10) -> None:
    import clipper
    import monitor

    s = core_config.get_settings()
    core_db.init_db()
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    out_file = str(get_clips_dir() / f"{ts}_{sanitize_filename('stream', max_len=30)}.mp4")
    if monitor.download_stream_segment(
        stream_url=stream_url,
        output_path=out_file,
        duration_minutes=duration_minutes,
        start_seconds=start_seconds,
    ):
        clipper.process_video(out_file, prune_source_after=not s.retain_source_files)


def main() -> None:
    core_db.init_db()
    core_db.migrate_legacy_flat_files()

    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "--check":
            sys.exit(0 if check_dependencies() else 1)
        if arg == "--video" and len(sys.argv) > 2:
            manual_process_video(sys.argv[2])
            return
        if arg == "--stream" and len(sys.argv) > 2:
            process_stream_url(sys.argv[2])
            return
        if arg == "--top":
            import monitor

            monitor.monitor_and_download(once=True)
            return
        if arg == "--upload-now":
            import uploader

            target = sys.argv[2] if len(sys.argv) > 2 else None
            uploader.upload_now(target)
            return

    if not check_dependencies():
        sys.exit(1)

    import monitor
    import worker

    monitor_thread = threading.Thread(target=monitor.monitor_and_download, daemon=True, name="Monitor")
    monitor_thread.start()
    worker.run_forever()


if __name__ == "__main__":
    main()
