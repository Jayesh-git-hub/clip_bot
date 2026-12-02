"""
ClipBot - Universal AI Shorts Clipper & Auto-Publisher
Configuration with Niche Presets, Subtitle Styles, and Layout Engines
"""

from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent

# ─── ACTIVE NICHE PRESET ──────────────────────────────────────────────────────
# Options: "GTA 6", "KAI_AND_SPEED", "VALORANT", "COD_WARZONE", "PODCASTS"
CURRENT_NICHE = "GTA 6"

NICHE_PRESETS = {
    "GTA 6": {
        "name": "GTA 6 & Open World Gaming",
        "stream_sources": [
            "https://www.youtube.com/@theRadBrad",
            "https://www.youtube.com/@TGG",
            "https://www.youtube.com/@MKIceAndFire",
            "https://www.youtube.com/@TmarTn2",
            "https://www.youtube.com/@Hollowpoiint",
        ],
        "keywords": [
            "GTA 6 Kai Cenat stream",
            "GTA 6 theRadBrad gameplay",
            "GTA 6 iShowSpeed gameplay",
            "GTA 6 gameplay English walkthrough",
        ],
        "title_template": "GTA 6 INSANE Moment #{number} 🔥 #GTA6 #Shorts",
        "desc_template": "🎮 GTA 6 Best Clips #{number}\n\n📌 Exclusive content & tips:\n{link}\n\n🔔 Subscribe for daily GTA 6 highlights!\n\n#GTA6 #GrandTheftAuto6 #Shorts #Gaming #Clips #Rockstar",
        "tags": ["GTA 6", "GTA VI", "Grand Theft Auto 6", "GTA 6 clips", "GTA 6 highlights", "gaming shorts", "Rockstar Games"],
        "default_layout": "blurred"
    },
    "KAI_AND_SPEED": {
        "name": "Kai Cenat, IShowSpeed & Top Streamers",
        "stream_sources": [
            "https://www.youtube.com/@KaiCenat",
            "https://www.youtube.com/@IShowSpeed",
            "https://www.youtube.com/@KaiCenatLive",
        ],
        "keywords": [
            "Kai Cenat funny stream moments",
            "IShowSpeed crazy stream moments",
            "Kai Cenat stream highlights",
            "Speed rage stream clips",
        ],
        "title_template": "KAI & SPEED FUNNIEST MOMENT #{number} 😂💀 #Shorts",
        "desc_template": "🔥 Stream Highlights #{number}\n\n📌 Follow & join our VIP gaming squad:\n{link}\n\n🔔 Subscribe for non-stop stream highlights!\n\n#KaiCenat #IShowSpeed #AMP #Shorts #StreamClips #FunnyMoments",
        "tags": ["Kai Cenat", "IShowSpeed", "Speed", "Kai", "funny moments", "stream clips", "twitch highlights", "Shorts"],
        "default_layout": "stacked_cam_top"
    },
    "VALORANT": {
        "name": "Valorant & Tactical FPS Highlights",
        "stream_sources": [
            "https://www.youtube.com/@Tarik",
            "https://www.youtube.com/@TenZ",
            "https://www.youtube.com/@Kyedae",
        ],
        "keywords": [
            "Valorant Tarik radiant clutch stream",
            "Valorant TenZ insane aim highlights",
            "Valorant funny moments stream",
        ],
        "title_template": "VALORANT RADIANT 1v5 CLUTCH #{number} 🎯🔥 #Valorant #Shorts",
        "desc_template": "🎯 Insane Valorant Moments #{number}\n\n📌 Rank up faster with guides & perks:\n{link}\n\n🔔 Hit subscribe for daily radiant highlights!\n\n#Valorant #TenZ #Tarik #ValorantClips #Clutch #Shorts #Gaming",
        "tags": ["Valorant", "Valorant clips", "Tarik", "TenZ", "Radiant", "Ace", "Clutch", "FPS", "Shorts"],
        "default_layout": "blurred"
    },
    "COD_WARZONE": {
        "name": "Call of Duty: Warzone & Rebirth",
        "stream_sources": [
            "https://www.youtube.com/@TimTheTatman",
            "https://www.youtube.com/@Cloakzy",
            "https://www.youtube.com/@Scump",
        ],
        "keywords": [
            "Warzone best loadout clutch gameplay",
            "Call of Duty Warzone stream highlights",
            "Rebirth Island 30 bomb gameplay stream",
        ],
        "title_template": "WARZONE 1v4 WINNER TAKE ALL #{number} 💥 #Warzone #Shorts",
        "desc_template": "💥 Warzone Clutch Plays #{number}\n\n📌 Best meta loadouts & community:\n{link}\n\n🔔 Subscribe for daily Warzone action!\n\n#Warzone #CallOfDuty #CoD #WarzoneClips #Gaming #Shorts",
        "tags": ["Warzone", "Call of Duty", "CoD clips", "Warzone highlights", "Gaming", "Shorts"],
        "default_layout": "blurred"
    },
    "PODCASTS": {
        "name": "Podcasts, Motivation & Interviews",
        "stream_sources": [
            "https://www.youtube.com/@TheDiaryOfACEO",
            "https://www.youtube.com/@LexFridman",
            "https://www.youtube.com/@HubermanLab",
        ],
        "keywords": [
            "Diary of a CEO mindblowing advice",
            "Lex Fridman deep philosophical moments",
            "Huberman Lab life changing science insight",
        ],
        "title_template": "THIS ADVICE WILL CHANGE YOUR LIFE #{number} 🧠 #Motivation #Shorts",
        "desc_template": "🧠 Deep Insights #{number}\n\n📌 Join our daily mind mastery community:\n{link}\n\n🔔 Subscribe for daily wisdom & motivation!\n\n#Motivation #Podcast #Success #Mindset #Shorts #LifeAdvice",
        "tags": ["Motivation", "Podcast", "Success", "Life Advice", "Wisdom", "Shorts", "Viral"],
        "default_layout": "blurred"
    }
}

