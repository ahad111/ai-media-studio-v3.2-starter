"""YouTube Data API v3 adapter — private-first upload, disabled by default.

NEVER publishes content publicly without explicit separate owner approval.
All uploads start as privacyStatus=private.
Requires explicit authorization to enable.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class YouTubeError(Exception):
    pass


class UploadState(str, Enum):
    PENDING = "PENDING"
    UPLOADING = "UPLOADING"
    PROCESSING = "PROCESSING"
    PRIVATE = "PRIVATE"
    SCHEDULED = "SCHEDULED"
    PUBLIC = "PUBLIC"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class YouTubeConfig:
    enabled: bool = False
    channel_id: str = ""
    scopes: tuple[str, ...] = (
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    )


@dataclass
class UploadIntent:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    video_path: str = ""
    title: str = ""
    description: str = ""
    tags: list[str] = field(default_factory=list)
    category_id: str = "22"  # People & Blogs
    privacy_status: str = "private"  # ALWAYS starts private
    disclosure_label: bool = True
    content_hash: str = ""
    manifest_hash: str = ""
    channel_id: str = ""
    state: str = UploadState.PENDING.value
    video_id: str | None = None
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def validate(self) -> list[str]:
        errors = []
        if not self.video_path:
            errors.append("No video path")
        if not self.title:
            errors.append("No title")
        if self.privacy_status != "private":
            errors.append("SECURITY: Upload must start as private")
        if not self.disclosure_label:
            errors.append("AI disclosure label must be enabled")
        if not self.content_hash:
            errors.append("No content hash — video not finalized")
        if not self.manifest_hash:
            errors.append("No manifest hash — release not approved")
        if not self.channel_id:
            errors.append("No channel specified")
        return errors


@dataclass
class PublishGate:
    intent_id: str = ""
    video_id: str = ""
    channel_id: str = ""
    manifest_hash: str = ""
    remote_verified: bool = False
    owner_approved: bool = False
    compliance_passed: bool = False
    approval_id: str = ""
    approval_expires: str = ""

    def can_publish(self) -> tuple[bool, list[str]]:
        blockers = []
        if not self.remote_verified:
            blockers.append("Remote state not verified")
        if not self.owner_approved:
            blockers.append("Owner has not approved public release")
        if not self.compliance_passed:
            blockers.append("Compliance check not passed")
        if not self.manifest_hash:
            blockers.append("No manifest hash bound")
        return len(blockers) == 0, blockers


class YouTubeAdapter:
    """Mock adapter — all methods simulate without real API calls.

    Real implementation requires:
    - OAuth2 credentials in vault (not in code/config)
    - Channel verification
    - Resumable upload protocol
    - Processing status polling
    """

    def __init__(self, config: YouTubeConfig | None = None):
        self.config = config or YouTubeConfig()
        self._uploads: dict[str, UploadIntent] = {}
        self._gates: dict[str, PublishGate] = {}

    @property
    def enabled(self) -> bool:
        return self.config.enabled

    def _require_enabled(self):
        if not self.enabled:
            raise YouTubeError(
                "YouTube adapter is DISABLED. Enable requires explicit authorization."
            )

    def create_upload(self, intent: UploadIntent) -> UploadIntent:
        self._require_enabled()
        errors = intent.validate()
        if errors:
            raise YouTubeError(f"Invalid upload intent: {'; '.join(errors)}")

        if intent.id in self._uploads:
            existing = self._uploads[intent.id]
            if existing.content_hash == intent.content_hash:
                return existing
            raise YouTubeError("IDEMPOTENCY_CONFLICT: content hash mismatch")

        intent.state = UploadState.UPLOADING.value
        self._uploads[intent.id] = intent
        return intent

    def poll_upload(self, intent_id: str) -> UploadIntent:
        self._require_enabled()
        if intent_id not in self._uploads:
            raise YouTubeError("Upload not found")
        intent = self._uploads[intent_id]
        if intent.state == UploadState.UPLOADING.value:
            intent.state = UploadState.PROCESSING.value
            intent.video_id = f"mock-{uuid.uuid4().hex[:11]}"
        elif intent.state == UploadState.PROCESSING.value:
            intent.state = UploadState.PRIVATE.value
        return intent

    def cancel_upload(self, intent_id: str) -> UploadIntent:
        self._require_enabled()
        if intent_id not in self._uploads:
            raise YouTubeError("Upload not found")
        intent = self._uploads[intent_id]
        if intent.state in (UploadState.PUBLIC.value, UploadState.CANCELLED.value):
            raise YouTubeError(f"Cannot cancel upload in state {intent.state}")
        intent.state = UploadState.CANCELLED.value
        return intent

    def request_publish(self, intent_id: str) -> PublishGate:
        self._require_enabled()
        if intent_id not in self._uploads:
            raise YouTubeError("Upload not found")
        intent = self._uploads[intent_id]
        if intent.state != UploadState.PRIVATE.value:
            raise YouTubeError(f"Can only publish from PRIVATE state, got {intent.state}")

        gate = PublishGate(
            intent_id=intent_id,
            video_id=intent.video_id or "",
            channel_id=intent.channel_id,
            manifest_hash=intent.manifest_hash,
        )
        self._gates[intent_id] = gate
        return gate

    def approve_publish(
        self,
        intent_id: str,
        approval_id: str,
        compliance_passed: bool = False,
    ) -> PublishGate:
        self._require_enabled()
        if intent_id not in self._gates:
            raise YouTubeError("No publish gate for this upload")
        gate = self._gates[intent_id]
        gate.owner_approved = True
        gate.approval_id = approval_id
        gate.compliance_passed = compliance_passed
        gate.remote_verified = True
        return gate

    def execute_publish(self, intent_id: str) -> UploadIntent:
        self._require_enabled()
        if intent_id not in self._gates:
            raise YouTubeError("No publish gate — request_publish first")
        gate = self._gates[intent_id]
        can, blockers = gate.can_publish()
        if not can:
            raise YouTubeError(f"Publish blocked: {'; '.join(blockers)}")

        intent = self._uploads[intent_id]
        intent.state = UploadState.PUBLIC.value
        return intent

    def verify_remote_state(self, video_id: str) -> dict[str, Any]:
        self._require_enabled()
        return {
            "video_id": video_id,
            "status": "processed",
            "privacy": "private",
            "disclosure_label": True,
            "mock": True,
        }
