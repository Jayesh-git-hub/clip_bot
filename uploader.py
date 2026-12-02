"""
Phase 4: YouTube Uploader
Automatically uploads formatted Shorts to your YouTube channel.
Supports instant mode (uploads immediately upon clip creation) or scheduled NZ mode.
Uses YouTube Data API v3 with OAuth2 authentication.
"""

import os
import sys
import json
import time
import logging
import pickle
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import (
    YOUTUBE_CLIENT_SECRETS, YOUTUBE_CREDENTIALS_CACHE,
    TITLE_TEMPLATE, DESCRIPTION_TEMPLATE, TAGS,
    CATEGORY_ID, PRIVACY_STATUS, SHORTS_DIR,
    AFFILIATE_LINK, UPLOAD_HOUR_NZ, UPLOAD_TIMEZONE,
    MAX_UPLOADS_PER_DAY, AUTO_UPLOAD_IMMEDIATELY, BASE_DIR
)

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [UPLOADER] %(message)s",
    handlers=[
        logging.FileHandler("clipbot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

# In-memory upload queue (persisted to disk)
_upload_queue: list[str] = []
_upload_count_today = 0
_today_date = datetime.now().date()
_daily_limit_reached = False
QUEUE_FILE = str(BASE_DIR / "upload_queue.json")
_video_counter_file = str(BASE_DIR / "video_counter.txt")
UPLOADED_LOG_FILE = str(BASE_DIR / "uploaded_videos.txt")


def _get_next_video_number() -> int:
    """Get and increment the global clip number for video titles."""
    if os.path.exists(_video_counter_file):
        try:
            with open(_video_counter_file) as f:
                n = int(f.read().strip())
        except Exception:
            n = 0
    else:
        n = 0
    with open(_video_counter_file, "w") as f:
        f.write(str(n + 1))
    return n + 1


def _load_queue():
    """Load persisted upload queue from disk."""
    global _upload_queue
    if os.path.exists(QUEUE_FILE):
        try:
            with open(QUEUE_FILE, encoding="utf-8") as f:
                _upload_queue = json.load(f)
        except Exception:
            _upload_queue = []


def _save_queue():
    """Persist the upload queue to disk."""
    try:
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(_upload_queue, f, indent=2)
    except Exception as e:
        log.warning(f"Could not save upload queue: {e}")


def is_already_uploaded(video_path: str) -> bool:
    """Check if this video was already logged in uploaded_videos.txt."""
    if os.path.exists(UPLOADED_LOG_FILE):
        try:
            norm_target = os.path.normpath(video_path).lower()
            with open(UPLOADED_LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if norm_target in os.path.normpath(line).lower():
                        return True
        except Exception:
            pass
    return False


def queue_for_upload(short_path: str):
    """Add a formatted Short to the upload queue."""
    if not os.path.exists(short_path) or os.path.getsize(short_path) < 1000:
        log.warning(f"Skipping queue: invalid or empty file {short_path}")
        return

    _load_queue()
    if short_path not in _upload_queue:
        _upload_queue.append(short_path)
        _save_queue()
        log.info(f"📥 Queued for instant upload: {short_path} (queue size: {len(_upload_queue)})")


def _get_youtube_service():
    """
    Authenticate with YouTube Data API v3 using OAuth2.
    Credentials are cached in youtube_token.json.
    """
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        import google.oauth2.credentials
    except ImportError:
        raise ImportError(
            "Missing YouTube API libraries. Run:\n"
            "pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
        )

    SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
    creds = None

    if os.path.exists(YOUTUBE_CREDENTIALS_CACHE):
        with open(YOUTUBE_CREDENTIALS_CACHE, "rb") as f:
            creds = pickle.load(f)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(YOUTUBE_CLIENT_SECRETS):
                raise FileNotFoundError(
                    f"Missing {YOUTUBE_CLIENT_SECRETS}!\n"
                    "Download it from Google Cloud Console → APIs → Credentials → OAuth 2.0"
                )
            flow = InstalledAppFlow.from_client_secrets_file(YOUTUBE_CLIENT_SECRETS, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(YOUTUBE_CREDENTIALS_CACHE, "wb") as f:
            pickle.dump(creds, f)
        log.info("✅ YouTube credentials saved")

    return build("youtube", "v3", credentials=creds, static_discovery=False)


def upload_short(
    video_path: str,
    title_override: str = None,
    desc_override: str = None,
    tags_override: list[str] = None,
    force_reupload: bool = False
) -> str | None:
    """
    Upload a video as a YouTube Short immediately.
    Returns the YouTube video ID on success, None on failure.
    """
    from googleapiclient.http import MediaFileUpload

    if not os.path.exists(video_path) or os.path.getsize(video_path) < 1000:
        log.error(f"Cannot upload missing or empty file: {video_path}")
        if video_path in _upload_queue:
            _upload_queue.remove(video_path)
            _save_queue()
        return None

    if not force_reupload and is_already_uploaded(video_path):
        log.info(f"Video {video_path} is already uploaded. Skipping.")
        if video_path in _upload_queue:
            _upload_queue.remove(video_path)
            _save_queue()
        return None

    video_number = _get_next_video_number()
    title = title_override if title_override else TITLE_TEMPLATE.format(number=video_number)
    description = desc_override if desc_override else DESCRIPTION_TEMPLATE.format(
        number=video_number,
        link=AFFILIATE_LINK
    )
    tags = tags_override if tags_override else TAGS

    if "#Shorts" not in title and "#shorts" not in title:
        title = title + " #Shorts"

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": CATEGORY_ID,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": PRIVACY_STATUS,
            "selfDeclaredMadeForKids": False,
        }
    }

    log.info(f"⬆️ Uploading to YouTube: {video_path}")
    log.info(f"   Title: {title}")

    try:
        youtube = _get_youtube_service()
        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True,
            chunksize=5 * 1024 * 1024
        )

        request = youtube.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                pct = int(status.progress() * 100)
                log.info(f"   Upload progress: {pct}%")

        video_id = response["id"]
        video_url = f"https://youtube.com/shorts/{video_id}"
        log.info(f"✅ Successfully Published! {video_url}")

        # Log success to file
        try:
            with open(UPLOADED_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now().isoformat()} | {video_id} | {title} | {video_path}\n")
        except Exception:
            pass

        # Remove from queue
        _load_queue()
        if video_path in _upload_queue:
            _upload_queue.remove(video_path)
            _save_queue()

        return video_id

    except Exception as e:
        global _daily_limit_reached
        err_str = str(e)
        if "uploadLimitExceeded" in err_str:
            _daily_limit_reached = True
            log.warning("\n" + "="*65)
            log.warning("⚠️  YOUTUBE CHANNEL DAILY UPLOAD LIMIT REACHED (uploadLimitExceeded)")
            log.warning("   YouTube enforces a daily cap on how many videos a channel")
            log.warning("   can upload within a rolling 24-hour window.")
            log.warning("   💡 To increase your daily limit:")
            log.warning("      Go to YouTube Studio (studio.youtube.com) → Settings")
            log.warning("      → Channel → Feature eligibility → Enable Advanced features.")
            log.warning("   Clips remain safely queued and ready for the next 24-hour cycle.")
            log.warning("="*65 + "\n")
        else:
            log.error(f"❌ Upload failed: {e}")
        return None


def run_upload_scheduler():
    """
    Main upload worker loop.
    When AUTO_UPLOAD_IMMEDIATELY is True, processes and uploads queued Shorts
    immediately with zero delay. No NZ time barrier or 500-minute sleep!
    """
    global _upload_count_today, _today_date
    _load_queue()

    if AUTO_UPLOAD_IMMEDIATELY:
        log.info("🚀 Instant Upload Worker active: posting clips immediately upon creation (NZ schedule bypassed)")
        while True:
            _load_queue()
            # Clean out any missing or empty files
            valid_queue = [p for p in _upload_queue if os.path.exists(p) and os.path.getsize(p) > 1000]
            if len(valid_queue) != len(_upload_queue):
                _upload_queue = valid_queue
                _save_queue()

            if _upload_queue:
                if _daily_limit_reached:
                    log.info("⏸️ Upload paused due to YouTube channel 24-hr daily limit. Retrying in 30 minutes...")
                    time.sleep(1800)
                    _daily_limit_reached = False
                    continue

                video_path = _upload_queue[0]
                log.info(f"⚡ Instant upload starting: {video_path}")
                video_id = upload_short(video_path)
                if video_id:
                    _upload_count_today += 1
                    log.info(f"🎉 Posted to YouTube: https://youtube.com/shorts/{video_id}")
                else:
                    log.error(f"❌ Upload failed for {video_path}, will retry in 20s")
                    time.sleep(20)
            time.sleep(3)
        return

    # Fallback to NZ schedule only if AUTO_UPLOAD_IMMEDIATELY is explicitly False
    log.info(f"📅 Scheduled Uploader active (posting at {UPLOAD_HOUR_NZ}:00 AM NZ time)")
    nz_tz = ZoneInfo(UPLOAD_TIMEZONE)
    while True:
        now_nz = datetime.now(nz_tz)
        target_nz = now_nz.replace(hour=UPLOAD_HOUR_NZ, minute=0, second=0, microsecond=0)
        if now_nz >= target_nz:
            target_nz += timedelta(days=1)
        wait_seconds = (target_nz - now_nz).total_seconds()

        if wait_seconds <= 1800 and _upload_queue and _upload_count_today < MAX_UPLOADS_PER_DAY:
            video_path = _upload_queue.pop(0)
            _save_queue()
            upload_short(video_path)
            _upload_count_today += 1
            time.sleep(600)
        else:
            log.info(f"⏰ Next NZ upload in ~{int(wait_seconds // 60)} min | Queue: {len(_upload_queue)}")
            time.sleep(300)


def upload_now(video_path: str = None):
    """Upload immediately without waiting."""
    _load_queue()
    if video_path:
        return upload_short(video_path)
    elif _upload_queue:
        path = _upload_queue[0]
        return upload_short(path)
    else:
        log.info("Upload queue is empty")
        return None


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--now":
        file = sys.argv[2] if len(sys.argv) > 2 else None
        upload_now(file)
    else:
        run_upload_scheduler()
