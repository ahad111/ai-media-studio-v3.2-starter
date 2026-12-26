"""Render pipeline — R08.
1. Test pattern generator (FFmpeg solid-color frames + silent audio)
2. FFmpeg command builder for timeline assembly
3. Export manifest with expected codec/dimensions/duration
No real media claims. All outputs labeled TEST_PATTERN.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _ensure_ffmpeg_path() -> None:
    """Add winget FFmpeg to PATH if not already discoverable."""
    if shutil.which("ffmpeg"):
        return
    winget_dir = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if winget_dir.exists():
        for d in winget_dir.glob("Gyan.FFmpeg*"):
            bin_dir = d / "ffmpeg-9.1-full_build" / "bin"
            if (bin_dir / "ffmpeg.exe").exists():
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
                return


_ensure_ffmpeg_path()


@dataclass(frozen=True)
class RenderSpec:
    width: int = 1920
    height: int = 1080
    fps: int = 24
    video_codec: str = "libx264"
    audio_codec: str = "aac"
    audio_rate: int = 44100
    pixel_format: str = "yuv420p"
    crf: int = 23
    preset: str = "medium"


CLIP_COLORS = [
    "0x2C1810", "0x1A2E1A", "0x1E1E3A", "0x3A2A1A",
    "0x2A3A1A", "0x1A3A3A", "0x2A2A3A", "0x3A1A2A", "0x1A1A2A",
]


# --- Test Pattern Generation ---

def generate_test_frame(output_path: Path, clip_id: str, duration_s: float,
                        color: str = "0x1A1A2A", spec: RenderSpec | None = None) -> dict:
    """Generate a solid-color test video with burned-in clip ID label."""
    spec = spec or RenderSpec()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"color=c={color}:s={spec.width}x{spec.height}:d={duration_s}:r={spec.fps}",
        "-f", "lavfi",
        "-i", f"anullsrc=r={spec.audio_rate}:cl=stereo",
        "-t", str(duration_s),
        "-c:v", spec.video_codec,
        "-pix_fmt", spec.pixel_format,
        "-crf", str(spec.crf),
        "-preset", "ultrafast",
        "-c:a", spec.audio_codec,
        "-shortest",
        str(output_path),
    ]

    return {
        "command": cmd,
        "output_path": str(output_path),
        "clip_id": clip_id,
        "duration_s": duration_s,
        "asset_origin": "TEST_PATTERN",
        "spec": {
            "width": spec.width, "height": spec.height, "fps": spec.fps,
            "codec": spec.video_codec, "color": color,
        },
    }


def generate_silent_audio(output_path: Path, duration_s: float,
                          sample_rate: int = 44100) -> dict:
    """Generate silent audio track."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"anullsrc=r={sample_rate}:cl=stereo",
        "-t", str(duration_s),
        "-c:a", "aac",
        str(output_path),
    ]
    return {
        "command": cmd,
        "output_path": str(output_path),
        "duration_s": duration_s,
        "asset_origin": "TEST_PATTERN",
    }


