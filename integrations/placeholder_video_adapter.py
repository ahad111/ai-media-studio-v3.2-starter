"""Placeholder video adapter — generates test videos from images using FFmpeg.

Creates scene-appropriate videos with panning/zoom effects using FFmpeg filters.
NOT AI-generated video — clearly marked as placeholder/test pattern.
Bridges gap until FramePack works with more RAM.

Requires: FFmpeg installed and on PATH.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class VideoResult:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    path: str = ""
    width: int = 0
    height: int = 0
    duration_s: float = 0.0
    fps: int = 24
    prompt: str = ""
    source_image: str = ""
    content_hash: str = ""
    is_placeholder: bool = True
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


FFMPEG_SEARCH_PATHS = [
    "ffmpeg",
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe"),
    r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
]

_ffmpeg_bin: str | None = None


def _find_ffmpeg() -> str | None:
    global _ffmpeg_bin
    if _ffmpeg_bin is not None:
        return _ffmpeg_bin
    for path in FFMPEG_SEARCH_PATHS:
        try:
            r = subprocess.run(
                [path, "-version"],
                capture_output=True, text=True, timeout=5,
            )
            if r.returncode == 0:
                _ffmpeg_bin = path
                return path
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue
    return None


def _ffmpeg_available() -> bool:
    return _find_ffmpeg() is not None


def generate_from_image(
    image_path: str,
    duration_s: float = 10.0,
    width: int = 1920,
    height: int = 1080,
    fps: int = 24,
    effect: str = "zoom_in",
    prompt: str = "",
    output_dir: Path | None = None,
) -> VideoResult:
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Source image not found: {image_path}")

    out = output_dir or Path("output/videos")
    out.mkdir(parents=True, exist_ok=True)

    result_id = str(uuid.uuid4())
    filename = f"placeholder_{result_id[:8]}.mp4"
    filepath = out / filename

    total_frames = int(duration_s * fps)

    if effect == "zoom_in":
        vf = (
            f"zoompan=z='min(zoom+0.001,1.3)':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d={total_frames}:s={width}x{height}:fps={fps}"
        )
    elif effect == "pan_right":
        vf = (
            f"zoompan=z='1.2':x='if(eq(on,1),0,x+1)':y='ih/2-(ih/zoom/2)':"
            f"d={total_frames}:s={width}x{height}:fps={fps}"
        )
    elif effect == "pan_left":
        vf = (
            f"zoompan=z='1.2':x='if(eq(on,1),iw,x-1)':y='ih/2-(ih/zoom/2)':"
            f"d={total_frames}:s={width}x{height}:fps={fps}"
        )
    else:
        vf = (
            f"zoompan=z='1':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={total_frames}:s={width}x{height}:fps={fps}"
        )

    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not installed or not on PATH")

    cmd = [
        ffmpeg, "-y",
        "-i", str(image_path),
        "-vf", vf,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-t", str(duration_s),
        str(filepath),
    ]

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {r.stderr[:500]}")

    content_hash = hashlib.sha256(filepath.read_bytes()).hexdigest()

    return VideoResult(
        id=result_id,
        path=str(filepath),
        width=width,
        height=height,
        duration_s=duration_s,
        fps=fps,
        prompt=prompt,
        source_image=image_path,
        content_hash=content_hash,
    )


def generate_test_pattern(
    duration_s: float = 10.0,
    width: int = 1920,
    height: int = 1080,
    fps: int = 24,
    label: str = "PLACEHOLDER",
    output_dir: Path | None = None,
) -> VideoResult:
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not installed or not on PATH")

    out = output_dir or Path("output/videos")
    out.mkdir(parents=True, exist_ok=True)

    result_id = str(uuid.uuid4())
    filename = f"testpattern_{result_id[:8]}.mp4"
    filepath = out / filename

    cmd = [
        ffmpeg, "-y",
        "-f", "lavfi",
        "-i", f"color=c=0x333333:s={width}x{height}:d={duration_s}:r={fps}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        str(filepath),
    ]

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {r.stderr[:500]}")

    content_hash = hashlib.sha256(filepath.read_bytes()).hexdigest()

    return VideoResult(
        id=result_id,
        path=str(filepath),
        width=width,
        height=height,
        duration_s=duration_s,
        fps=fps,
        prompt=label,
        content_hash=content_hash,
    )
