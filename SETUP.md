## GTA 6 ClipBot — Setup Guide

Follow these steps in order. The whole setup takes ~15 minutes.

---

## Step 1 — Install FFmpeg (Required)

FFmpeg is the video processing engine. Open PowerShell as Administrator:

```powershell
winget install --id Gyan.FFmpeg -e
```

Or if you don't have winget, download from: https://www.gyan.dev/ffmpeg/builds/
→ Download `ffmpeg-release-essentials.zip` → Extract → Add `bin/` folder to PATH

**Verify:** Open a new terminal and type `ffmpeg -version`

---

## Step 2 — Install Python Dependencies

```bash
pip install yt-dlp openai-whisper moviepy
pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib
```

> **Note:** `openai-whisper` is for auto-captions. It's optional but highly recommended — captions dramatically increase Shorts engagement and reach.

---

## Step 3 — Set Up YouTube API Access

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project (name it "GTA6ClipBot" or anything)
3. Enable **YouTube Data API v3**:
   - APIs & Services → Library → search "YouTube Data API v3" → Enable
4. Create OAuth 2.0 credentials:
   - APIs & Services → Credentials → Create Credentials → OAuth client ID
   - Application type: **Desktop app**
   - Download the JSON file
5. Rename it to `client_secrets.json` and put it in this folder

---

## Step 4 — Edit config.py

Open `config.py` and update:

```python
CHANNEL_NAME = "Your Channel Name"      # Your YouTube channel name
WATERMARK_TEXT = "@YourHandle"          # Your YouTube handle
AFFILIATE_LINK = "https://whop.com/..."  # Your Whop affiliate link
UPLOAD_HOUR_NZ = 7                      # 7 AM NZ = earliest global morning
MAX_UPLOADS_PER_DAY = 5                 # Don't post too many (risk of spam)
```

---

## Step 5 — First Run (Test Mode)

Before running in full auto mode, test with a local video:

```bash
# Test the full pipeline with any existing MP4
python main.py --video "C:/path/to/any_gaming_video.mp4"
```

This will:
- Extract highlight clips
- Format them as Shorts (9:16, 1080x1920)
- Queue them for upload (but NOT upload yet)

Then to upload the queue immediately:
```bash
python main.py --upload-now
```
> This will open a browser window for YouTube authorization (first time only)

---

## Step 6 — Full Auto Mode

Once you've tested and confirmed everything works:

```bash
python main.py
```

The bot will:
1. 🔍 Search YouTube every 15 minutes for GTA 6 live streams
2. 📥 Download 10-minute segments of live streams
3. 🎬 Auto-detect exciting moments (audio spikes = action/reactions)
4. ✂️ Extract 55-second highlight clips
5. 📱 Format as 9:16 vertical Shorts with captions + watermark
6. 📅 Schedule upload at 7 AM New Zealand time (global first-poster)
7. 🔗 Auto-inject your affiliate link in every description

---

## NZ Timezone Advantage Explained

```
New Zealand = UTC+13 (or +12 in winter)

When NZ posts at 7 AM NZ time:
  → London: 6 PM previous day (evening viewers)
  → New York: 1 PM previous day (lunch viewers)
  → Los Angeles: 10 AM previous day (morning viewers)
  → India: 11:30 PM (late night viewers)

Your Shorts get indexed FIRST → more early engagement → algorithm boost
```

---

## Common Issues

| Problem | Fix |
|---|---|
| `ffmpeg not found` | Add FFmpeg to PATH and restart terminal |
| `No live streams found` | GTA 6 isn't out yet — add existing channel URLs to `STREAM_SOURCES` |
| `Upload failed: quota` | YouTube API has 10,000 units/day free. Each upload = ~1600 units. Max ~6/day |
| `Whisper slow` | Use smaller model: change `"base"` to `"tiny"` in formatter.py |
| `client_secrets.json not found` | Follow Step 3 above |

---

## Whop Affiliate Setup

1. Sign up at [whop.com](https://whop.com)
2. Find GTA 6-related products/communities to promote
3. Get your affiliate link
4. Paste it in `config.py` as `AFFILIATE_LINK`

Every video uploaded will automatically include your affiliate link in the description.

---

## Legal Note

> Always add commentary, analysis, or transformative edits to clips.
> Pure re-uploads may get copyright strikes. The formatter adds your branding
> and captions — this helps, but adding your own voice commentary is even better.
