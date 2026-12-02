"""
Phase 4: YouTube Resumable Uploader
Zero pickle usage (JSON credentials via google-auth), single SQLite quota ledger
enforcing 1,600 units per videos.insert against daily_quota_units (midnight PT reset),
and exponential backoff retry on HTTP 5xx transient failures.
"""

from __future__ import annotations

import contextlib
import os
import sys
import time
from pathlib import Path
from typing import Any

from core import config as core_config
from core import db as core_db
from core.logging_setup import setup_logging
from core.paths import get_client_secrets_path, get_youtube_token_path

log = setup_logging("uploader")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
RETRYABLE_HTTP_STATUSES = {500, 502, 503, 504}


def _save_json_credentials(creds: Any, token_path: Path) -> None:
    try:
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")
        with contextlib.suppress(OSError):
            os.chmod(token_path, 0o600)
    except OSError as exc:
        log.warning("Could not persist refreshed OAuth token to %s (read-only mount?): %s", token_path, exc)


def load_oauth_credentials(token_path: Path | None = None):
    """Load OAuth credentials safely from JSON (never pickle), refreshing if expired."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    path = token_path or get_youtube_token_path()
    if not path.exists():
        return None

    raw = path.read_bytes()
    # Detect legacy pickle header (0x80) or invalid JSON
    if raw[:1] == b"\x80" or not raw.lstrip().startswith(b"{"):
        raise ValueError(
            f"Legacy binary/pickle token detected at {path}. "
            "For security, pickle tokens are disabled. Run `python auth_youtube.py` to generate a JSON token."
        )

    creds = Credentials.from_authorized_user_file(str(path), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_json_credentials(creds, path)
    return creds


def _get_youtube_service():
    """Authenticate and build YouTube Data API v3 client using JSON OAuth2 credentials."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    token_path = get_youtube_token_path()
    secrets_path = get_client_secrets_path()

    creds = load_oauth_credentials(token_path)
    if not creds or not creds.valid:
        if not secrets_path.exists():
            raise FileNotFoundError(
                f"Missing {secrets_path}. Download OAuth 2.0 Desktop credentials from Google Cloud Console."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
        creds = flow.run_local_server(port=0)
        _save_json_credentials(creds, token_path)
        log.info("Saved OAuth2 JSON credentials to %s", token_path)

    return build("youtube", "v3", credentials=creds, static_discovery=False)


def queue_for_upload(short_path: str, title: str | None = None, privacy: str | None = None) -> int | None:
    """Register clip and queue upload in SQLite."""
    p = Path(short_path)
    if not p.exists() or p.stat().st_size < 1000:
        log.warning("Skipping queue: invalid or empty file %s", short_path)
        return None
    s = core_config.get_settings()
    clip_id = core_db.record_clip(str(p))
    return core_db.queue_upload(clip_id, title=title, privacy=privacy or s.privacy_status)


def _ensure_shorts_tag(text: str, max_len: int) -> str:
    if "#shorts" not in text.lower():
        suffix = " #Shorts"
        if len(text) + len(suffix) <= max_len:
            return text + suffix
        return text[: max_len - len(suffix)] + suffix
    return text[:max_len]


def _execute_resumable_upload(request: Any, max_retries: int = 4) -> dict[str, Any]:
    """Execute MediaFileUpload chunks with exponential backoff on HTTP 5xx errors."""
    from googleapiclient.errors import HttpError

    response = None
    attempt = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                log.info("Upload progress: %d%%", int(status.progress() * 100))
            attempt = 0
        except HttpError as exc:
            status_code = getattr(exc.resp, "status", None)
            if status_code in RETRYABLE_HTTP_STATUSES and attempt < max_retries:
                attempt += 1
                wait_s = 2 ** attempt
                log.warning("Transient YouTube API %s; retrying in %ds (attempt %d/%d)...", status_code, wait_s, attempt, max_retries)
                time.sleep(wait_s)
                continue
            raise
    return response


def upload_short(
    video_path: str,
    title_override: str | None = None,
    desc_override: str | None = None,
    tags_override: list[str] | None = None,
    privacy_override: str | None = None,
    confirm_reupload: bool = False,
    upload_id: int | None = None,
    youtube_service: Any = None,
) -> str | None:
    """Upload a formatted Short to YouTube enforcing the SQLite quota ledger."""
    from googleapiclient.http import MediaFileUpload

    s = core_config.get_settings()
    core_db.init_db()

    p = Path(video_path)
    if not p.exists() or p.stat().st_size < 1000:
        log.error("Cannot upload missing or empty file: %s", video_path)
        if upload_id is not None:
            core_db.mark_upload_result(upload_id, "failed", error="Missing or empty file")
        return None

    if not confirm_reupload and core_db.is_clip_uploaded(str(p)):
        log.info("Clip %s already uploaded; pass confirm_reupload=True to re-upload.", video_path)
        if upload_id is not None:
            core_db.mark_upload_result(upload_id, "skipped", error="Already uploaded")
        return None

    if not core_db.can_consume_quota(cost=s.upload_quota_cost, daily_quota_units=s.daily_quota_units):
        log.warning(
            "YouTube daily quota exhausted (%d units/day, %d units/upload). Deferring upload until PT reset.",
            s.daily_quota_units,
            s.upload_quota_cost,
        )
        return None

    clip_id = core_db.record_clip(str(p))
    if upload_id is None:
        upload_id = core_db.queue_upload(clip_id, title=title_override, privacy=privacy_override or s.privacy_status)

    num = core_db.next_video_number()
    raw_title = title_override or s.title_template.format(number=num)
    title = _ensure_shorts_tag(raw_title, 100)

    attribution_line = (
        f"Attribution: {s.license_attribution}"
        if s.source_policy == "licensed" and s.license_attribution.strip()
        else ""
    )
    if desc_override is not None:
        raw_desc = desc_override
    else:
        try:
            raw_desc = s.description_template.format(
                number=num,
                link=s.affiliate_link,
                attribution=attribution_line,
            )
        except KeyError:
            raw_desc = s.description_template.replace("{number}", str(num)).replace("{link}", s.affiliate_link)
            if attribution_line:
                raw_desc = f"{raw_desc}\n{attribution_line}"
    description = _ensure_shorts_tag(raw_desc.strip(), 5000)

    privacy = (privacy_override or s.privacy_status).lower()
    if privacy not in {"private", "unlisted", "public"}:
        privacy = "private"

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags_override or s.default_tags,
            "categoryId": s.category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    log.info("Uploading %s (privacy=%s, title=%s)", video_path, privacy, title)
    try:
        service = youtube_service or _get_youtube_service()
        media = MediaFileUpload(str(p), mimetype="video/mp4", resumable=True, chunksize=5 * 1024 * 1024)
        request = service.videos().insert(part=",".join(body.keys()), body=body, media_body=media)
        response = _execute_resumable_upload(request)
        video_id = str(response["id"])

        core_db.record_quota_usage(units=s.upload_quota_cost, mark_limit_reached=False)
        core_db.mark_upload_result(upload_id, "uploaded", youtube_id=video_id, title=title, privacy=privacy)
        log.info("Upload succeeded: https://youtube.com/shorts/%s (%s)", video_id, privacy)
        return video_id
    except Exception as exc:
        err_str = str(exc)
        if "uploadLimitExceeded" in err_str:
            core_db.record_quota_usage(units=0, mark_limit_reached=True)
            core_db.mark_upload_result(upload_id, "queued", error="uploadLimitExceeded (waiting PT reset)")
            log.warning("YouTube uploadLimitExceeded reached; keeping upload queued in SQLite.")
        else:
            core_db.mark_upload_result(upload_id, "failed", error=err_str)
            log.error("Upload failed: %s", err_str)
        return None


def upload_now(video_path: str | None = None, confirm_reupload: bool = False) -> str | None:
    """Upload specified Short or next queued item synchronously."""
    if video_path:
        return upload_short(video_path, confirm_reupload=confirm_reupload)
    queued = core_db.get_next_queued_upload()
    if not queued:
        log.info("Upload queue is empty.")
        return None
    return upload_short(
        queued["clip_path"],
        title_override=queued.get("title"),
        privacy_override=queued.get("privacy"),
        upload_id=int(queued["id"]),
        confirm_reupload=confirm_reupload,
    )


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--now":
        target = sys.argv[2] if len(sys.argv) > 2 else None
        upload_now(target)
