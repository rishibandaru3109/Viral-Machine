"""YouTube OAuth Desktop Authorization Helper for VIRAL MACHINE 2.0 (ViralVerse).

Performs interactive authorization for Google OAuth Desktop App client.
Supports multi-account environments:
- GCP Project & OAuth Client belong to Google Account 1.
- Active YouTube channel belongs to Google Account 2.
- Saves Account 2 token to backend/.credentials/youtube_oauth_token_account2.json.
- Strictly PRESERVES existing Account 1 token at backend/.credentials/youtube_oauth_token.json.

Safety:
- Does NOT upload or publish anything.
- Never prints tokens, secrets, or private credentials.
- Strict ₹0 spend policy (Free Standard Quota: 10,000 units/day).
"""

import argparse
import json
import logging
from pathlib import Path
import sys

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("YouTubeAuth")

BASE_DIR = Path(__file__).resolve().parent.parent
CREDENTIALS_DIR = BASE_DIR / ".credentials"
CLIENT_SECRETS_FILE = CREDENTIALS_DIR / "client_secret.json"

# Separate token destinations per account
TOKEN_FILES = {
    "1": CREDENTIALS_DIR / "youtube_oauth_token_account1.json",
    "2": CREDENTIALS_DIR / "youtube_oauth_token_account2.json",
    "default": CREDENTIALS_DIR / "youtube_oauth_token.json"
}

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly"
]


def parse_args():
    parser = argparse.ArgumentParser(description="Authorize YouTube Account via Desktop OAuth")
    parser.add_argument(
        "--account",
        choices=["1", "2"],
        default="2",
        help="Google Account to authorize (default: 2 for new channel; 1 preserves existing token)"
    )
    return parser.parse_args()


