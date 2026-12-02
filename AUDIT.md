# ClipBot (`gta6-clipbot`) — Engineering & Security Audit

Audit performed across every module in `gta6-clipbot` prior to production hardening.

---

## 1. Security, Privacy & Compliance Defects

1. **Unrestricted third-party scraping by default (`monitor.py:18, 70-154`, `config.py:13-103`)**
   - `find_top_gta6_videos()` queries YouTube search (`ytsearch4:<keyword>`) across third-party creators without any `source_policy` gate, ownership verification, or license/attribution check.
   - `STREAM_SOURCES` is imported at `monitor.py:18` and never referenced in `find_top_gta6_videos()`.
2. **Public auto-publishing without human approval (`config.py:126, 182`, `formatter.py:368-378`)**
   - `PRIVACY_STATUS = "public"` and `AUTO_UPLOAD_IMMEDIATELY = True` publish clips publicly right after rendering without an explicit `approve & publish` review step.
3. **Insecure `pickle` serialization for OAuth credentials (`uploader.py:134-152`, `auth_youtube.py:25-26`, `app_ui.py:300-302`)**
   - `youtube_token.json` stores Python `pickle` binary data instead of JSON (`Credentials.to_json()`), exposing arbitrary-code-execution risk on load and mismatching its `.json` filename.
4. **Unsafe uploaded file & title path handling (`app_ui.py:562`, `monitor.py:264`)**
   - `app_ui.py:562` writes `uploaded_file.name` directly into `clips/` without basename extraction, extension enforcement, size limits, or traversal sanitization.
5. **No secrets/runtime `.gitignore` at repo root (`gta6-clipbot/`)**
   - `client_secrets.json`, `youtube_token.json`, `clipbot.log`, `clips/`, and `shorts/` sit alongside source code with no `.gitignore`.

---

## 2. Architecture, State & Concurrency Defects

6. **Settings changes do not hot-reload (`config.py:106-114, 160-172`, `app_ui.py:763-777`)**
   - Modules bind constants at import time (`from config import ...` in `monitor.py:17-20`, `clipper.py:14-17`, `formatter.py:19-24`, `uploader.py:18-24`). Writing `settings_override.json` + calling `st.rerun()` leaves stale values active until process restart.
   - `t_temp`, `d_temp`, `t_tags` (`app_ui.py:759-761`) and `channels_text`, `keywords_text` (`app_ui.py:616-627`) are never persisted.
7. **Synchronous long-running pipeline blocks Streamlit UI (`app_ui.py:530-651`)**
   - Clicking `process & publish` or `scan streams now` blocks the UI request thread for minutes across download, Whisper, FFmpeg, and upload. Crash/refresh loses job state; `uploader.run_upload_scheduler()` is never started in UI mode.
8. **Flat-file state with race conditions (`monitor.py:46`, `uploader.py:48-50`)**
   - `processed_streams.txt`, `uploaded_videos.txt`, `upload_queue.json`, and `video_counter.txt` lack atomic transactions or locking between UI, monitor, and uploader threads.
9. **Working-directory-dependent relative paths (`monitor.py:33, 46`, `clipper.py:24`, `formatter.py:31`, `uploader.py:38`, `main.py:29`)**
   - `logging.FileHandler("clipbot.log")` and `PROCESSED_FILE = "processed_streams.txt"` resolve relative to CWD instead of `BASE_DIR`, creating split logs/state when invoked from another directory.

---

## 3. Functional & Media Pipeline Bugs

10. **UI Monitor inputs ignored & duplicate discovery call (`app_ui.py:616-645`)**
    - `channels_text` and `keywords_text` are not passed to `monitor.py`; `find_top_gta6_videos()` runs twice on a single click (`app_ui.py:636` and inside `monitor_and_download` at line `642`).
11. **Studio URL path downloads full multi-hour VODs (`app_ui.py:541-558`)**
    - Uses `yt_dlp.YoutubeDL` directly without `--download-sections` / `download_ranges`, `--max-filesize`, or start/duration controls; `prune_source_after=False` (`app_ui.py:595`) retains raw sources indefinitely.
12. **`enable_zoom` ignored on videos > 75s (`app_ui.py:504, 588-596`, `clipper.py:208-216`)**
    - `clipper.process_video()` has no `zoom_enabled` parameter, so unchecking zoom in the Studio UI only applies to clips `<= 75.0s`.
13. **Inconsistent minimum duration thresholds (`app_ui.py:574` vs `clipper.py:241`)**
    - Studio checks `<= 75.0s` while `process_video` checks `< CLIP_DURATION_SECONDS + 10` (`65s`), leaving a dead zone between `65s` and `75s` (or rejecting valid short clips in CLI mode).
14. **Whisper reloaded per clip without word timestamps (`formatter.py:37-70, 105-145`)**
    - Uses `openai-whisper` (`whisper.load_model("base")` inside every `transcribe_audio()` call) with `word_timestamps=False`, emitting coarse SRT instead of ASS word-level highlights.
15. **Broken `zoompan` assumption for non-16:9 aspect ratios (`formatter.py:218`)**
    - Hardcodes `s=1080x608` in `zoompan`, distorting 4:3, 21:9, and 9:16 sources.
16. **Emoji & system-font dependency in FFmpeg `drawtext` (`formatter.py:79-98, 232`)**
    - Passes emojis (`💀`, `🔥`, etc.) to `drawtext` using `font='Arial'`, causing missing-glyph boxes (`□`) on Windows and missing-font failures inside minimal Linux/Docker images.
17. **Highlight detection ignores speech/context (`clipper.py:59-177`)**
    - Relies purely on 1s RMS volume spikes without speech density, keyword/excitement scoring, or sentence-boundary snapping.
18. **Quota & upload reliability gaps (`uploader.py:212-308`, `app_ui.py:366-368, 707-713`)**
    - Tracks clip count (`MAX_UPLOADS_PER_DAY = 10`) instead of YouTube Data API quota units (`1,600` units per `videos.insert` against `10,000` units/day = 6 uploads max) and never enforces it in `AUTO_UPLOAD_IMMEDIATELY = True` mode.
    - `_daily_limit_reached` is memory-only and ignores midnight Pacific Time reset; no exponential backoff on HTTP 5xx; `force_reupload=True` is forced on Library clicks.
19. **Undefined CSS variable in UI (`app_ui.py:252`)**
    - References `var(--color-surface-elevated)` which is not defined in `:root`.
20. **Unpinned dependencies & headless Docker auth gap (`requirements.txt:1-6`, `auth_youtube.py:23`)**
    - `requirements.txt` omits `streamlit`, `pydantic-settings`, `faster-whisper`, and `pillow` and has zero version pins; `run_local_server()` cannot run interactively inside Docker without host/console support.
