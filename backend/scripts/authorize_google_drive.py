"""Google Drive OAuth Desktop Authorization Helper for VIRAL MACHINE (ViralVerse).

Performs secure, interactive authorization for Google Drive Cloud Video Vault.
Saves token to backend/.credentials/google_drive_token.json.
Strictly uses minimum scope: https://www.googleapis.com/auth/drive.file
Never overwrites or touches existing YouTube OAuth tokens.
Supports dynamic quota discovery without hardcoded storage assumptions.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("GoogleDriveAuth")

BASE_DIR = Path(__file__).resolve().parent.parent
CREDENTIALS_DIR = BASE_DIR / ".credentials"
CLIENT_SECRETS_FILE = CREDENTIALS_DIR / "client_secret.json"
TARGET_TOKEN_FILE = CREDENTIALS_DIR / "google_drive_token.json"
CLOUD_VAULT_DB_FILE = BASE_DIR / "storage" / "cloud_vault_registry.json"

SCOPES = [
    "https://www.googleapis.com/auth/drive.file"
]


def format_bytes(b: int) -> str:
    """Formats bytes into human readable string (GB / TB)."""
    if b < 0:
        return "Unlimited"
    gb = b / (1024 ** 3)
    if gb >= 1024:
        return f"{round(gb / 1024, 2)} TB ({b:,} bytes)"
    return f"{round(gb, 2)} GB ({b:,} bytes)"


def authorize_drive():
    print("=" * 72)
    print(" VIRAL MACHINE — GOOGLE DRIVE CLOUD VAULT AUTHORIZATION")
    print(" Target Account: Google AI Pro Account")
    print(f" Requested Scope: {SCOPES[0]} (Minimum required: app-created files only)")
    print(f" Token Destination: {TARGET_TOKEN_FILE}")
    print(" Policy: ₹0 Spend Policy (Uses Free / Plan-Included Storage)")
    print("=" * 72)

    if not CLIENT_SECRETS_FILE.exists():
        logger.error(f"client_secret.json not found in {CREDENTIALS_DIR}")
        sys.exit(1)

    # Verify existing YouTube tokens are preserved
    yt_token = CREDENTIALS_DIR / "youtube_oauth_token.json"
    yt_acc2 = CREDENTIALS_DIR / "youtube_oauth_token_account2.json"
    if yt_token.exists():
        print(f"[PRESERVED] Existing YouTube token: {yt_token.name} ({yt_token.stat().st_size} bytes)")
    if yt_acc2.exists():
        print(f"[PRESERVED] Existing YouTube Account 2 token: {yt_acc2.name} ({yt_acc2.stat().st_size} bytes)")

    print("\n[INFO] Starting OAuth 2.0 InstalledAppFlow...")
    print("Please select your Google AI Pro account when prompted in the browser.\n")

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS_FILE), scopes=SCOPES)

    try:
        creds = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="select_account consent",
            authorization_prompt_message="Open this URL in your browser to authorize Google Drive:\n{url}",
            success_message="Google Drive authorization successful! You may safely close this browser window."
        )
    except Exception as e:
        logger.error(f"OAuth flow failed or cancelled: {e}")
        sys.exit(1)

    # Test Drive connection & query real storage quota dynamically
    email = "Unknown"
    storage_quota = {}
    total_bytes = 0
    usage_bytes = 0
    available_bytes = 0

    try:
        service = build("drive", "v3", credentials=creds)
        about = service.about().get(fields="user, storageQuota").execute()
        user_info = about.get("user", {})
        storage_quota = about.get("storageQuota", {})
        email = user_info.get("emailAddress", "Unknown")

        if "limit" in storage_quota:
            total_bytes = int(storage_quota.get("limit", 0))
            usage_bytes = int(storage_quota.get("usage", 0))
            available_bytes = max(0, total_bytes - usage_bytes)
        else:
            total_bytes = -1  # Unlimited
            usage_bytes = int(storage_quota.get("usage", 0))
            available_bytes = -1

        print("\n" + "=" * 72)
        print(" GOOGLE DRIVE ACCOUNT & QUOTA VERIFICATION SUCCESSFUL")
        print("=" * 72)
        print(f" Authenticated User Email: {email}")
        print(f" Display Name:             {user_info.get('displayName', 'N/A')}")
        print(f" Total Storage Quota:      {format_bytes(total_bytes)}")
        print(f" Used Storage:             {format_bytes(usage_bytes)}")
        print(f" Available Free Storage:   {format_bytes(available_bytes)}")
        print(f" Drive Scope Granted:      {creds.scopes}")
        print("=" * 72 + "\n")
    except Exception as api_err:
        logger.warning(f"Connected, but could not query quota details: {api_err}")

    # Save segregated token
    token_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes,
        "expiry": creds.expiry.isoformat() if creds.expiry else None,
        "email": email,
        "storage_quota": {
            "total_bytes": total_bytes,
            "usage_bytes": usage_bytes,
            "available_bytes": available_bytes,
            "queried_at": datetime.now(timezone.utc).isoformat()
        }
    }

    TARGET_TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TARGET_TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(token_data, f, indent=2)

    # Update cloud vault registry with live quota
    try:
        CLOUD_VAULT_DB_FILE.parent.mkdir(parents=True, exist_ok=True)
        db_data = {}
        if CLOUD_VAULT_DB_FILE.exists():
            with open(CLOUD_VAULT_DB_FILE, "r", encoding="utf-8") as f:
                db_data = json.load(f)
        db_data["account_email"] = email
        db_data["storage_quota"] = {
            "total_bytes": total_bytes,
            "usage_bytes": usage_bytes,
            "available_bytes": available_bytes,
            "queried_at": datetime.now(timezone.utc).isoformat()
        }
        with open(CLOUD_VAULT_DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db_data, f, indent=2)
    except Exception as e:
        logger.warning(f"Could not cache quota in registry: {e}")

    logger.info(f"Google Drive token safely saved to: {TARGET_TOKEN_FILE.name}")
    logger.info("Existing YouTube tokens remain strictly untouched.")
    logger.info("Google Drive Cloud Video Vault is now FULLY ACTIVE and ready for verification.")


if __name__ == "__main__":
    authorize_drive()
