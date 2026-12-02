"""Background pipeline worker: polls SQLite jobs & upload queues, runs pipeline with retries & crash recovery."""

from __future__ import annotations

import argparse
import json
import signal
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from core import config as core_config
from core import db as core_db
from core.logging_setup import setup_logging
from core.paths import get_clips_dir, sanitize_filename

log = setup_logging("worker")

_SHUTDOWN = False

STAGE_PROGRESS = {
    "queued": 0.05,
    "downloading": 0.20,
    "detecting": 0.40,
    "clipping": 0.60,
    "formatting": 0.80,
    "queueing": 0.92,
    "completed": 1.0,
    "cancelled": 0.0,
    "failed": 0.0,
}


def _handle_signal(signum: int, _frame: Any) -> None:
    global _SHUTDOWN
    log.info("Received signal %s; shutting down worker cleanly after current step.", signum)
    _SHUTDOWN = True


def _is_cancelled(job_id: int) -> bool:
    row = core_db.get_job(job_id)
    return bool(row and row["status"] == "cancelled")


def _check_not_cancelled(job_id: int) -> None:
    if _is_cancelled(job_id):
        raise InterruptedError(f"Job {job_id} was cancelled by user")


def _execute_url_or_file_job(job: dict[str, Any]) -> None:
    import clipper
    import formatter
    import monitor

    job_id = int(job["id"])
    source = job["source"]
    source_type = job["source_type"]
    params = json.loads(job.get("params_json") or "{}")
    settings = core_config.get_settings()

    target_path: str | None = None

    # 1. Acquire source media
    if source_type == "url":
        _check_not_cancelled(job_id)
        core_db.update_job_status(job_id, "running", stage="downloading")
        start_sec = int(params.get("start_sec", 0))
        duration_min = min(int(params.get("duration_min", settings.max_download_minutes)), settings.max_download_minutes)
        ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        out_file = str(get_clips_dir() / f"{ts}_{sanitize_filename(f'job_{job_id}', max_len=40)}.mp4")
        ok = monitor.download_stream_segment(
            stream_url=source,
            output_path=out_file,
            duration_minutes=duration_min,
            start_seconds=start_sec,
            is_live=bool(params.get("is_live", False)),
            max_filesize=settings.max_download_filesize,
        )
        if not ok or not Path(out_file).exists():
            raise RuntimeError(f"Download failed for {source}")
        target_path = out_file
    elif source_type in {"local_file", "existing_clip"}:
        if not Path(source).exists():
            raise FileNotFoundError(f"Source file not found: {source}")
        target_path = source
    elif source_type == "discover":
        _check_not_cancelled(job_id)
        core_db.update_job_status(job_id, "running", stage="downloading")
        candidates = monitor.find_top_gta6_videos(
            keywords_override=params.get("keywords"),
            channels_override=params.get("channels"),
        )
        if not candidates:
            log.info("Job %d discover found no eligible candidates.", job_id)
            core_db.update_job_status(job_id, "completed", stage="completed")
            return
        top = candidates[0]
        ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        safe_title = sanitize_filename(top.get("title", "stream"), max_len=40)
        out_file = str(get_clips_dir() / f"{ts}_{safe_title}.mp4")
        ok = monitor.download_stream_segment(
            stream_url=top["url"],
            output_path=out_file,
            duration_minutes=settings.max_download_minutes,
            start_seconds=int(params.get("start_sec", 0)),
            is_live=bool(top.get("is_live_now", False)),
            video_duration=int(top.get("duration", 0)),
            max_filesize=settings.max_download_filesize,
        )
        if not ok or not Path(out_file).exists():
            raise RuntimeError(f"Segment download failed for {top['url']}")
        core_db.mark_source_processed(top["id"], top.get("title", ""))
        target_path = out_file
    else:
        raise ValueError(f"Unsupported job source_type: {source_type}")

    # 2. Detect & Clip
    _check_not_cancelled(job_id)
    core_db.update_job_status(job_id, "running", stage="detecting")
    vid_dur = clipper.get_video_duration(target_path)

    layout = params.get("layout", settings.layout_mode)
    corner = params.get("corner", settings.facecam_corner)
    subtitle_style = params.get("subtitle_style", settings.active_subtitle_style)
    hook_text = params.get("hook_text")
    zoom_enabled = bool(params.get("zoom_enabled", settings.zoom_enabled))
    auto_upload = bool(params.get("auto_upload", settings.auto_upload_immediately))
    clip_duration = int(params.get("clip_duration", settings.clip_duration_seconds))

    short_paths: list[str] = []
    if vid_dur <= max(settings.max_clip_duration_seconds, 75):
        _check_not_cancelled(job_id)
        core_db.update_job_status(job_id, "running", stage="formatting")
        short_path = formatter.format_as_short(
            target_path,
            layout_override=layout,
            corner_override=corner,
            subtitle_style_override=subtitle_style,
            hook_override=hook_text,
            zoom_enabled=zoom_enabled,
            auto_upload=False,
            job_id=job_id,
        )
        if short_path:
            short_paths.append(short_path)
    else:
        _check_not_cancelled(job_id)
        core_db.update_job_status(job_id, "running", stage="clipping")
        extracted = clipper.process_video(
            target_path,
            layout_override=layout,
            corner_override=corner,
            subtitle_style_override=subtitle_style,
            hook_override=hook_text,
            zoom_enabled=zoom_enabled,
            auto_upload=False,
            prune_source_after=False,
            clip_duration=clip_duration,
            job_id=job_id,
            cancel_check=lambda: _is_cancelled(job_id),
        )
        short_paths.extend(extracted)

    # Delete downloaded temporary source file when retention is off
    if (
        source_type in {"url", "discover"}
        and not settings.retain_source_files
        and target_path
        and Path(target_path).exists()
    ):
        try:
            Path(target_path).unlink()
            log.info("Pruned temporary downloaded source file: %s", target_path)
        except OSError as exc:
            log.warning("Could not prune source %s: %s", target_path, exc)

    # 3. Queue uploads (private by default, opt-in)
    _check_not_cancelled(job_id)
    core_db.update_job_status(job_id, "running", stage="queueing")
    if auto_upload:
        import uploader

        for sp in short_paths:
            uploader.queue_for_upload(sp)

    core_db.update_job_status(job_id, "completed", stage="completed", error=None)
    log.info("Job %d completed (%d short(s) produced).", job_id, len(short_paths))