# Load persistent runtime overrides if saved via Web UI
SETTINGS_OVERRIDE_FILE = BASE_DIR / "settings_override.json"
if SETTINGS_OVERRIDE_FILE.exists():
    try:
        import json
        with open(SETTINGS_OVERRIDE_FILE, "r", encoding="utf-8") as f:
            _ov = json.load(f)
            CURRENT_NICHE = _ov.get("CURRENT_NICHE", CURRENT_NICHE)
    except Exception:
        pass

# ─── ACTIVE STREAMS & KEYWORDS ────────────────────────────────────────────────
active_preset = NICHE_PRESETS.get(CURRENT_NICHE, NICHE_PRESETS["GTA 6"])
STREAM_SOURCES = active_preset["stream_sources"]
SEARCH_KEYWORDS = active_preset["keywords"]
TITLE_TEMPLATE = active_preset["title_template"]
DESCRIPTION_TEMPLATE = active_preset["desc_template"]
TAGS = active_preset["tags"]

# ─── UPLOAD & COMPLIANCE DEFAULTS ─────────────────────────────────────────────
# Safe-by-default: manual approve & publish, private uploads, own/local sources only
AUTO_UPLOAD_IMMEDIATELY = False
SOURCE_POLICY = "own"               # "own", "licensed", or "local_upload"
LICENSE_PERMISSION_GRANTED = False  # Required True when SOURCE_POLICY == "licensed"
LICENSE_ATTRIBUTION = ""            # Credit text injected when SOURCE_POLICY == "licensed"
OWN_CHANNEL_URLS: list[str] = []    # Allowed own channels when SOURCE_POLICY == "own"

# ─── CLIP SETTINGS ────────────────────────────────────────────────────────────
CLIP_DURATION_SECONDS = 55          # YouTube Shorts max = 60s (keep 55 for safety)
MIN_CLIP_GAP_SECONDS = 30           # Minimum gap between clips to avoid duplicates
AUDIO_SPIKE_THRESHOLD = 0.75        # 0.0-1.0: higher = only very loud moments
CLIPS_PER_STREAM = 10               # Max clips to extract per stream session
OUTPUT_DIR = str(BASE_DIR / "clips")                # Folder where raw clips are saved
SHORTS_DIR = str(BASE_DIR / "shorts")               # Folder where formatted Shorts are saved

# ─── VIDEO & LAYOUT SETTINGS ──────────────────────────────────────────────────
# YouTube Shorts format: 1080x1920 (9:16 vertical)
OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920
OUTPUT_FPS = 30
OUTPUT_BITRATE = "5M"

