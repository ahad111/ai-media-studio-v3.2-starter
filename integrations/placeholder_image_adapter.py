"""Placeholder image adapter — generates styled test images without ML models.

Creates visually distinct images using PIL with scene-appropriate colors,
text overlays, and gradients. NOT AI-generated — clearly marked as placeholders.
Bridges the gap until FLUX.1/SD works with more RAM.

License: N/A (no model, just PIL drawing)
"""
from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output" / "images"

SCENE_PALETTES = {
    "prairie": {"bg": (139, 119, 80), "sky": (200, 150, 80), "text": (255, 255, 220)},
    "ridge": {"bg": (90, 90, 120), "sky": (60, 60, 100), "text": (220, 220, 255)},
    "valley": {"bg": (60, 100, 60), "sky": (140, 180, 200), "text": (255, 255, 230)},
    "night": {"bg": (20, 20, 40), "sky": (10, 10, 30), "text": (180, 180, 220)},
    "sunset": {"bg": (180, 100, 50), "sky": (220, 130, 60), "text": (255, 240, 200)},
    "default": {"bg": (80, 80, 80), "sky": (120, 120, 140), "text": (255, 255, 255)},
}


@dataclass
class PlaceholderResult:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    path: str = ""
    width: int = 0
    height: int = 0
    prompt: str = ""
    content_hash: str = ""
    is_placeholder: bool = True
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def _detect_scene(prompt: str) -> str:
    prompt_lower = prompt.lower()
    for scene in SCENE_PALETTES:
        if scene in prompt_lower:
            return scene
    if any(w in prompt_lower for w in ["sunset", "dawn", "dusk", "golden"]):
        return "sunset"
    if any(w in prompt_lower for w in ["night", "dark", "moon", "star"]):
        return "night"
    return "default"


def generate_placeholder(
    prompt: str,
    width: int = 1920,
    height: int = 1080,
    scene_hint: str = "",
    output_dir: Path | None = None,
) -> PlaceholderResult:
    if not PIL_AVAILABLE:
        raise RuntimeError("Pillow not installed: pip install Pillow")

    out = output_dir or OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)

    scene = scene_hint or _detect_scene(prompt)
    palette = SCENE_PALETTES.get(scene, SCENE_PALETTES["default"])

    img = Image.new("RGB", (width, height), palette["bg"])
    draw = ImageDraw.Draw(img)

    for y in range(height // 2):
        ratio = y / max(height // 2, 1)
        r = int(palette["sky"][0] * (1 - ratio) + palette["bg"][0] * ratio)
        g = int(palette["sky"][1] * (1 - ratio) + palette["bg"][1] * ratio)
        b = int(palette["sky"][2] * (1 - ratio) + palette["bg"][2] * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    tc = palette["text"]
    try:
        font_large = ImageFont.truetype("arial.ttf", 36)
        font_small = ImageFont.truetype("arial.ttf", 20)
    except (OSError, IOError):
        font_large = ImageFont.load_default()
        font_small = font_large

    draw.text((width // 2, height // 2 - 40), "PLACEHOLDER IMAGE",
              fill=tc, anchor="mm", font=font_large)
    draw.text((width // 2, height // 2 + 10), "Not AI-generated",
              fill=(tc[0], tc[1], tc[2] // 2), anchor="mm", font=font_small)

    short_prompt = prompt[:80] + ("..." if len(prompt) > 80 else "")
    draw.text((width // 2, height // 2 + 50), short_prompt,
              fill=tc, anchor="mm", font=font_small)

    draw.text((10, height - 30), f"Scene: {scene} | {width}x{height}",
              fill=(tc[0] // 2, tc[1] // 2, tc[2] // 2), font=font_small)

    result_id = str(uuid.uuid4())
    filename = f"placeholder_{result_id[:8]}.png"
    filepath = out / filename
    img.save(str(filepath))

    content_hash = hashlib.sha256(img.tobytes()).hexdigest()

    return PlaceholderResult(
        id=result_id,
        path=str(filepath),
        width=width,
        height=height,
        prompt=prompt,
        content_hash=content_hash,
    )


def generate_batch(
    prompts: list[dict[str, Any]],
    output_dir: Path | None = None,
) -> list[PlaceholderResult]:
    return [
        generate_placeholder(
            prompt=p["prompt"],
            width=p.get("width", 1920),
            height=p.get("height", 1080),
            scene_hint=p.get("scene", ""),
            output_dir=output_dir,
        )
        for p in prompts
    ]
