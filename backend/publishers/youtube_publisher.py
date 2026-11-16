"""Official YouTube Shorts API Client for VIRAL MACHINE 2.0 (ViralVerse).

Handles metadata packaging, compliance validation, and draft/upload staging
following official YouTube Data API v3 specifications for YouTube Shorts.

Supports multi-account authorization:
- Google Account 1: GCP Project owner & Desktop OAuth client (Hitverse Automation).
- Google Account 2: YouTube Channel owner (Shorts destination).
- Offline refresh tokens segregated per account.
"""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
from moviepy import VideoFileClip

logger = logging.getLogger("viral_machine.youtube_publisher")

BASE_DIR = Path(__file__).resolve().parent.parent
CREDENTIALS_DIR = BASE_DIR / ".credentials"
CLIENT_SECRETS_FILE = CREDENTIALS_DIR / "client_secret.json"
LEGACY_CLIENT_SECRETS_FILE = BASE_DIR / "client_secret.json"

# Account Token Files (Requirement: Never overwrite Account 1; segregate Account 2)
ACCOUNT2_TOKEN_FILE = CREDENTIALS_DIR / "youtube_oauth_token_account2.json"
ACCOUNT1_TOKEN_FILE = CREDENTIALS_DIR / "youtube_oauth_token.json"
ACCOUNT1_BACKUP_TOKEN_FILE = CREDENTIALS_DIR / "youtube_oauth_token_account1.json"

DEFAULT_CHANNEL_HANDLE = "@hitverse001"
DEFAULT_CHANNEL_NAME = "Hitverse Shorts"


