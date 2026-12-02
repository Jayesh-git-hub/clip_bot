"""
One-time YouTube authentication script.
Run this once to link your channel and generate youtube_token.json.
"""

import os
import pickle
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from config import YOUTUBE_CLIENT_SECRETS, YOUTUBE_CREDENTIALS_CACHE

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def authenticate():
    print("🔐 Starting YouTube Authentication...")
    
    if not os.path.exists(YOUTUBE_CLIENT_SECRETS):
        print(f"❌ Error: {YOUTUBE_CLIENT_SECRETS} not found in this directory!")
        return

    flow = InstalledAppFlow.from_client_secrets_file(YOUTUBE_CLIENT_SECRETS, SCOPES)
    print("\n👉 A browser window should open. Log into the Google/YouTube account you want to post to.")
    creds = flow.run_local_server(port=0)

    with open(YOUTUBE_CREDENTIALS_CACHE, "wb") as f:
        pickle.dump(creds, f)

    print("\n✅ Authentication successful!")
    print(f"Token saved to: {YOUTUBE_CREDENTIALS_CACHE}")

    # Verify channel details
    try:
        youtube = build("youtube", "v3", credentials=creds)
        request = youtube.channels().list(part="snippet,statistics", mine=True)
        response = request.execute()
        if "items" in response and len(response["items"]) > 0:
            channel = response["items"][0]
            title = channel["snippet"]["title"]
            subs = channel["statistics"].get("subscriberCount", "Hidden")
            print(f"Connected Channel: {title} (Subscribers: {subs})")
        else:
            print("Connected, but could not retrieve channel profile.")
    except Exception as e:
        print(f"Warning: Connected, but check failed: {e}")

if __name__ == "__main__":
    authenticate()
