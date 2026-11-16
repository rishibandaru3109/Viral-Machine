"""Centralized YouTube Upload Error Classifier for Viral Machine (ViralVerse).

Classifies YouTube Data API errors into deterministic categories to prevent
wasteful retries, trip appropriate circuit breakers, and enforce channel safety.
"""

from datetime import datetime, timezone
from enum import Enum
import json
import logging
import re
from typing import Any, Dict, Optional

logger = logging.getLogger("viral_machine.youtube_error_classifier")


class ErrorCategory(str, Enum):
    CHANNEL_UPLOAD_LIMIT = "CHANNEL_UPLOAD_LIMIT"
    API_UPLOAD_QUOTA_EXHAUSTED = "API_UPLOAD_QUOTA_EXHAUSTED"
    API_QUOTA_EXHAUSTED = "API_QUOTA_EXHAUSTED"
    AUTH_ERROR = "AUTH_ERROR"
    INVALID_REQUEST = "INVALID_REQUEST"
    UNCERTAIN_UPLOAD = "UNCERTAIN_UPLOAD"
    TRANSIENT_ERROR = "TRANSIENT_ERROR"
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


class UploadErrorClassification:
    """Structured result of YouTube upload error classification."""

    def __init__(
        self,
        category: ErrorCategory,
        is_retryable: bool,
        should_pause_channel: bool,
        should_pause_api: bool,
        circuit_breaker_scope: Optional[str],
        original_status: Optional[int],
        original_reason: Optional[str],
        original_message: str,
        detection_timestamp: str,
        draft_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        retry_count: int = 0,
        recommended_action: str = "",
        cooldown_seconds: Optional[int] = None,
    ):
        self.category = category
        self.is_retryable = is_retryable
        self.should_pause_channel = should_pause_channel
        self.should_pause_api = should_pause_api
        self.circuit_breaker_scope = circuit_breaker_scope
        self.original_status = original_status
        self.original_reason = original_reason
        self.original_message = original_message
        self.detection_timestamp = detection_timestamp
        self.draft_id = draft_id
        self.channel_id = channel_id
        self.retry_count = retry_count
        self.recommended_action = recommended_action
        self.cooldown_seconds = cooldown_seconds

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category.value,
            "is_retryable": self.is_retryable,
            "should_pause_channel": self.should_pause_channel,
            "should_pause_api": self.should_pause_api,
            "circuit_breaker_scope": self.circuit_breaker_scope,
            "original_status": self.original_status,
            "original_reason": self.original_reason,
            "original_message": self.original_message,
            "detection_timestamp": self.detection_timestamp,
            "draft_id": self.draft_id,
            "channel_id": self.channel_id,
            "retry_count": self.retry_count,
            "recommended_action": self.recommended_action,
            "cooldown_seconds": self.cooldown_seconds,
        }