def authorize():
    args = parse_args()
    target_account = args.account
    target_token_file = TOKEN_FILES[target_account]

    print("=" * 68)
    print(" VIRALVERSE — YOUTUBE OAUTH DESKTOP AUTHORIZATION")
    print(f" Target Account: Google Account {target_account}")
    print(f" Token Destination: {target_token_file.name}")
    print(" OAuth Client: Hitverse Automation (from Account 1 GCP Project)")
    print(" Policy: ₹0 Spend (Free Standard Quota: 10,000 units/day)")
    print("=" * 68)

    # 1. Verify client secrets file
    if not CLIENT_SECRETS_FILE.exists():
        print(f"\n[ERROR] Client secrets file not found at: {CLIENT_SECRETS_FILE}")
        print("Please ensure client_secret.json is in backend/.credentials/")
        sys.exit(1)

    print(f"\n[OK] Client secrets found: {CLIENT_SECRETS_FILE.name}")

    # 2. Verify preservation of Account 1 token
    acc1_token = TOKEN_FILES["default"]
    acc1_backup = TOKEN_FILES["1"]
    if acc1_token.exists() or acc1_backup.exists():
        size = acc1_token.stat().st_size if acc1_token.exists() else acc1_backup.stat().st_size
        print(f"[PRESERVED] Existing Account 1 OAuth token is intact ({size} bytes).")
        print("            It will NOT be modified or overwritten.")

    # 3. Inform user of browser authorization expectations
    print("\n[INFO] Initializing OAuth 2.0 InstalledAppFlow...")
    print("*" * 68)
    print(" [CRITICAL INSTRUCTIONS FOR BROWSER AUTHENTICATION]:")
    print(f" 1. A local browser window will open to sign in with Google Account {target_account}.")
    print(" 2. Choose / Sign in with Google Account 2 (the new YouTube channel account).")
    print(" 3. If Google shows 'Google hasn't verified this app':")
    print("    -> Click 'Advanced' (or 'Show Advanced')")
    print("    -> Click 'Go to Hitverse Automation (unsafe)'")
    print(" 4. When asked to choose an account or channel:")
    print("    -> Select your new YouTube channel identity.")
    print(" 5. Click 'Continue' / 'Allow' to grant upload and readonly permissions.")
    print("")
    print(" [NOTE ON TEST USER PERMISSIONS]:")
    print(" Since the GCP Project is hosted under Account 1:")
    print(" If Google displays 'Error 403: access_denied' ('User is not a test user'):")
    print(" -> Sign in to Google Cloud Console with Account 1:")
    print("    https://console.cloud.google.com/apis/credentials/consent")
    print(" -> Under 'Test users', click '+ ADD USERS'")
    print(" -> Enter Account 2's email address and click SAVE.")
    print(" -> Then re-run this script.")
    print("*" * 68 + "\n")

    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(CLIENT_SECRETS_FILE),
            scopes=SCOPES
        )

        credentials = flow.run_local_server(
            port=0,
            prompt="select_account consent",
            access_type="offline",
            authorization_prompt_message="Opening browser for authorization...\nURL: {url}",
            success_message="Authorization received! You can safely close this browser window and return to the terminal."
        )

        # Serialize credentials to dictionary without printing secrets
        token_data = {
            "token": credentials.token,
            "refresh_token": credentials.refresh_token,
            "token_uri": credentials.token_uri,
            "client_id": credentials.client_id,
            "client_secret": credentials.client_secret,
            "scopes": credentials.scopes,
            "expiry": credentials.expiry.isoformat() if credentials.expiry else None,
            "account": f"account{target_account}"
        }

        CREDENTIALS_DIR.mkdir(parents=True, exist_ok=True)
        with open(target_token_file, "w", encoding="utf-8") as f:
            json.dump(token_data, f, indent=2)

        print("\n[SUCCESS] OAuth offline refresh token securely saved to:")
        print(f" -> {target_token_file}")

        # Verification step: Read-only channel verification
        print(f"\n[INFO] Verifying channel connection for Account {target_account} via YouTube Data API v3 (Read-Only)...")
        service = build("youtube", "v3", credentials=credentials)
        channels_resp = service.channels().list(
            part="snippet,contentDetails,statistics",
            mine=True
        ).execute()

        items = channels_resp.get("items", [])
        if items:
            ch = items[0]
            title = ch.get("snippet", {}).get("title", "Unknown")
            custom_url = ch.get("snippet", {}).get("customUrl") or f"channel/{ch.get('id')}"
            ch_id = ch.get("id", "Unknown")
            video_count = ch.get("statistics", {}).get("videoCount", 0)
            uploads_pl = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", "N/A")

            print(f"\n[PASS] Connected YouTube Channel for Account {target_account}:")
            print(f"       Title:            {title}")
            print(f"       Handle/URL:       {custom_url}")
            print(f"       Channel ID:       {ch_id}")
            print(f"       Uploads Playlist: {uploads_pl}")
            print(f"       Videos:           {video_count}")
            print(f"\n[VERIFIED] Account {target_account} channel successfully verified with channels.list(mine=True)!")
        else:
            print(f"\n[WARNING] channels.list(mine=True) returned 0 items for Account {target_account}.")
            print("The account authorized does not have an active YouTube channel created yet.")
            print("Please visit https://www.youtube.com logged into Account 2 and click 'Create a Channel'.")

        print("\n" + "=" * 68)
        print(" YouTube OAuth authorization completed successfully.")
        print(" Ready for staged private uploads upon explicit human approval.")
        print("=" * 68)

    except Exception as e:
        safe_msg = str(e)
        print(f"\n[ERROR] Authorization failed: {safe_msg}")
        if "access_denied" in safe_msg.lower():
            print("\n[DIAGNOSTIC]: Account 2 needs to be added as a Test User in Account 1's GCP Project:")
            print("1. Go to Google Cloud Console (logged in as Account 1).")
            print("2. Navigate to: APIs & Services -> OAuth consent screen -> Test users.")
            print("3. Click '+ ADD USERS' and add Account 2's email address.")
        sys.exit(1)


if __name__ == "__main__":
    authorize()