def process_one_job() -> bool:
    """Claim and run a single pending/retryable job. Returns True if a job was processed."""
    job = core_db.claim_next_job()
    if not job:
        return False

    job_id = int(job["id"])
    attempts = int(job["attempts"])
    max_attempts = int(job["max_attempts"])
    log.info("Processing job %d (type=%s, attempt=%d/%d)", job_id, job["source_type"], attempts + 1, max_attempts)

    try:
        _execute_url_or_file_job(job)
    except InterruptedError:
        core_db.update_job_status(job_id, "cancelled", stage="cancelled", error="Cancelled by user")
        log.info("Job %d marked cancelled.", job_id)
    except Exception as exc:
        new_attempts = attempts + 1
        err_msg = str(exc)
        log.exception("Job %d failed on attempt %d/%d: %s", job_id, new_attempts, max_attempts, err_msg)
        if new_attempts < max_attempts:
            delay_sec = (2 ** new_attempts) * 5
            retry_at = (datetime.now(UTC) + timedelta(seconds=delay_sec)).isoformat()
            core_db.update_job_status(
                job_id,
                "retry_wait",
                error=err_msg,
                attempts=new_attempts,
                next_retry_at=retry_at,
            )
        else:
            core_db.update_job_status(
                job_id,
                "failed",
                stage="failed",
                error=err_msg,
                attempts=new_attempts,
            )
    return True


def process_one_upload() -> bool:
    """Process one queued upload if YouTube quota permits. Returns True if attempted."""
    import uploader

    queued = core_db.get_next_queued_upload()
    if not queued:
        return False

    settings = core_config.get_settings()
    if not core_db.can_consume_quota(cost=settings.upload_quota_cost, daily_quota_units=settings.daily_quota_units):
        log.warning("Daily YouTube quota exhausted; leaving upload id=%s queued until PT reset.", queued["id"])
        return False

    uploader.upload_short(
        queued["clip_path"],
        title_override=queued.get("title"),
        privacy_override=queued.get("privacy"),
        upload_id=int(queued["id"]),
    )
    return True


def run_once() -> dict[str, bool]:
    """Run one worker cycle (recover crashed jobs, execute 1 job + 1 upload)."""
    core_db.init_db()
    core_db.migrate_legacy_flat_files()
    recovered = core_db.recover_interrupted_jobs()
    if recovered:
        log.info("Recovered %d interrupted job(s) back to pending.", recovered)

    did_job = process_one_job()
    did_upload = process_one_upload()
    return {"job_processed": did_job, "upload_processed": did_upload}


def run_forever(poll_interval: float = 2.0) -> None:
    """Main worker loop until SIGINT/SIGTERM."""
    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    core_db.init_db()
    core_db.migrate_legacy_flat_files()
    recovered = core_db.recover_interrupted_jobs()
    if recovered:
        log.info("Startup crash recovery: reset %d interrupted job(s) to pending.", recovered)

    log.info("ClipBot background worker started (poll_interval=%.1fs).", poll_interval)
    while not _SHUTDOWN:
        try:
            did_job = process_one_job()
            did_upload = process_one_upload()
            if not did_job and not did_upload:
                time.sleep(poll_interval)
        except Exception as exc:
            log.exception("Unhandled error in worker loop: %s", exc)
            time.sleep(poll_interval)
    log.info("ClipBot background worker stopped cleanly.")


def main() -> None:
    parser = argparse.ArgumentParser(description="ClipBot background pipeline & upload worker")
    parser.add_argument("--once", action="store_true", help="Process at most one job and one upload, then exit")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds")
    args = parser.parse_args()

    if args.once:
        run_once()
    else:
        run_forever(poll_interval=args.interval)


if __name__ == "__main__":
    main()
