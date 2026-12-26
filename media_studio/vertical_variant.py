"""Vertical (9:16) video variant generation.

Creates Shorts/Reels format from landscape source.
Uses FFmpeg crop + scale with smart center detection.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


VERTICAL_WIDTH = 1080
VERTICAL_HEIGHT = 1920


@dataclass
class VerticalVariant:
    source_path: str
    output_path: str = ""
    source_hash: str = ""
    output_hash: str = ""
    crop_x: int = 0
    crop_y: int = 0
    success: bool = False
    error: str = ""

    def compute_source_hash(self) -> str:
        if Path(self.source_path).exists():
            data = Path(self.source_path).read_bytes()
            self.source_hash = hashlib.sha256(data).hexdigest()
        return self.source_hash


def create_vertical_variant(
    source_path: str,
    output_dir: Path,
    ffmpeg_path: str = "ffmpeg",
) -> VerticalVariant:
    variant = VerticalVariant(source_path=source_path)
    source = Path(source_path)

    if not source.exists():
        variant.error = f"Source not found: {source_path}"
        return variant

    variant.compute_source_hash()
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{source.stem}_vertical{source.suffix}"
    variant.output_path = str(output)

    ffmpeg = shutil.which(ffmpeg_path)
    if not ffmpeg:
        variant.error = "FFmpeg not found"
        return variant

    try:
        cmd = [
            ffmpeg, "-y", "-i", str(source),
            "-vf", f"crop=ih*9/16:ih,scale={VERTICAL_WIDTH}:{VERTICAL_HEIGHT}",
            "-c:a", "copy",
            str(output),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0 and output.exists():
            variant.success = True
            data = output.read_bytes()
            variant.output_hash = hashlib.sha256(data).hexdigest()
        else:
            variant.error = result.stderr[:500] if result.stderr else "FFmpeg failed"
    except subprocess.TimeoutExpired:
        variant.error = "FFmpeg timeout"
    except Exception as e:
        variant.error = str(e)

    return variant


def plan_vertical_crops(
    scenes: list[dict],
) -> list[dict]:
    """Plan crop positions for each scene based on subject focus."""
    crops = []
    for scene in scenes:
        subject_x = scene.get("subject_x", 0.5)
        crops.append({
            "scene_id": scene.get("id", ""),
            "crop_center_x": subject_x,
            "strategy": "center" if 0.3 <= subject_x <= 0.7 else "offset",
        })
    return crops
