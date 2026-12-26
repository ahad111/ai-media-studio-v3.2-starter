"""Export pipeline — final video assembly and artifact packaging.

Produces master video, captions, audio, timeline JSON, and checksums.
All artifacts are immutable with content hashes.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class ExportArtifact:
    path: str
    artifact_type: str
    content_hash: str = ""
    size_bytes: int = 0

    def compute_hash(self) -> str:
        if os.path.exists(self.path):
            h = hashlib.sha256()
            with open(self.path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    h.update(chunk)
            self.content_hash = h.hexdigest()
            self.size_bytes = os.path.getsize(self.path)
        return self.content_hash


@dataclass
class ExportManifest:
    run_id: str
    title: str = ""
    duration_s: float = 0.0
    resolution: str = "1920x1080"
    fps: int = 24
    artifacts: list[ExportArtifact] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    manifest_hash: str = ""

    def add_artifact(self, artifact: ExportArtifact) -> None:
        artifact.compute_hash()
        self.artifacts.append(artifact)

    def compute_manifest_hash(self) -> str:
        payload = json.dumps({
            "run_id": self.run_id,
            "title": self.title,
            "artifacts": [
                {"type": a.artifact_type, "hash": a.content_hash}
                for a in sorted(self.artifacts, key=lambda x: x.artifact_type)
            ],
        }, sort_keys=True)
        self.manifest_hash = hashlib.sha256(payload.encode()).hexdigest()
        return self.manifest_hash

    def validate(self) -> list[str]:
        errors = []
        if not self.run_id:
            errors.append("No run_id")
        if not self.title:
            errors.append("No title")
        if not self.artifacts:
            errors.append("No artifacts")
        for a in self.artifacts:
            if not a.content_hash:
                errors.append(f"Artifact {a.artifact_type} has no hash")
            if a.path and not os.path.exists(a.path):
                errors.append(f"Artifact {a.artifact_type} missing: {a.path}")
        if not self.manifest_hash:
            errors.append("Manifest hash not computed")
        return errors

    def to_json(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "title": self.title,
            "duration_s": self.duration_s,
            "resolution": self.resolution,
            "fps": self.fps,
            "manifest_hash": self.manifest_hash,
            "created_at": self.created_at,
            "artifacts": [
                {
                    "type": a.artifact_type,
                    "path": a.path,
                    "hash": a.content_hash,
                    "size_bytes": a.size_bytes,
                }
                for a in self.artifacts
            ],
        }

    def save(self, output_dir: Path) -> str:
        output_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = output_dir / f"export_manifest_{self.run_id}.json"
        manifest_path.write_text(
            json.dumps(self.to_json(), indent=2),
            encoding="utf-8",
        )
        return str(manifest_path)


@dataclass
class TimelineEntry:
    clip_id: str
    scene_index: int
    start_s: float
    end_s: float
    asset_type: str
    asset_hash: str


def build_timeline(clips: list[dict[str, Any]]) -> list[TimelineEntry]:
    entries = []
    t = 0.0
    for i, clip in enumerate(clips):
        dur = clip.get("duration_s", 10.0)
        entries.append(TimelineEntry(
            clip_id=clip.get("id", f"clip-{i}"),
            scene_index=i,
            start_s=t,
            end_s=t + dur,
            asset_type=clip.get("type", "video"),
            asset_hash=clip.get("hash", ""),
        ))
        t += dur
    return entries


def timeline_to_json(entries: list[TimelineEntry]) -> list[dict[str, Any]]:
    return [
        {
            "clip_id": e.clip_id,
            "scene_index": e.scene_index,
            "start_s": e.start_s,
            "end_s": e.end_s,
            "asset_type": e.asset_type,
            "asset_hash": e.asset_hash,
        }
        for e in entries
    ]
