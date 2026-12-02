# ClipBot — Local-First Autonomous Shorts Pipeline

A local-first, Dockerized Python pipeline (`streamlit` UI + SQLite-backed `worker.py`) for converting long-form gameplay or streams into `1080x1920` 30fps CFR vertical YouTube Shorts using **100% free tools** (`yt-dlp`, `ffmpeg`, `faster-whisper`, `numpy`, `Pillow`, `SQLite WAL`, `google-api-python-client`).

---

## 1. Compliance & Copyright Guard (`source_policy`)

ClipBot defaults to strict compliance protections:
- **`source_policy = "own"` (default):** Automated keyword search across arbitrary third-party creators is **blocked**. Only channels explicitly listed in `own_channel_urls` or local files are allowed.
- **`source_policy = "licensed"`:** Requires checking *"explicit written permission"* AND supplying `license_attribution`, which is automatically injected into upload descriptions.
- **`source_policy = "local_upload"`:** Disables all remote URL/stream discovery; only local `.mp4/.mov/.mkv` files are processed.
- **Privacy & Approval:** All uploads default to **`private`** (`privacy_status = "private"`) and require manual approval in the **Shorts Library** tab unless auto-queueing is explicitly opted into.
- **YouTube & yt-dlp Notice:** Re-uploading unedited third-party footage violates YouTube's reused-content and copyright policies, and automated downloading via `yt-dlp` may violate platform Terms of Service. Always use footage you own or are licensed to transform.

---

## 2. YouTube Data API v3 Setup, Audit Reality & Quota Arithmetic

### A. Google Cloud Setup
1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a new project (e.g., `ClipBot-Local`).
2. Navigate to **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Configure the **OAuth consent screen**:
   - Choose **External** (for personal Gmail/YouTube accounts).
   - Fill in App Name, User Support Email, and Developer Contact Email.
   - Under **Scopes**, add `https://www.googleapis.com/auth/youtube.upload`.
   - Under **Test users**, **add your own Google/YouTube account email address**. While in Testing status, only listed test users can authorize.
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Desktop app**.
   - Download the JSON file and save it as `client_secrets.json` in `gta6-clipbot/` (or `gta6-clipbot/data/client_secrets.json`).
5. Run the one-time host authentication script to generate `data/youtube_token.json`:
   ```bash
   python auth_youtube.py
   # Or in headless SSH/Docker environments:
   python auth_youtube.py --console
   ```

### B. Important YouTube API Services Compliance Audit Rule
> **All videos uploaded via an unverified Google Cloud project (`youtube.upload` scope) are forced to `private` by YouTube** — even if `privacyStatus="public"` is sent in the API payload — until your project passes the **YouTube API Services Compliance Audit**.

To unlock public/unlisted uploads directly from the API:
1. Ensure your app follows the [YouTube API Services Developer Policies](https://developers.google.com/youtube/terms/developer-policies) (including clear privacy policy, original/licensed content only, and attribution).
2. Publish your OAuth Consent Screen from *Testing* to *In Production* in Google Cloud Console (requires Google Trust & Safety OAuth app verification).
3. Submit the **YouTube API Services Audit & Quota Extension Form** linked from the YouTube Data API v3 console quota page with a screencast demonstrating your workflow, privacy handling, and compliance controls.
4. Until audited, ClipBot leaves uploads at **`private`** so you can inspect them safely in YouTube Studio and flip visibility manually if desired.

### C. Quota Arithmetic (Why Default = 6 Uploads / Day)
YouTube assigns a free default project quota of **10,000 units per day**, resetting daily at **00:00 Pacific Time (`America/Los_Angeles`)**:

| Operation | API Call | Quota Cost |
| :--- | :--- | :--- |
| Upload one Short | `videos.insert` | **1,600 units** |
| Read channel metadata | `channels.list` | 1 unit |

$$\left\lfloor \frac{10,000\text{ units/day}}{1,600\text{ units/upload}} \right\rfloor = \mathbf{6\text{ uploads/day}} \quad (9,600\text{ units used, } 400\text{ units remaining})$$

Attempting a **7th upload** before midnight Pacific Time is blocked cleanly by ClipBot's SQLite `quota_ledger` (avoiding wasted API errors and protecting queued jobs until reset).

---

## 3. Running ClipBot Locally (Docker & Windows)

### Option A: Docker Compose (Recommended)
1. Copy `.env.example` to `.env` and adjust as needed.
2. Authenticate on the host first (`python auth_youtube.py`) so `./data/youtube_token.json` exists before mounting into containers.
3. Start UI (`127.0.0.1:8501`) and Background Worker:
   ```bash
   docker compose up -d
   ```
   On Windows, double-click **`start_clipbot.bat`** (auto-detects Docker and falls back to a local Python `.venv` if Docker is not installed).

### Option B: Native Python (Without Docker)
1. Verify system tools (`ffmpeg`, `ffprobe`, `yt-dlp`) and bundled fonts:
   ```bash
   python check_deps.py
   ```
2. Run UI + Worker together via `start_dashboard.bat` (or run `worker.py` and `streamlit run app_ui.py` in two terminals).

---

## 4. Running Tests & Linter
```bash
ruff check .
pytest -v
```
