"""Read-only diagnostic script to verify saved YouTube OAuth credentials for ViralVerse.

Does NOT upload, schedule, or publish anything.
Does NOT request new OAuth consent or overwrite tokens.
Tests token loading, token refresh, and channels.list(mine=True) for Account 1 and Account 2.
"""

import argparse
import json
from pathlib import Path
import sys

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

BASE_DIR = Path(__file__).resolve().parent.parent
CREDENTIALS_DIR = BASE_DIR / ".credentials"

TOKEN_FILES = {
    "1": CREDENTIALS_DIR / "youtube_oauth_token_account1.json",
    "2": CREDENTIALS_DIR / "youtube_oauth_token_account2.json",
    "default": CREDENTIALS_DIR / "youtube_oauth_token.json"
}


def parse_args():
    parser = argparse.ArgumentParser(description="Verify YouTube OAuth Credentials (Read-Only)")
    parser.add_argument(
        "--account",
        choices=["1", "2", "all"],
        default="2",
        help="Account to verify: 2 (default, active channel), 1 (preserved account), or all"
    )
    return parser.parse_args()


def verify_account_token(account_id: str, token_path: Path) -> bool:
    print(f"\n--- Checking Google Account {account_id} ({token_path.name}) ---")
    if not token_path.exists():
        print(f"[-] Token file NOT found: {token_path}")
        return False

    print(f"[+] Token file PRESENT ({token_path.stat().st_size} bytes)")

    try:
        with open(token_path, "r", encoding="utf-8") as f:
            token_data = json.load(f)
    except Exception as e:
        print(f"[FAIL] Could not parse token JSON: {e}")
        return False

    has_refresh_token = bool(token_data.get("refresh_token"))
    has_token = bool(token_data.get("token"))
    scopes = token_data.get("scopes", [])

    print(f"    - Has Refresh Token: {has_refresh_token}")
    print(f"    - Has Access Token:  {has_token}")
    print(f"    - Granted Scopes:    {scopes}")

    # Test Refresh
    try:
        creds = Credentials(
            token=token_data.get("token"),
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=token_data.get("client_id"),
            client_secret=token_data.get("client_secret"),
            scopes=scopes
        )
        creds.refresh(Request())
        print("    [PASS] Token refreshed successfully via Google OAuth endpoint.")
    except Exception as e:
        print(f"    [FAIL] Token refresh error: {e}")
        return False

    # Test channels.list(mine=True)
    try:
        service = build("youtube", "v3", credentials=creds)
        resp = service.channels().list(
            part="snippet,contentDetails,statistics",
            mine=True
        ).execute()

        items = resp.get("items", [])
        print(f"    - channels.list(mine=True) returned {len(items)} channel(s):")
        if items:
            for idx, ch in enumerate(items):
                title = ch.get("snippet", {}).get("title")
                handle = ch.get("snippet", {}).get("customUrl") or f"channel/{ch.get('id')}"
                ch_id = ch.get("id")
                v_count = ch.get("statistics", {}).get("videoCount", 0)
                uploads_pl = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
                print(f"      [{idx+1}] Title:            {title}")
                print(f"          Handle/URL:       {handle}")
                print(f"          Channel ID:       {ch_id}")
                print(f"          Uploads Playlist: {uploads_pl}")
                print(f"          Video Count:      {v_count}")
            print(f"    [PASS] Account {account_id} channel verified successfully!")
            return True
        else:
            print(f"    [NOTE] channels.list(mine=True) returned 0 items.")
            print(f"           This Google profile does not have an active YouTube channel created.")
            return False
    except Exception as e:
        print(f"    [ERROR] channels.list(mine=True) failed: {e}")
        return False


def main():
    args = parse_args()
    print("=" * 68)
    print(" VIRALVERSE — YOUTUBE OAUTH READ-ONLY VERIFICATION")
    print(" Policy: ₹0 Spend | Zero Video Uploads | Token Protection")
    print("=" * 68)

    accounts_to_check = []
    if args.account == "all":
        accounts_to_check = [("1", TOKEN_FILES["default"]), ("2", TOKEN_FILES["2"])]
    elif args.account == "1":
        accounts_to_check = [("1", TOKEN_FILES["default"] if TOKEN_FILES["default"].exists() else TOKEN_FILES["1"])]
    else:  # account 2
        accounts_to_check = [("2", TOKEN_FILES["2"])]

    # Check status of Account 1 preservation
    acc1_token = TOKEN_FILES["default"]
    acc1_backup = TOKEN_FILES["1"]
    acc1_ok = acc1_token.exists() or acc1_backup.exists()
    print(f"\nAccount 1 Token Preservation: {'PRESERVED' if acc1_ok else 'MISSING'}")
    if acc1_ok:
        p = acc1_token if acc1_token.exists() else acc1_backup
        print(f" -> File: {p.name} ({p.stat().st_size} bytes)")

    # Execute verification
    all_success = True
    for acc_id, token_path in accounts_to_check:
        success = verify_account_token(acc_id, token_path)
        if not success:
            all_success = False

    print("\n" + "=" * 68)
    if not TOKEN_FILES["2"].exists() and args.account in ("2", "all"):
        print("[ACTION REQUIRED FOR ACCOUNT 2]:")
        print("Account 2 has not yet been authorized.")
        print("Run the following command to complete interactive browser authorization for Account 2:")
        print("  backend\\.venv\\Scripts\\python.exe backend/scripts/authorize_youtube.py --account 2")
        print("=" * 68)

    return 0 if all_success else 1


if __name__ == "__main__":
    sys.exit(main())
