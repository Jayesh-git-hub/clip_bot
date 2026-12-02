# Changelog — ClipBot (`gta6-clipbot`)

## [2.0.0] - 2026-12-03

### Phase 0 — Audit & Safety
- Added `AUDIT.md` cataloging 20 concrete code defects with `file:line` citations.
- Added `source_policy` compliance guard (`own`, `licensed`, `local_upload`) blocking arbitrary third-party scraping by default and requiring explicit permission + attribution for licensed content.
- Added on-screen copyright, reused-content, and yt-dlp Terms of Service notice in UI.
- Switched default upload privacy from `public` to `private` and changed auto-upload to opt-in (`False`) with a manual `approve & queue` flow.
- Added root `.gitignore` protecting `client_secrets.json`, `secrets/`, `youtube_token.json`, `.env`, and runtime `data/`.

### Phase 1 — Core Architecture
- Created `core/` package (`paths.py`, `config.py`, `db.py`, `logging_setup.py`) using `pydantic-settings` and absolute `BASE_DIR`.
- Implemented mtime-invalidated `get_settings()` and `save_settings()` for zero-restart hot reload of all templates, niche presets, branding, keywords, channel URLs, and policies.
- Replaced flat files (`processed_streams.txt`, `uploaded_videos.txt`, `upload_queue.json`, `video_counter.txt`, `settings_override.json`) with SQLite WAL tables (`jobs`, `clips`, `uploads`, `quota_ledger`, `settings`, `processed_sources`) and a one-time idempotent migrator.
- Added single rotating log file in `BASE_DIR/data/logs/clipbot.log` and strict filename/path sanitization (`sanitize_filename`, `safe_join`).

### Phase 2 — Worker & UI Decoupling
- Added `worker.py` to execute pipeline jobs (`downloading -> detecting -> clipping -> formatting -> queueing -> completed`) asynchronously with retry backoff, crash recovery (`recover_interrupted_jobs`), cancellation checks, and upload queue/quota enforcement.
- Refactored `app_ui.py` to strictly insert jobs and read live status, progress bars, cancel/retry controls, and log tails without blocking the Streamlit thread.

### Phase 3 — Pipeline, Media, Auth & Upload Fixes
- Wired UI keywords and channel URLs into `monitor.py` with `yt-dlp` flat-playlist scanning across `/streams` and `/videos` and single-pass discovery reuse.
- Unified all downloads through `download_stream_segment()` with `--download-sections`, `--force-keyframes-at-cuts`, `--max-filesize`, max duration slice cap (default 10m), and post-clip source pruning.
- Forwarded `zoom_enabled` and all UI overrides through `clipper.process_video()` to `formatter.format_as_short()`.
- Replaced `zoompan` with aspect-ratio-preserving `scale(..., eval=frame) + crop` handling 16:9, 4:3, 21:9, and 9:16 inputs.
- Replaced emoji `drawtext` with Pillow transparent PNG overlays using bundled open-license `DejaVuSans-Bold.ttf` (`assets/fonts/`).
- Replaced `openai-whisper` + SRT with a process-level `faster-whisper` singleton (`word_timestamps=True`, CPU `int8` / CUDA auto) generating ASS word-highlighted subtitles.
- Upgraded highlight detection to combine numpy audio RMS, spike delta, speech density, transcript excitement keywords, sentence-boundary snapping, and configurable 20–180s lengths under a consistent `min_source_seconds` guard.
- Eliminated `pickle` token storage; switched `auth_youtube.py` and `uploader.py` to Google JSON `Credentials` (`chmod 600`) with headless `--console` support.
- Added HTTP 5xx exponential backoff retries, persistent SQLite quota ledger (`1,600` units per upload vs `10,000` units/day resetting at midnight Pacific Time), and explicit confirmation for re-uploads.
- Fixed undefined CSS variable `--color-surface-elevated` in `app_ui.py`.

### Phase 4 — YouTube API Documentation
- Added `README.md` detailing Google Cloud setup, Test Users, the YouTube API Services compliance audit (private lock until verified), and quota arithmetic.

### Phase 5 — Packaging & Deployment
- Added `Dockerfile` (`python:3.11-slim` + `ffmpeg` + `fonts-dejavu-core`), `docker-compose.yml` (`ui` bound to `127.0.0.1:8501` + `worker` sharing `./data` and read-only `./secrets`), `.env.example`, `.dockerignore`, pinned `requirements.txt`, `start_clipbot.bat` (Docker + `.venv` fallback), `start_dashboard.bat`, and `.github/workflows/ci.yml`.

### Phase 6 — Automated Tests
- Added unit and offline 90s FFmpeg `lavfi` end-to-end integration tests (`tests/`) verified with `ffprobe` and `ruff`.