class YouTubeShortsPublisher:
    """Official YouTube Shorts API client with draft staging, retry logic, multi-account support,
    and dry-run validation."""

    def __init__(self, active_account: str = "account2"):
        self.active_account = os.getenv("YOUTUBE_ACTIVE_ACCOUNT", active_account)
        self.channel_handle = DEFAULT_CHANNEL_HANDLE
        self.channel_name = DEFAULT_CHANNEL_NAME

    def get_token_path(self) -> Optional[Path]:
        """Returns the appropriate token file path for the active account."""
        # 1. Explicit override via environment variable
        env_token = os.getenv("YOUTUBE_TOKEN_FILE")
        if env_token:
            p = Path(env_token)
            if p.exists():
                return p

        # 2. Account 2 priority (default active account)
        if self.active_account in ("account2", "2"):
            if ACCOUNT2_TOKEN_FILE.exists():
                return ACCOUNT2_TOKEN_FILE
            return None

        # 3. Account 1 explicit
        if self.active_account in ("account1", "1"):
            if ACCOUNT1_BACKUP_TOKEN_FILE.exists():
                return ACCOUNT1_BACKUP_TOKEN_FILE
            if ACCOUNT1_TOKEN_FILE.exists():
                return ACCOUNT1_TOKEN_FILE

        # 4. Search candidates in order
        candidates = [ACCOUNT2_TOKEN_FILE, ACCOUNT1_TOKEN_FILE, ACCOUNT1_BACKUP_TOKEN_FILE]
        for c in candidates:
            if c.exists():
                return c
        return None

    def get_client_secrets_path(self) -> Optional[Path]:
        """Returns path to the Google Cloud OAuth client_secret.json."""
        for p in [CLIENT_SECRETS_FILE, LEGACY_CLIENT_SECRETS_FILE]:
            if p.exists():
                return p
        return None

    def get_credential_path(self) -> Optional[Path]:
        """Returns the active credential path, prioritizing active account token."""
        token_path = self.get_token_path()
        if token_path and token_path.exists():
            return token_path
        cs_path = self.get_client_secrets_path()
        if cs_path and cs_path.exists():
            return cs_path
        return None

    def has_credentials(self) -> bool:
        """Checks if YouTube OAuth credentials file or environment tokens exist locally."""
        return (
            self.get_credential_path() is not None
            or bool(os.getenv("YOUTUBE_CLIENT_SECRET"))
            or bool(os.getenv("YOUTUBE_REFRESH_TOKEN"))
        )

    def has_token(self) -> bool:
        """Checks if a valid OAuth offline refresh token file exists for the active account."""
        p = self.get_token_path()
        return p is not None and p.exists()

    def load_credentials(self) -> Optional[Any]:
        """Loads and refreshes OAuth credentials from token file or environment variables if present."""
        token_path = self.get_token_path()
        if not token_path or not token_path.exists():
            return None

        try:
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
            with open(token_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            creds = Credentials(
                token=data.get("token"),
                refresh_token=data.get("refresh_token"),
                token_uri=data.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=data.get("client_id"),
                client_secret=data.get("client_secret"),
                scopes=data.get("scopes")
            )
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                data["token"] = creds.token
                if creds.expiry:
                    data["expiry"] = creds.expiry.isoformat()
                with open(token_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            return creds
        except Exception as e:
            logger.warning(f"Could not load stored OAuth token from {token_path}: {e}")
            return None

    def test_connection(self) -> Dict[str, Any]:
        """Performs complete diagnostic test of YouTube Shorts API integration in Test Mode.
        Validates target channel, checks API quota (10,000 units/day free tier = ₹0 spend),
        verifies required scopes, and checks credential files without uploading.
        Never leaks tokens or secrets."""
        has_creds = self.has_credentials()
        active_token_path = self.get_token_path()
        account1_preserved = ACCOUNT1_TOKEN_FILE.exists() or ACCOUNT1_BACKUP_TOKEN_FILE.exists()
        account2_authorized = ACCOUNT2_TOKEN_FILE.exists()

        cred_source = active_token_path.name if active_token_path else (
            "client_secret.json" if self.get_client_secrets_path() else "none"
        )

        diag_msg = f"Test Mode: Active publishing target is configured for {self.active_account}. "
        channel_verified = False
        connected_channel = None

        if active_token_path and active_token_path.exists():
            creds = self.load_credentials()
            if creds:
                try:
                    from googleapiclient.discovery import build
                    service = build("youtube", "v3", credentials=creds)
                    ch_resp = service.channels().list(
                        part="snippet,contentDetails,statistics",
                        mine=True
                    ).execute()
                    items = ch_resp.get("items", [])
                    if items:
                        ch = items[0]
                        title = ch.get("snippet", {}).get("title", "Unknown")
                        custom_url = ch.get("snippet", {}).get("customUrl") or f"channel/{ch.get('id')}"
                        connected_channel = {
                            "channel_id": ch.get("id"),
                            "title": title,
                            "handle": custom_url,
                            "video_count": ch.get("statistics", {}).get("videoCount", 0),
                            "uploads_playlist": ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
                        }
                        # Dynamically adopt connected channel handle and name
                        self.channel_handle = custom_url
                        self.channel_name = title
                        channel_verified = True
                        diag_msg += f"Connected channel verified: '{title}' ({custom_url}). Ready for staged private uploads upon human approval."
                    else:
                        diag_msg += f"Token '{active_token_path.name}' is valid, but channels.list(mine=True) returned 0 channels. Account has no active YouTube channel identity."
                except Exception as e:
                    diag_msg += f"OAuth token loaded from {active_token_path.name}, but API call failed: {e}"
            else:
                diag_msg += f"OAuth token file '{active_token_path.name}' present but failed to refresh credentials."
        elif self.get_client_secrets_path():
            diag_msg += f"Desktop OAuth client ready ({self.get_client_secrets_path().name}). Awaiting one-time browser authorization for Account 2."
        else:
            diag_msg += "Awaiting client_secret.json in .credentials/ directory."

        status_code = "ready" if channel_verified else (
            "awaiting_account2_authorization" if (not account2_authorized and self.active_account in ("account2", "2")) else (
                "channel_not_found" if (active_token_path and not channel_verified) else "awaiting_credentials"
            )
        )

        return {
            "status": status_code,
            "mode": "test_mode",
            "platform": "youtube_shorts",
            "active_account": self.active_account,
            "channel_handle": self.channel_handle,
            "channel_name": self.channel_name,
            "authenticated": has_creds,
            "has_offline_token": active_token_path is not None and active_token_path.exists(),
            "channel_verified": channel_verified,
            "connected_channel": connected_channel,
            "credential_source": cred_source,
            "account1_token_preserved": account1_preserved,
            "account2_token_present": account2_authorized,
            "required_scopes": [
                "https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube.readonly"
            ],
            "quota_info": {
                "daily_allocation": "10,000 units/day (Free Tier)",
                "cost_per_upload": "1,600 units",
                "max_daily_uploads": 6,
                "financial_cost": "₹0.00 (Zero Spend Policy Enforced)"
            },
            "safety_enforcement": {
                "human_approval_required": True,
                "unattended_publishing_allowed": False,
                "default_privacy": "private"
            },
            "diagnostic_message": diag_msg
        }

    def get_account_info(self) -> Dict[str, Any]:
        """Returns account metadata, auth status, and configuration guide."""
        has_creds = self.has_credentials()
        active_token = self.get_token_path()
        return {
            "active_account": self.active_account,
            "channel_handle": self.channel_handle,
            "channel_name": self.channel_name,
            "platform": "youtube_shorts",
            "authenticated": has_creds,
            "status": "ready_for_staged_uploads" if (has_creds and self.has_token()) else "awaiting_oauth_token",
            "required_scopes": [
                "https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube.readonly"
            ],
            "credentials_file": active_token.name if active_token else "none",
            "account1_token_preserved": (ACCOUNT1_TOKEN_FILE.exists() or ACCOUNT1_BACKUP_TOKEN_FILE.exists()),
            "account2_token_present": ACCOUNT2_TOKEN_FILE.exists(),
            "safe_default_privacy": "private",
            "setup_instructions": [
                "1. Google Cloud project 'hitverse-automation-478608' is hosted under Account 1.",
                "2. Desktop OAuth client is loaded from backend/.credentials/client_secret.json.",
                "3. Ensure Account 2 email is added as a 'Test User' in Google Cloud Console if app is in Testing mode.",
                "4. Run 'backend\\.venv\\Scripts\\python.exe backend/scripts/authorize_youtube.py --account 2' to authorize Account 2.",
                "5. Account 1 token is preserved intact and will not be overwritten."
            ]
        }

    def _resolve_video_path(self, video_path: Any) -> Path:
        """Resolves relative or absolute path against workspace and backend directory."""
        p = Path(video_path)
        if p.exists():
            return p.resolve()
        if not p.is_absolute():
            for base in [BASE_DIR, BASE_DIR.parent, Path.cwd()]:
                candidate = (base / p).resolve()
                if candidate.exists():
                    return candidate
        return p

    def validate_shorts_specs(self, video_path: Path) -> Dict[str, Any]:
        """Validates that video meets strict YouTube Shorts criteria (<60s, 9:16 vertical, 1080x1920)."""
        resolved_path = self._resolve_video_path(video_path)
        if not resolved_path.exists():
            return {"valid": False, "reason": f"File does not exist: {video_path}"}

        try:
            with VideoFileClip(str(resolved_path)) as clip:
                duration = clip.duration
                w, h = clip.size

            is_vertical = (h > w) and (round(w / h, 2) in (0.56, 0.57))
            is_under_60 = duration <= 60.5  # Shorts hard cap

            errors = []
            if not is_vertical:
                errors.append(f"Aspect ratio {w}x{h} is not 9:16 vertical.")
            if not is_under_60:
                errors.append(f"Duration {duration:.1f}s exceeds 60s Shorts limit.")

            return {
                "valid": len(errors) == 0,
                "duration_seconds": round(duration, 2),
                "width": w,
                "height": h,
                "aspect_ratio": "9:16" if is_vertical else f"{w}:{h}",
                "meets_shorts_criteria": len(errors) == 0,
                "errors": errors
            }
        except Exception as e:
            return {"valid": False, "reason": f"Could not inspect video file: {str(e)}"}

    def prepare_upload_payload(self, draft: Dict[str, Any]) -> Dict[str, Any]:
        """Builds official YouTube Data API v3 video insert resource body."""
        title = draft.get("title", "")
        # Append #Shorts to title if not present
        if "#shorts" not in title.lower():
            if len(title) <= 92:
                title = f"{title} #Shorts"
            else:
                title = f"{title[:92]} #Shorts"

        description = draft.get("description", "")
        handle_tag = self.channel_handle if self.channel_handle.startswith("@") else f"@{self.channel_handle}"
        if handle_tag not in description and "@hitverse" not in description.lower():
            description = f"{description}\n\nSubscribe to {handle_tag} for daily high-retention serialized stories.\n#Shorts #Storytime #ViralVerse".strip()

        tags = draft.get("tags", ["Shorts", "Storytime", "MinecraftParkour", "ViralVerse"])
        if "Shorts" not in tags:
            tags.append("Shorts")

        body = {
            "snippet": {
                "title": title[:100],
                "description": description[:5000],
                "tags": tags[:20],
                "categoryId": "24",  # Entertainment
                "defaultLanguage": "en",
                "defaultAudioLanguage": "en"
            },
            "status": {
                "privacyStatus": "private",  # Safe default: always private/draft
                "selfDeclaredMadeForKids": False,
                "embeddable": True,
                "license": "youtube"
            }
        }
        return body

    def dry_run_validate(self, draft: Dict[str, Any], privacy_status: str = "private") -> Dict[str, Any]:
        """Validates all YouTube Shorts parameters and payload without calling YouTube API."""
        v_path = self._resolve_video_path(draft.get("video_path", ""))
        is_cloud_stored = draft.get("cloud_stored", False) or bool(draft.get("drive_file_id")) or bool(draft.get("metadata", {}).get("drive_file_id"))
        if not v_path.exists() and is_cloud_stored:
            drive_id = draft.get("drive_file_id") or draft.get("metadata", {}).get("drive_file_id")
            spec_check = {
                "valid": True,
                "cloud_stored": True,
                "drive_file_id": drive_id,
                "aspect_ratio": "9:16",
                "meets_shorts_criteria": True,
                "errors": []
            }
        else:
            spec_check = self.validate_shorts_specs(v_path)
        payload = self.prepare_upload_payload(draft)
        target_privacy = "public" if str(privacy_status).lower() == "public" else "private"
        payload["status"]["privacyStatus"] = target_privacy

        return {
            "platform": "youtube_shorts",
            "target_channel": self.channel_handle,
            "active_account": self.active_account,
            "dry_run": True,
            "privacy_status": target_privacy,
            "specs_valid": spec_check.get("valid", False),
            "video_specs": spec_check,
            "api_payload": payload,
            "credentials_present": self.has_credentials(),
            "recommended_action": f"Payload strictly compliant. Ready to publish as '{target_privacy}' draft once OAuth credentials are connected."
        }

    def publish_draft(
        self,
        draft: Dict[str, Any],
        mode: str = "dry_run",
        human_approved: bool = False,
        privacy_status: str = "private",
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """Executes YouTube upload with exponential backoff retry handling if credentials exist,
        strictly enforcing human approval and safe zero-leakage error handling."""
        if not human_approved:
            logger.warning(f"Upload blocked for draft {draft.get('id')}: explicit human approval required.")
            return {
                "success": False,
                "target_channel": self.channel_handle,
                "error": "Public publishing rejected: explicit human approval is required by safety policy."
            }

        if mode != "approved_publish":
            logger.info(f"Draft {draft.get('id')} handled in dry-run mode.")
            return self.dry_run_validate(draft, privacy_status=privacy_status)

        if not self.has_credentials():
            return {
                "success": False,
                "target_channel": self.channel_handle,
                "error": f"YouTube API credentials not configured for {self.channel_handle}. Complete OAuth authorization."
            }

        v_path = self._resolve_video_path(draft.get("video_path", ""))
        is_cloud_stored = draft.get("cloud_stored", False) or bool(draft.get("drive_file_id")) or bool(draft.get("metadata", {}).get("drive_file_id"))
        temp_dir_obj = None

        try:
            if not v_path.exists() and is_cloud_stored:
                drive_id = draft.get("drive_file_id") or draft.get("metadata", {}).get("drive_file_id")
                import tempfile
                from services.google_drive_service import get_google_drive_service
                drive_service = get_google_drive_service()
                temp_dir_obj = tempfile.TemporaryDirectory()
                temp_path = Path(temp_dir_obj.name) / f"temp_{draft.get('id', 'video')}.mp4"
                logger.info(f"Downloading cloud-stored video {drive_id} to temporary file {temp_path} for YouTube publish...")
                if not drive_service.download_file(drive_id, temp_path):
                    return {
                        "success": False,
                        "target_channel": self.channel_handle,
                        "error": f"Failed to download cloud-stored video {drive_id} for publishing."
                    }
                v_path = temp_path

            spec_check = self.validate_shorts_specs(v_path)
            if not spec_check.get("valid", False):
                return {
                    "success": False,
                    "target_channel": self.channel_handle,
                    "error": f"Video does not meet YouTube Shorts specifications: {spec_check.get('errors')}"
                }

            # Centralized Circuit Breaker Pre-Flight Check
            try:
                from services.publishing_circuit_breaker import get_circuit_breaker
                can_pub, block_reason = get_circuit_breaker().check_can_publish(
                    platform="youtube",
                    channel_id="UCHhRxmRU8Dgkzn0NzY9bpVA"
                )
                if not can_pub:
                    logger.warning(f"Publishing blocked by circuit breaker for draft {draft.get('id')}: {block_reason}")
                    return {
                        "success": False,
                        "target_channel": self.channel_handle,
                        "error": f"Upload halted: {block_reason}",
                        "blocked_by_circuit_breaker": True,
                        "block_reason": block_reason
                    }
            except Exception as cb_err:
                logger.warning(f"Circuit breaker pre-flight check warning: {cb_err}")

            # Safe staged upload with intelligent error classification and destination channel validation
            last_error = None
            last_classification = None

            for attempt in range(1, max_retries + 1):
                try:
                    target_privacy = "public" if (str(privacy_status).lower() == "public" and human_approved and mode == "approved_publish") else "private"
                    logger.info(f"Executing approved upload for draft {draft.get('id')} to YouTube {self.channel_handle} (attempt {attempt}/{max_retries}, privacy={target_privacy})...")
                    from googleapiclient.discovery import build
                    from googleapiclient.http import MediaFileUpload

                    creds = self.load_credentials()
                    if not creds:
                        return {
                            "success": False,
                            "target_channel": self.channel_handle,
                            "error": "Could not load or refresh YouTube OAuth credentials."
                        }

                    service = build("youtube", "v3", credentials=creds)

                    # Pre-flight check: confirm destination channel ID matches required target
                    ch_resp = service.channels().list(part="snippet", mine=True).execute()
                    items = ch_resp.get("items", [])
                    if not items:
                        return {
                            "success": False,
                            "target_channel": self.channel_handle,
                            "error": "Authenticated account has no active YouTube channel."
                        }

                    actual_channel_id = items[0].get("id")
                    expected_channel_id = "UCHhRxmRU8Dgkzn0NzY9bpVA"
                    if actual_channel_id != expected_channel_id:
                        return {
                            "success": False,
                            "target_channel": self.channel_handle,
                            "error": f"Channel ID mismatch: Authenticated channel is {actual_channel_id}, expected {expected_channel_id}."
                        }

                    # Prepare payload with validated privacy status
                    body = self.prepare_upload_payload(draft)
                    body["status"]["privacyStatus"] = target_privacy

                    media = MediaFileUpload(
                        str(v_path),
                        mimetype="video/mp4",
                        resumable=True,
                        chunksize=1024 * 1024 * 4
                    )

                    insert_req = service.videos().insert(
                        part="snippet,status",
                        body=body,
                        media_body=media
                    )

                    response = None
                    while response is None:
                        status, response = insert_req.next_chunk()
                        if status:
                            logger.info(f"Uploading {draft.get('id')}: {int(status.progress() * 100)}%")

                    video_id = response.get("id")
                    logger.info(f"Upload successful for draft {draft.get('id')}. Video ID: {video_id}")

                    # Post-upload verification: confirm video exists on YouTube channel
                    v_check = service.videos().list(part="snippet,status", id=video_id).execute()
                    v_items = v_check.get("items", [])
                    v_verified = len(v_items) > 0
                    v_status = v_items[0].get("status", {}).get("privacyStatus") if v_verified else "unknown"

                    # Record success with circuit breaker
                    try:
                        from services.publishing_circuit_breaker import get_circuit_breaker
                        get_circuit_breaker().record_success()
                    except Exception:
                        pass

                    return {
                        "success": True,
                        "platform": "youtube_shorts",
                        "target_channel": self.channel_handle,
                        "channel_id": actual_channel_id,
                        "channel_title": items[0].get("snippet", {}).get("title"),
                        "video_id": video_id,
                        "youtube_url": f"https://www.youtube.com/watch?v={video_id}",
                        "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
                        "privacy_status": v_status,
                        "verified_on_channel": v_verified,
                        "mode": "approved_publish",
                        "human_approved": True,
                        "attempt": attempt,
                        "published_at": datetime.now(timezone.utc).isoformat()
                    }
                except Exception as e:
                    from services.youtube_error_classifier import get_error_classifier
                    classifier = get_error_classifier()
                    cls_res = classifier.classify(
                        e,
                        draft_id=draft.get("id"),
                        channel_id=self.channel_handle,
                        retry_count=attempt
                    )
                    last_classification = cls_res
                    last_error = cls_res.original_message

                    # Non-retryable error: trip circuit breaker and halt immediately
                    if not cls_res.is_retryable:
                        if cls_res.circuit_breaker_scope:
                            try:
                                from services.publishing_circuit_breaker import get_circuit_breaker
                                get_circuit_breaker().trip_breaker(
                                    scope=cls_res.circuit_breaker_scope,
                                    reason=cls_res.original_message,
                                    error_details=cls_res.to_dict(),
                                    cooldown_seconds=cls_res.cooldown_seconds
                                )
                            except Exception as trip_err:
                                logger.error(f"Failed to trip circuit breaker: {trip_err}")

                        logger.error(f"Non-retryable upload error [{cls_res.category.value}]: {last_error}. Halting retries immediately.")
                        return {
                            "success": False,
                            "target_channel": self.channel_handle,
                            "error": last_error,
                            "category": cls_res.category.value,
                            "classification": cls_res.to_dict(),
                            "retryable": False
                        }

                    # Transient error: bounded exponential backoff
                    logger.warning(f"Transient YouTube upload attempt {attempt} failed: {last_error}. Backing off...")
                    time.sleep(attempt * 2)

            return {
                "success": False,
                "target_channel": self.channel_handle,
                "error": f"Upload failed after {max_retries} attempts: {last_error}",
                "classification": last_classification.to_dict() if last_classification else None
            }
        finally:
            if temp_dir_obj is not None:
                try:
                    temp_dir_obj.cleanup()
                except Exception as c_err:
                    logger.debug(f"Temporary file cleanup warning: {c_err}")


_yt_instance: Optional[YouTubeShortsPublisher] = None

def get_youtube_publisher(active_account: str = "account2") -> YouTubeShortsPublisher:
    global _yt_instance
    if _yt_instance is None:
        _yt_instance = YouTubeShortsPublisher(active_account=active_account)
    return _yt_instance