# Layout Mode:
# 'blurred'           -> 16:9 gameplay centered over blurred 1080x1920 backdrop + punch-in zoom
# 'stacked_cam_top'   -> Streamer facecam on top (1080x800), Gameplay below (1080x1120)
# 'stacked_cam_bot'   -> Gameplay on top (1080x1120), Streamer facecam on bottom (1080x800)
LAYOUT_MODE = "blurred"

# Facecam Crop Preset for 16:9 streams:
# 'bottom-right', 'bottom-left', 'top-right', 'top-left'
FACECAM_CORNER = "bottom-right"
FACECAM_HEIGHT_PERCENT = 0.42       # 42% of 1920 height = 806px for facecam

# ─── BRANDING ─────────────────────────────────────────────────────────────────
CHANNEL_NAME = "YOUR CHANNEL NAME"         # Shown in UI & metadata
WATERMARK_TEXT = "@YourHandle"             # Bottom-right watermark in video
AFFILIATE_LINK = "https://whop.com/your-affiliate-link"  # Whop/affiliate URL

# Load additional branding & layout overrides
if SETTINGS_OVERRIDE_FILE.exists():
    try:
        import json
        with open(SETTINGS_OVERRIDE_FILE, "r", encoding="utf-8") as f:
            _ov = json.load(f)
            AFFILIATE_LINK = _ov.get("AFFILIATE_LINK", AFFILIATE_LINK)
            WATERMARK_TEXT = _ov.get("WATERMARK_TEXT", WATERMARK_TEXT)
            CHANNEL_NAME = _ov.get("CHANNEL_NAME", CHANNEL_NAME)
            AUTO_UPLOAD_IMMEDIATELY = _ov.get("AUTO_UPLOAD_IMMEDIATELY", AUTO_UPLOAD_IMMEDIATELY)
            LAYOUT_MODE = _ov.get("LAYOUT_MODE", LAYOUT_MODE)
            FACECAM_CORNER = _ov.get("FACECAM_CORNER", FACECAM_CORNER)
            SOURCE_POLICY = _ov.get("SOURCE_POLICY", SOURCE_POLICY)
            LICENSE_PERMISSION_GRANTED = _ov.get("LICENSE_PERMISSION_GRANTED", LICENSE_PERMISSION_GRANTED)
            LICENSE_ATTRIBUTION = _ov.get("LICENSE_ATTRIBUTION", LICENSE_ATTRIBUTION)
            OWN_CHANNEL_URLS = _ov.get("OWN_CHANNEL_URLS", OWN_CHANNEL_URLS)
    except Exception:
        pass

# ─── YOUTUBE UPLOAD ───────────────────────────────────────────────────────────
YOUTUBE_CLIENT_SECRETS = str(BASE_DIR / "client_secrets.json")
YOUTUBE_CREDENTIALS_CACHE = str(BASE_DIR / "youtube_token.json")

UPLOAD_HOUR_NZ = 7
UPLOAD_TIMEZONE = "Pacific/Auckland"

CATEGORY_ID = "20"          # YouTube category: Gaming
PRIVACY_STATUS = "private"  # Safe default: "private" until manually approved & published

# ─── CAPTIONS & SUBTITLES ─────────────────────────────────────────────────────
USE_AUTO_CAPTIONS = True        # Auto-generate captions from audio
CAPTION_FONT_SIZE = 40          # Standard legible size on 1080x1920 (not oversized)
CAPTION_MARGIN_V = 260          # Clean bottom positioning above YouTube UI

# Subtitle Color Themes (in ASS BGR hex format)
SUBTITLE_STYLES = {
    "MrBeast Neon Yellow": {
        "PrimaryColour": "&H0000FFFF",  # Yellow in BGR (&HAABBGGRR)
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2
    },
    "Crisp White Outline": {
        "PrimaryColour": "&H00FFFFFF",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2
    },
    "Viral Flame Red": {
        "PrimaryColour": "&H000045FF",  # Orange-Red
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2
    },
    "Cyber Cyan": {
        "PrimaryColour": "&H00FFFF00",  # Cyan in BGR
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2
    },
    "Neon Green": {
        "PrimaryColour": "&H0000FF00",
        "OutlineColour": "&H00000000",
        "Outline": 4,
        "Shadow": 2
    }
}
ACTIVE_SUBTITLE_STYLE = "MrBeast Neon Yellow"

# ─── AUTOMATION SCHEDULE ──────────────────────────────────────────────────────
STREAM_CHECK_INTERVAL_MINUTES = 15
MAX_UPLOADS_PER_DAY = 10
