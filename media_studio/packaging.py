"""R10: Packaging + preview — thumbnail, metadata, private preview assembly."""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from media_studio.render import RenderSpec, _ensure_ffmpeg_path, execute_ffmpeg

_ensure_ffmpeg_path()


@dataclass(frozen=True)
class VideoMetadata:
    title: str
    description: str
    tags: tuple[str, ...]
    category: str
    language: str
    duration_ms: int
    clip_count: int
    aspect_ratio: str = "16:9"
    visibility: str = "PRIVATE"
    ai_generated: bool = True
    asset_origin: str = "TEST_PATTERN"
    publish_allowed: bool = False


@dataclass(frozen=True)
class PackageManifest:
    video_path: str | None
    thumbnail_path: str | None
    subtitle_path: str | None
    metadata: VideoMetadata
    disclosure: dict
    compliance_blockers: tuple[str, ...]
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    package_status: str = "PREVIEW_ONLY"


def build_metadata(
    title: str,
    description: str,
    tags: list[str],
    duration_ms: int,
    clip_count: int,
    category: str = "Entertainment",
    language: str = "en",
    asset_origin: str = "TEST_PATTERN",
) -> VideoMetadata:
    return VideoMetadata(
        title=title,
        description=description,
        tags=tuple(tags),
        category=category,
        language=language,
        duration_ms=duration_ms,
        clip_count=clip_count,
        asset_origin=asset_origin,
        publish_allowed=False,
    )


def generate_thumbnail(
    output_path: Path,
    color: str = "0x2C1810",
    width: int = 1280,
    height: int = 720,
    label: str = "PREVIEW",
) -> dict:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"color=c={color}:s={width}x{height}:d=1:r=1",
        "-frames:v", "1",
        str(output_path),
    ]
    result = execute_ffmpeg(cmd, timeout=15)
    return {
        "path": str(output_path),
        "width": width,
        "height": height,
        "label": label,
        "asset_origin": "TEST_PATTERN",
        "success": result["success"],
        "content_hash": result.get("content_hash", ""),
    }


def extract_thumbnail_from_video(
    video_path: Path,
    output_path: Path,
    timestamp: str = "00:00:01",
) -> dict:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-ss", timestamp,
        "-i", str(video_path),
        "-frames:v", "1",
        "-q:v", "2",
        str(output_path),
    ]
    result = execute_ffmpeg(cmd, timeout=15)
    return {
        "path": str(output_path),
        "source": str(video_path),
        "timestamp": timestamp,
        "success": result["success"],
        "content_hash": result.get("content_hash", ""),
    }


def build_package(
    output_dir: Path,
    video_path: Path | None = None,
    thumbnail_path: Path | None = None,
    subtitle_path: Path | None = None,
    metadata: VideoMetadata | None = None,
    disclosure: dict | None = None,
    compliance_blockers: list[str] | None = None,
) -> PackageManifest:
    output_dir.mkdir(parents=True, exist_ok=True)

    pkg_video = None
    if video_path and video_path.exists():
        dst = output_dir / video_path.name
        shutil.copy2(video_path, dst)
        pkg_video = str(dst)

    pkg_thumb = None
    if thumbnail_path and thumbnail_path.exists():
        dst = output_dir / thumbnail_path.name
        shutil.copy2(thumbnail_path, dst)
        pkg_thumb = str(dst)

    pkg_subs = None
    if subtitle_path and subtitle_path.exists():
        dst = output_dir / subtitle_path.name
        shutil.copy2(subtitle_path, dst)
        pkg_subs = str(dst)

    if metadata:
        meta_path = output_dir / "metadata.json"
        meta_dict = {
            "title": metadata.title,
            "description": metadata.description,
            "tags": list(metadata.tags),
            "category": metadata.category,
            "language": metadata.language,
            "duration_ms": metadata.duration_ms,
            "clip_count": metadata.clip_count,
            "aspect_ratio": metadata.aspect_ratio,
            "visibility": metadata.visibility,
            "ai_generated": metadata.ai_generated,
            "asset_origin": metadata.asset_origin,
            "publish_allowed": metadata.publish_allowed,
        }
        meta_path.write_text(json.dumps(meta_dict, indent=2))

    if disclosure:
        disc_path = output_dir / "disclosure.json"
        disc_path.write_text(json.dumps(disclosure, indent=2))

    status = "PREVIEW_ONLY"
    if compliance_blockers:
        status = "BLOCKED"
    elif not video_path:
        status = "NO_VIDEO"

    return PackageManifest(
        video_path=pkg_video,
        thumbnail_path=pkg_thumb,
        subtitle_path=pkg_subs,
        metadata=metadata or build_metadata("Untitled", "", [], 0, 0),
        disclosure=disclosure or {},
        compliance_blockers=tuple(compliance_blockers or []),
        package_status=status,
    )


def verify_package(manifest: PackageManifest) -> dict:
    issues = []

    if not manifest.video_path:
        issues.append("NO_VIDEO")
    elif not Path(manifest.video_path).exists():
        issues.append("VIDEO_MISSING")

    if not manifest.thumbnail_path:
        issues.append("NO_THUMBNAIL")
    elif not Path(manifest.thumbnail_path).exists():
        issues.append("THUMBNAIL_MISSING")

    if manifest.metadata.publish_allowed:
        issues.append("PUBLISH_SHOULD_BE_DISABLED")

    if manifest.metadata.visibility != "PRIVATE":
        issues.append("VISIBILITY_SHOULD_BE_PRIVATE")

    if manifest.compliance_blockers:
        issues.append(f"COMPLIANCE_BLOCKED: {len(manifest.compliance_blockers)} blockers")

    if manifest.metadata.asset_origin == "TEST_PATTERN":
        issues.append("TEST_PATTERN_ONLY")

    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "package_status": manifest.package_status,
        "publish_allowed": False,
    }