class YouTubeErrorClassifier:
    """Classifies YouTube upload exceptions and API error responses."""

    @staticmethod
    def _parse_error_payload(error: Any) -> tuple[Optional[int], Optional[str], str]:
        """Extracts status code, error reason, and clean message from various error representations."""
        status = None
        reason = None
        message = str(error)

        # Check for Google API HttpError
        if hasattr(error, "resp") and hasattr(error.resp, "status"):
            try:
                status = int(error.resp.status)
            except Exception:
                pass

        if hasattr(error, "content"):
            try:
                content = error.content
                if isinstance(content, bytes):
                    content = content.decode("utf-8")
                data = json.loads(content)
                err_dict = data.get("error", {})
                if isinstance(err_dict, dict):
                    status = status or err_dict.get("code")
                    message = err_dict.get("message", message)
                    errors = err_dict.get("errors", [])
                    if errors and isinstance(errors, list):
                        reason = errors[0].get("reason")
            except Exception:
                pass

        # Try parsing JSON string inside error message
        if not reason:
            match = re.search(r"\{.*\}", message)
            if match:
                try:
                    data = json.loads(match.group(0))
                    err_dict = data.get("error", {})
                    if isinstance(err_dict, dict):
                        status = status or err_dict.get("code")
                        message = err_dict.get("message", message)
                        errors = err_dict.get("errors", [])
                        if errors and isinstance(errors, list):
                            reason = errors[0].get("reason")
                except Exception:
                    pass

        # Parse HTTP status code from text if still missing
        if status is None:
            code_match = re.search(r"\b(4\d\d|5\d\d)\b", message)
            if code_match:
                try:
                    status = int(code_match.group(1))
                except Exception:
                    pass

        # Keyword heuristics for reason if not found in JSON
        msg_lower = message.lower()
        if not reason:
            if "uploadlimitexceeded" in msg_lower or "exceeded the number of videos" in msg_lower:
                reason = "uploadLimitExceeded"
            elif "ratelimitexceeded" in msg_lower or ("quota exceeded" in msg_lower and "video uploads" in msg_lower):
                reason = "rateLimitExceeded"
            elif "quotaexceeded" in msg_lower or "daily quota" in msg_lower:
                reason = "quotaExceeded"
            elif "invalid_grant" in msg_lower or "token has been expired or revoked" in msg_lower:
                reason = "invalid_grant"

        return status, reason, message

    def classify(
        self,
        error: Any,
        draft_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        retry_count: int = 0
    ) -> UploadErrorClassification:
        """Classifies an error and determines exact lifecycle action."""
        now_iso = datetime.now(timezone.utc).isoformat()
        status, reason, raw_msg = self._parse_error_payload(error)
        msg_lower = raw_msg.lower()

        # 1. CHANNEL UPLOAD LIMIT (HTTP 400 uploadLimitExceeded)
        # Message: The user has exceeded the number of videos they may upload.
        if (reason == "uploadLimitExceeded" or
            "uploadlimitexceeded" in msg_lower or
            "exceeded the number of videos" in msg_lower or
            "maximum daily upload limit" in msg_lower):
            logger.warning(f"Classified CHANNEL_UPLOAD_LIMIT for channel {channel_id}: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.CHANNEL_UPLOAD_LIMIT,
                is_retryable=False,
                should_pause_channel=True,
                should_pause_api=False,
                circuit_breaker_scope="CHANNEL_UPLOAD_LIMIT",
                original_status=status or 400,
                original_reason=reason or "uploadLimitExceeded",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Pause publishing on this channel. Wait for channel limit cooldown (typically 12-24 hours).",
                cooldown_seconds=12 * 3600  # Conservative 12-hour default cooldown
            )

        # 2. API UPLOAD QUOTA EXHAUSTED (HTTP 429 rateLimitExceeded)
        # Message: Quota exceeded for quota metric 'Video Uploads' and limit 'Video Uploads per day'
        if (status == 429 or
            reason == "rateLimitExceeded" or
            "ratelimitexceeded" in msg_lower or
            ("quota metric 'video uploads'" in msg_lower and "exceeded" in msg_lower) or
            ("video uploads per day" in msg_lower and "limit" in msg_lower)):
            logger.warning(f"Classified API_UPLOAD_QUOTA_EXHAUSTED: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.API_UPLOAD_QUOTA_EXHAUSTED,
                is_retryable=False,
                should_pause_channel=False,
                should_pause_api=True,
                circuit_breaker_scope="API_UPLOAD_QUOTA_EXHAUSTED",
                original_status=status or 429,
                original_reason=reason or "rateLimitExceeded",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Pause publishing for this Google Cloud API project until midnight Pacific Time (00:00 PST/PDT).",
                cooldown_seconds=24 * 3600
            )

        # 3. API GENERAL QUOTA EXHAUSTED (HTTP 403 quotaExceeded)
        if (reason == "quotaExceeded" or
            "quotaexceeded" in msg_lower or
            (status == 403 and "quota" in msg_lower)):
            logger.warning(f"Classified API_QUOTA_EXHAUSTED: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.API_QUOTA_EXHAUSTED,
                is_retryable=False,
                should_pause_channel=False,
                should_pause_api=True,
                circuit_breaker_scope="API_GENERAL_QUOTA_EXHAUSTED",
                original_status=status or 403,
                original_reason=reason or "quotaExceeded",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Pause affected API operations. Daily API units exhausted.",
                cooldown_seconds=12 * 3600
            )

        # 4. AUTHENTICATION ERRORS (HTTP 401, invalid_grant, token revocation)
        if (status == 401 or
            reason in ("invalid_grant", "unauthorized", "authError") or
            "invalid_grant" in msg_lower or
            "unauthorized" in msg_lower or
            "token has been expired or revoked" in msg_lower or
            "could not load or refresh youtube oauth credentials" in msg_lower):
            logger.error(f"Classified AUTH_ERROR: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.AUTH_ERROR,
                is_retryable=False,
                should_pause_channel=True,
                should_pause_api=True,
                circuit_breaker_scope="AUTHENTICATION_FAILURE",
                original_status=status or 401,
                original_reason=reason or "authError",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Stop publishing and alert operator to re-authenticate OAuth token.",
                cooldown_seconds=None
            )

        # 5. UNCERTAIN UPLOADS (Network timeouts, socket drops during chunk upload)
        uncertain_patterns = [
            "timeout", "timed out", "connection reset", "connection aborted",
            "remote end closed connection", "broken pipe", "ssl: unexpected eof",
            "504 gateway timeout", "502 bad gateway", "server disconnected"
        ]
        if any(p in msg_lower for p in uncertain_patterns):
            logger.warning(f"Classified UNCERTAIN_UPLOAD: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.UNCERTAIN_UPLOAD,
                is_retryable=False,  # NOT directly retryable without verification first!
                should_pause_channel=False,
                should_pause_api=False,
                circuit_breaker_scope="UNKNOWN_UPLOAD_STATE",
                original_status=status or 408,
                original_reason=reason or "networkTimeout",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Verify YouTube channel upload evidence before attempting retry to prevent duplicate upload.",
                cooldown_seconds=300
            )

        # 6. INVALID REQUEST / METADATA ERRORS (HTTP 400 non-limit, duration error, missing file)
        if (status == 400 or
            "invalid" in msg_lower or
            "does not meet youtube shorts specifications" in msg_lower or
            "video file not found" in msg_lower or
            "bad request" in msg_lower):
            logger.warning(f"Classified INVALID_REQUEST for draft {draft_id}: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.INVALID_REQUEST,
                is_retryable=False,
                should_pause_channel=False,
                should_pause_api=False,
                circuit_breaker_scope=None,  # Do not trip circuit breaker for a bad video file
                original_status=status or 400,
                original_reason=reason or "invalidRequest",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Mark draft failed without retry. File or metadata is invalid.",
                cooldown_seconds=None
            )

        # 7. TRANSIENT SERVER ERRORS (HTTP 500, 503)
        if (status in (500, 503) or
            "backend error" in msg_lower or
            "internal server error" in msg_lower or
            "service unavailable" in msg_lower):
            logger.info(f"Classified TRANSIENT_ERROR: {raw_msg}")
            return UploadErrorClassification(
                category=ErrorCategory.TRANSIENT_ERROR,
                is_retryable=(retry_count < 2),  # Bounded to max 2 retries
                should_pause_channel=False,
                should_pause_api=False,
                circuit_breaker_scope="NETWORK_FAILURE" if retry_count >= 2 else None,
                original_status=status or 500,
                original_reason=reason or "backendError",
                original_message=raw_msg,
                detection_timestamp=now_iso,
                draft_id=draft_id,
                channel_id=channel_id,
                retry_count=retry_count,
                recommended_action="Retry with bounded exponential backoff (max 2 attempts).",
                cooldown_seconds=60 * (2 ** retry_count)
            )

        # Fallback: UNKNOWN_ERROR
        return UploadErrorClassification(
            category=ErrorCategory.UNKNOWN_ERROR,
            is_retryable=False,
            should_pause_channel=False,
            should_pause_api=False,
            circuit_breaker_scope="UNKNOWN_UPLOAD_STATE",
            original_status=status,
            original_reason=reason,
            original_message=raw_msg,
            detection_timestamp=now_iso,
            draft_id=draft_id,
            channel_id=channel_id,
            retry_count=retry_count,
            recommended_action="Unknown error. Preserve draft in queue and alert operator.",
            cooldown_seconds=300
        )


_classifier_instance: Optional[YouTubeErrorClassifier] = None

def get_error_classifier() -> YouTubeErrorClassifier:
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = YouTubeErrorClassifier()
    return _classifier_instance
