"""
One-time YouTube OAuth2 setup script (JSON credentials only, zero pickle).
Run locally on host: `python auth_youtube.py`
Or inside Docker / headless SSH: `python auth_youtube.py --console`
"""

from __future__ import annotations

import argparse

from core.paths import get_client_secrets_path, get_youtube_token_path
from uploader import SCOPES, _save_json_credentials


def authenticate(console_flow: bool = False) -> bool:
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    secrets_path = get_client_secrets_path()
    token_path = get_youtube_token_path()

    print("Starting YouTube OAuth2 authentication (JSON token storage)...")
    if not secrets_path.exists():
        print(f"ERROR: Missing client secrets file at: {secrets_path}")
        return False

    flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
    if console_flow:
        flow.redirect_uri = "urn:ietf:wg:oauth:2.0:oob"
        auth_url, _ = flow.authorization_url(prompt="consent", access_type="offline")
        print("\nOpen this URL in a browser, authorize, and paste the code below:\n")
        print(auth_url)
        code = input("\nAuthorization code: ").strip()
        flow.fetch_token(code=code)
        creds = flow.credentials
    else:
        print("Opening browser for Google OAuth consent...")
        creds = flow.run_local_server(port=0)

    _save_json_credentials(creds, token_path)
    print(f"Saved JSON token to: {token_path}")

    try:
        yt = build("youtube", "v3", credentials=creds, static_discovery=False)
        resp = yt.channels().list(part="snippet,statistics", mine=True).execute()
        items = resp.get("items") or []
        if items:
            ch = items[0]
            print(f"Connected Channel: {ch['snippet']['title']} (Subscribers: {ch['statistics'].get('subscriberCount', 'Hidden')})")
    except Exception as exc:
        print(f"Token saved, channel verification skipped: {exc}")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Authenticate ClipBot with YouTube Data API v3")
    parser.add_argument("--console", action="store_true", help="Use copy-paste authorization URL for headless/Docker environments")
    args = parser.parse_args()
    authenticate(console_flow=args.console)


if __name__ == "__main__":
    main()