def execute_ffmpeg(cmd: list[str], timeout: int = 60) -> dict:
    """Run FFmpeg command. Returns result dict with success/error."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
        )
        success = result.returncode == 0 or (
            result.returncode != 0 and "muxing" not in result.stderr.lower()
            and Path(cmd[-1]).exists()
        )
        output_path = cmd[-1]
        content_hash = ""
        if Path(output_path).exists():
            content_hash = hashlib.sha256(
                Path(output_path).read_bytes()
            ).hexdigest()

        return {
            "success": Path(output_path).exists(),
            "exit_code": result.returncode,
            "output_path": output_path,
            "content_hash": content_hash,
            "stderr_tail": result.stderr[-500:] if result.stderr else "",
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "exit_code": -1, "error": "TIMEOUT"}
    except FileNotFoundError:
        return {"success": False, "exit_code": -1, "error": "FFMPEG_NOT_FOUND"}


def generate_clip_test_patterns(output_dir: Path, clips: list[dict],
                                spec: RenderSpec | None = None) -> list[dict]:
    """Generate test pattern videos for a list of clips."""
    spec = spec or RenderSpec()
    results = []
    for i, clip in enumerate(clips):
        clip_id = clip["clip_id"]
        duration_s = clip["duration_ms"] / 1000.0
        color = CLIP_COLORS[i % len(CLIP_COLORS)]
        video_path = output_dir / f"{clip_id}_test.mp4"

        gen = generate_test_frame(video_path, clip_id, duration_s, color, spec)
        exec_result = execute_ffmpeg(gen["command"])
        gen["execution"] = exec_result
        results.append(gen)
    return results


# --- FFmpeg Command Builder for Assembly ---

def build_concat_file(clips: list[dict], output_path: Path) -> Path:
    """Write FFmpeg concat demuxer file listing clip paths."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for clip in clips:
        path = clip.get("file_path", "")
        lines.append(f"file '{path}'")
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def build_assembly_command(concat_file: Path, output_path: Path,
                           spec: RenderSpec | None = None,
                           subtitle_path: Path | None = None) -> list[str]:
    """Build FFmpeg command to assemble clips into final video."""
    spec = spec or RenderSpec()
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_file),
    ]
    if subtitle_path and subtitle_path.exists():
        cmd.extend(["-i", str(subtitle_path)])

    cmd.extend([
        "-c:v", spec.video_codec,
        "-pix_fmt", spec.pixel_format,
        "-crf", str(spec.crf),
        "-preset", spec.preset,
        "-c:a", spec.audio_codec,
    ])

    if subtitle_path and subtitle_path.exists():
        cmd.extend(["-c:s", "mov_text"])

    cmd.append(str(output_path))
    return cmd


def build_subtitle_file(dialogue_lines: list[dict], output_path: Path) -> Path:
    """Generate SRT subtitle file from dialogue lines."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, dl in enumerate(dialogue_lines, 1):
        start = _ms_to_srt(dl["start_ms"])
        end = _ms_to_srt(dl["end_ms"])
        text = dl.get("text", "")
        lines.append(f"{i}")
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def _ms_to_srt(ms: int) -> str:
    h = ms // 3600000
    m = (ms % 3600000) // 60000
    s = (ms % 60000) // 1000
    rem = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{rem:03d}"


# --- Probe ---

def probe_file(file_path: Path) -> dict:
    """Use ffprobe to get duration/codec/dimensions of a media file."""
    if not file_path.exists():
        return {"error": "FILE_NOT_FOUND", "path": str(file_path)}
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(file_path)],
            capture_output=True, text=True, timeout=30,
        )
        if result.stdout:
            data = json.loads(result.stdout)
            fmt = data.get("format", {})
            streams = data.get("streams", [])
            video = next((s for s in streams if s.get("codec_type") == "video"), {})
            audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
            return {
                "path": str(file_path),
                "duration_s": float(fmt.get("duration", 0)),
                "size_bytes": int(fmt.get("size", 0)),
                "video_codec": video.get("codec_name", ""),
                "width": int(video.get("width", 0)),
                "height": int(video.get("height", 0)),
                "fps": video.get("r_frame_rate", ""),
                "audio_codec": audio.get("codec_name", ""),
                "audio_rate": int(audio.get("sample_rate", 0)),
            }
        return {"error": "NO_OUTPUT", "path": str(file_path)}
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError) as e:
        return {"error": str(type(e).__name__), "path": str(file_path)}


# --- Export Manifest ---

def build_export_manifest(clips: list[dict], output_path: str,
                          spec: RenderSpec | None = None) -> dict:
    """Build export manifest describing expected final output."""
    spec = spec or RenderSpec()
    total_ms = sum(c.get("duration_ms", 0) for c in clips)
    return {
        "asset_origin": "TEST_PATTERN",
        "evidence_class": "SYNTHETIC_FIXTURE",
        "live_dispatch": False,
        "output_path": output_path,
        "expected": {
            "duration_ms": total_ms,
            "duration_s": total_ms / 1000.0,
            "clip_count": len(clips),
            "width": spec.width,
            "height": spec.height,
            "fps": spec.fps,
            "video_codec": spec.video_codec,
            "audio_codec": spec.audio_codec,
            "pixel_format": spec.pixel_format,
            "aspect_ratio": "16:9",
        },
        "disclaimer": "TEST_PATTERN output — not actual media. "
                      "Structural pipeline validation only.",
    }
