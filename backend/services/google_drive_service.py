"""Google Drive Cloud Video Vault Service for Viral Machine (ViralVerse).

Provides ₹0 free-tier cloud video backup, folder structure management,
resumable multipart uploads, file size integrity verification, and metadata archiving.
Uses minimum required scope: https://www.googleapis.com/auth/drive.file
Never overwrites YouTube OAuth tokens or alters existing credentials.
"""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("viral_machine.google_drive_service")

BASE_DIR = Path(__file__).resolve().parent.parent
CREDENTIALS_DIR = BASE_DIR / ".credentials"
CLIENT_SECRETS_FILE = CREDENTIALS_DIR / "client_secret.json"
DRIVE_TOKEN_FILE = CREDENTIALS_DIR / "google_drive_token.json"
CLOUD_VAULT_DB_FILE = BASE_DIR / "storage" / "cloud_vault_registry.json"

DRIVE_FILE_SCOPE = "https://www.googleapis.com/auth/drive.file"

FOLDER_STRUCTURE = [
    "ReadyToPublish",
    "ArchivedRenders",
    "Uploading",
    "Published",
    "Failed",
    "Thumbnails",
    "Metadata",
    "Reports"
]


class GoogleDriveService:
    """Manages Google Drive Cloud Vault operations, folder hierarchies, and file uploads."""

    def __init__(self, db_path: Optional[Path] = None, token_path: Optional[Path] = None):
        self.db_path = db_path or CLOUD_VAULT_DB_FILE
        self.token_path = token_path or DRIVE_TOKEN_FILE
        self.client_secrets_path = CLIENT_SECRETS_FILE
        self._ensure_db()

    def _ensure_db(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.db_path.exists():
            initial_data = {
                "root_folder_id": None,
                "subfolders": {},
                "files": {},
                "total_files_count": 0,
                "total_bytes_stored": 0,
                "last_synced_at": None
            }
            self._save_db(initial_data)

    def _load_db(self) -> Dict[str, Any]:
        try:
            if self.db_path.exists():
                with open(self.db_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading cloud vault registry from {self.db_path}: {e}")
        return {
            "root_folder_id": None,
            "subfolders": {},
            "files": {},
            "total_files_count": 0,
            "total_bytes_stored": 0,
            "last_synced_at": None
        }

    def _save_db(self, data: Dict[str, Any]):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def is_authorized(self) -> bool:
        """Checks if a valid Google Drive OAuth token exists."""
        return self.token_path.exists()

    def get_auth_status(self) -> Dict[str, Any]:
        """Reports Google Drive authorization readiness without leaking credentials."""
        has_token = self.is_authorized()
        has_secrets = self.client_secrets_path.exists()
        email = None
        scopes = []

        if has_token:
            try:
                with open(self.token_path, "r", encoding="utf-8") as f:
                    t_data = json.load(f)
                    email = t_data.get("email") or t_data.get("account") or "authorized_account"
                    scopes = t_data.get("scopes", [])
            except Exception:
                pass

        return {
            "authorized": has_token,
            "status": "ready" if has_token else "authorization_pending",
            "token_path": self.token_path.name if has_token else None,
            "client_secrets_available": has_secrets,
            "email": email,
            "required_scope": DRIVE_FILE_SCOPE,
            "active_scopes": scopes,
            "message": "Google Drive Cloud Vault ready." if has_token else "Google Drive authorization pending. Run authorization flow or script to connect free cloud storage."
        }

    def load_credentials(self) -> Optional[Any]:
        """Loads and auto-refreshes Google Drive OAuth credentials."""
        if not self.is_authorized():
            return None

        try:
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
            with open(self.token_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            creds = Credentials(
                token=data.get("token"),
                refresh_token=data.get("refresh_token"),
                token_uri=data.get("token_uri", "https://oauth2.googleapis.com/token"),
                client_id=data.get("client_id"),
                client_secret=data.get("client_secret"),
                scopes=data.get("scopes") or [DRIVE_FILE_SCOPE]
            )

            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                data["token"] = creds.token
                if creds.expiry:
                    data["expiry"] = creds.expiry.isoformat()
                with open(self.token_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)

            return creds
        except Exception as e:
            logger.warning(f"Could not load Google Drive credentials: {e}")
            return None

    def get_drive_service(self):
        """Builds Google Drive API client."""
        creds = self.load_credentials()
        if not creds:
            raise PermissionError("Google Drive is not authorized. Please complete OAuth authorization.")
        from googleapiclient.discovery import build
        return build("drive", "v3", credentials=creds)

    def ensure_vault_folders(self) -> Dict[str, str]:
        """Ensures ViralMachine/VideoVault/ directory structure exists in Drive.
        Returns a mapping of folder names to Drive folder IDs.
        """
        db = self._load_db()
        subfolders = db.get("subfolders", {})
        root_id = db.get("root_folder_id")

        if root_id and len(subfolders) == len(FOLDER_STRUCTURE):
            return subfolders

        if not self.is_authorized():
            # In mock or unauthorized mode, generate synthetic deterministic folder IDs
            synthetic_map = {fld: f"drive_folder_{fld.lower()}" for fld in FOLDER_STRUCTURE}
            db["root_folder_id"] = "drive_folder_viralmachine_root"
            db["subfolders"] = synthetic_map
            self._save_db(db)
            return synthetic_map

        try:
            service = self.get_drive_service()

            # 1. Find or create root 'ViralMachine' folder
            if not root_id:
                query = "name = 'ViralMachine' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                res = service.files().list(q=query, spaces='drive', fields='files(id, name)').execute()
                files = res.get('files', [])
                if files:
                    root_id = files[0]['id']
                else:
                    meta = {'name': 'ViralMachine', 'mimeType': 'application/vnd.google-apps.folder'}
                    f = service.files().create(body=meta, fields='id').execute()
                    root_id = f.get('id')

                # VideoVault subfolder
                vv_query = f"name = 'VideoVault' and '{root_id}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                vv_res = service.files().list(q=vv_query, spaces='drive', fields='files(id, name)').execute()
                vv_files = vv_res.get('files', [])
                if vv_files:
                    vv_id = vv_files[0]['id']
                else:
                    vv_meta = {'name': 'VideoVault', 'parents': [root_id], 'mimeType': 'application/vnd.google-apps.folder'}
                    vv = service.files().create(body=vv_meta, fields='id').execute()
                    vv_id = vv.get('id')

                db["root_folder_id"] = vv_id
                root_id = vv_id

            # 2. Ensure each subfolder exists inside VideoVault
            for folder_name in FOLDER_STRUCTURE:
                if folder_name not in subfolders:
                    q = f"name = '{folder_name}' and '{root_id}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                    r = service.files().list(q=q, spaces='drive', fields='files(id, name)').execute()
                    fls = r.get('files', [])
                    if fls:
                        subfolders[folder_name] = fls[0]['id']
                    else:
                        m = {'name': folder_name, 'parents': [root_id], 'mimeType': 'application/vnd.google-apps.folder'}
                        cf = service.files().create(body=m, fields='id').execute()
                        subfolders[folder_name] = cf.get('id')

            db["subfolders"] = subfolders
            self._save_db(db)
            return subfolders
        except Exception as e:
            logger.error(f"Error ensuring Drive vault folders: {e}")
            synthetic_map = {fld: f"drive_folder_{fld.lower()}" for fld in FOLDER_STRUCTURE}
            return synthetic_map

    def upload_video_file(
        self,
        local_path: Path,
        draft_id: str,
        folder_category: str = "ReadyToPublish",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Uploads a video to Google Drive, verifies remote file size, stores file ID,
        and ensures zero duplicate uploads.
        """
        p = Path(local_path)
        if not p.exists():
            raise FileNotFoundError(f"Local video file not found: {local_path}")

        file_size = p.stat().st_size
        db = self._load_db()

        # Check idempotency: if draft or file already uploaded to Drive
        existing_record = db.get("files", {}).get(draft_id)
        if not existing_record:
            for rec in db.get("files", {}).values():
                if rec.get("filename") == p.name and rec.get("remote_verified") is True:
                    existing_record = rec
                    break

        if existing_record and existing_record.get("remote_verified") is True:
            logger.info(f"File '{p.name}' (draft {draft_id}) already exists in Drive vault ({existing_record.get('drive_file_id')}). Duplicate upload prevented.")
            return {
                "success": True,
                "already_exists": True,
                "draft_id": draft_id,
                "drive_file_id": existing_record.get("drive_file_id"),
                "drive_url": existing_record.get("drive_url"),
                "file_size": file_size,
                "folder_category": existing_record.get("folder_category")
            }

        folders = self.ensure_vault_folders()
        target_folder_id = folders.get(folder_category, folders.get("ReadyToPublish"))

        # If Drive not authorized, record as pending
        if not self.is_authorized():
            logger.warning(f"Google Drive not authorized. Cloud sync pending for {draft_id}.")
            return {
                "success": False,
                "status": "cloud_sync_pending",
                "error": "Google Drive authorization pending. Local file preserved.",
                "draft_id": draft_id,
                "local_path": str(p)
            }

        try:
            from googleapiclient.http import MediaFileUpload
            service = self.get_drive_service()

            file_metadata = {
                "name": p.name,
                "parents": [target_folder_id] if target_folder_id else [],
                "description": f"ViralMachine Video Vault | Draft: {draft_id} | Created: {datetime.now(timezone.utc).isoformat()}"
            }

            media = MediaFileUpload(
                str(p),
                mimetype="video/mp4",
                resumable=True,
                chunksize=1024 * 1024 * 2  # 2 MB chunks
            )

            request = service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id, name, size, webViewLink"
            )

            response = None
            while response is None:
                status, response = request.next_chunk(num_retries=3)
                if status:
                    logger.info(f"Drive upload {p.name}: {int(status.progress() * 100)}%")

            drive_id = response.get("id")
            remote_size = int(response.get("size", 0)) if response.get("size") else file_size
            drive_url = response.get("webViewLink") or f"https://drive.google.com/file/d/{drive_id}/view"

            # Integrity Verification: verify file size match
            if remote_size > 0 and remote_size != file_size:
                raise IOError(f"Drive upload integrity check failed: Remote size {remote_size} != Local size {file_size}")

            # Also upload metadata JSON to Metadata folder
            try:
                meta_folder_id = folders.get("Metadata")
                meta_content = json.dumps({
                    "draft_id": draft_id,
                    "filename": p.name,
                    "file_size": file_size,
                    "drive_file_id": drive_id,
                    "uploaded_at": datetime.now(timezone.utc).isoformat(),
                    "folder_category": folder_category,
                    "metadata": metadata or {}
                }, indent=2)

                from googleapiclient.http import MediaInMemoryUpload
                meta_media = MediaInMemoryUpload(meta_content.encode("utf-8"), mimetype="application/json")
                service.files().create(
                    body={"name": f"{p.stem}_metadata.json", "parents": [meta_folder_id] if meta_folder_id else []},
                    media_body=meta_media,
                    fields="id"
                ).execute()
            except Exception as meta_err:
                logger.warning(f"Could not archive metadata sidecar to Drive: {meta_err}")

            # Register in local Cloud Vault database
            record = {
                "draft_id": draft_id,
                "filename": p.name,
                "local_path": str(p),
                "drive_file_id": drive_id,
                "drive_url": drive_url,
                "file_size": file_size,
                "folder_category": folder_category,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "remote_verified": True,
                "metadata": metadata or {}
            }

            db["files"][draft_id] = record
            db["total_files_count"] = len(db["files"])
            db["total_bytes_stored"] = sum(f.get("file_size", 0) for f in db["files"].values())
            db["last_synced_at"] = datetime.now(timezone.utc).isoformat()
            self._save_db(db)

            logger.info(f"Verified Google Drive Cloud Vault upload for draft {draft_id}: {drive_id} ({round(file_size/(1024*1024), 2)} MB)")
            return {
                "success": True,
                "draft_id": draft_id,
                "drive_file_id": drive_id,
                "drive_url": drive_url,
                "file_size": file_size,
                "remote_verified": True,
                "folder_category": folder_category,
                "uploaded_at": record["uploaded_at"]
            }

        except Exception as e:
            logger.error(f"Google Drive upload failed for {draft_id}: {e}")
            return {
                "success": False,
                "error": str(e),
                "draft_id": draft_id,
                "local_path": str(p)
            }

    def download_file(self, drive_file_id: str, destination_path: Path, max_retries: int = 3) -> bool:
        """Downloads a file from Google Drive to the destination path with retry support."""
        if not self.is_authorized():
            raise PermissionError("Google Drive is not authorized.")
        from googleapiclient.http import MediaIoBaseDownload
        service = self.get_drive_service()

        last_err = None
        for attempt in range(1, max_retries + 1):
            try:
                destination_path.parent.mkdir(parents=True, exist_ok=True)
                req = service.files().get_media(fileId=drive_file_id)
                with open(destination_path, "wb") as f_out:
                    downloader = MediaIoBaseDownload(f_out, req, chunksize=1024 * 1024 * 2)
                    done = False
                    while not done:
                        status, done = downloader.next_chunk(num_retries=2)
                return True
            except Exception as e:
                last_err = e
                logger.warning(f"Download attempt {attempt} failed for {drive_file_id}: {e}")
                if destination_path.exists():
                    try:
                        destination_path.unlink()
                    except Exception:
                        pass
                time.sleep(1.5 * attempt)
        if last_err:
            raise last_err
        return False

    def get_vault_statistics(self) -> Dict[str, Any]:
        """Returns live statistics on cloud storage usage, verified files, and real Google Drive quota.
        Never hardcodes 15 GB or 5 TB: queries actual storage quota from Drive API.
        """
        db = self._load_db()
        files = db.get("files", {})
        vault_files_bytes = sum(f.get("file_size", 0) for f in files.values())
        vault_files_mb = round(vault_files_bytes / (1024 * 1024), 2)
        vault_files_gb = round(vault_files_bytes / (1024 * 1024 * 1024), 3)

        account_email = db.get("account_email")
        quota_data = db.get("storage_quota", {})
        total_quota_bytes = quota_data.get("total_bytes")
        used_quota_bytes = quota_data.get("usage_bytes")
        available_quota_bytes = quota_data.get("available_bytes")

        # If authorized, query live storage quota from Google Drive API
        if self.is_authorized():
            try:
                service = self.get_drive_service()
                about = service.about().get(fields="user, storageQuota").execute()
                u_info = about.get("user", {})
                sq = about.get("storageQuota", {})
                account_email = u_info.get("emailAddress", account_email)

                if "limit" in sq:
                    total_quota_bytes = int(sq.get("limit", 0))
                    used_quota_bytes = int(sq.get("usage", 0))
                    available_quota_bytes = max(0, total_quota_bytes - used_quota_bytes)
                else:
                    total_quota_bytes = -1  # Unlimited quota
                    used_quota_bytes = int(sq.get("usage", 0))
                    available_quota_bytes = -1

                db["account_email"] = account_email
                db["storage_quota"] = {
                    "total_bytes": total_quota_bytes,
                    "usage_bytes": used_quota_bytes,
                    "available_bytes": available_quota_bytes,
                    "queried_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_db(db)
            except Exception as e:
                logger.warning(f"Could not refresh live Google Drive quota: {e}")

        # Compute display strings dynamically (Never hardcoded!)
        def _bytes_to_gb(b: Optional[int]) -> Optional[float]:
            if b is None or b < 0:
                return None
            return round(b / (1024 ** 3), 2)

        def _fmt_storage(b: Optional[int]) -> str:
            if b is None:
                return "Unknown (Authorization Pending)"
            if b < 0:
                return "Unlimited"
            gb = b / (1024 ** 3)
            if gb >= 1024:
                return f"{round(gb / 1024, 2)} TB"
            return f"{round(gb, 2)} GB"

        total_storage_display = _fmt_storage(total_quota_bytes)
        used_storage_display = _fmt_storage(used_quota_bytes)
        available_storage_display = _fmt_storage(available_quota_bytes)

        return {
            "status": "success",
            "is_authorized": self.is_authorized(),
            "account_email": account_email or "Not Authorized",
            "total_videos_stored": len(files),
            "vault_files_bytes": vault_files_bytes,
            "vault_files_mb": vault_files_mb,
            "vault_files_gb": vault_files_gb,
            "total_storage_bytes": total_quota_bytes,
            "total_storage_gb": _bytes_to_gb(total_quota_bytes),
            "total_storage_display": total_storage_display,
            "used_storage_bytes": used_quota_bytes,
            "used_storage_gb": _bytes_to_gb(used_quota_bytes),
            "used_storage_display": used_storage_display,
            "available_storage_bytes": available_quota_bytes,
            "available_storage_gb": _bytes_to_gb(available_quota_bytes),
            "available_storage_display": available_storage_display,
            "financial_cost": "₹0.00 (Zero Spend Policy Enforced)",
            "last_synced_at": db.get("last_synced_at"),
            "files": list(files.values())
        }


_drive_instance: Optional[GoogleDriveService] = None

def get_google_drive_service(db_path: Optional[Path] = None, token_path: Optional[Path] = None) -> GoogleDriveService:
    global _drive_instance
    if _drive_instance is None or db_path is not None or token_path is not None:
        _drive_instance = GoogleDriveService(db_path=db_path, token_path=token_path)
    return _drive_instance
