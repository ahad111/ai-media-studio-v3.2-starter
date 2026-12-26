"""Thumbnail generation — 3 concepts per video.

Uses FLUX.1 when available, falls back to PIL placeholder.
Thumbnails are 1280x720 per YouTube recommended spec.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


THUMBNAIL_WIDTH = 1280
THUMBNAIL_HEIGHT = 720


@dataclass
class ThumbnailConcept:
    concept_id: str
    title: str
    description: str
    style: str = ""
    text_overlay: str = ""
    file_path: str = ""
    file_hash: str = ""
    selected: bool = False

    def compute_hash(self) -> str:
        if self.file_path and Path(self.file_path).exists():
            data = Path(self.file_path).read_bytes()
            self.file_hash = hashlib.sha256(data).hexdigest()
        return self.file_hash


@dataclass
class ThumbnailSet:
    run_id: str
    video_title: str
    concepts: list[ThumbnailConcept] = field(default_factory=list)
    selected_id: str = ""

    def add_concept(self, concept: ThumbnailConcept) -> None:
        self.concepts.append(concept)

    def select(self, concept_id: str) -> ThumbnailConcept:
        for c in self.concepts:
            if c.concept_id == concept_id:
                c.selected = True
                self.selected_id = concept_id
                return c
        raise KeyError(f"Concept not found: {concept_id}")

    @property
    def selected_concept(self) -> ThumbnailConcept | None:
        for c in self.concepts:
            if c.selected:
                return c
        return None

    def validate(self) -> list[str]:
        errors = []
        if not self.concepts:
            errors.append("No thumbnail concepts generated")
        if len(self.concepts) < 3:
            errors.append(f"Need 3 concepts, have {len(self.concepts)}")
        for c in self.concepts:
            if c.file_path and not Path(c.file_path).exists():
                errors.append(f"Missing file for concept {c.concept_id}")
        return errors


def generate_thumbnail_concepts(
    run_id: str,
    title: str,
    description: str,
    style: str = "cinematic",
    provider: str = "placeholder",
) -> ThumbnailSet:
    ts = ThumbnailSet(run_id=run_id, video_title=title)

    prompts = [
        {"id": f"{run_id}-thumb-1", "title": f"{title} — dramatic wide shot",
         "desc": f"Cinematic wide establishing shot: {description}",
         "style": f"{style}, dramatic lighting, wide angle"},
        {"id": f"{run_id}-thumb-2", "title": f"{title} — close-up detail",
         "desc": f"Compelling close-up detail shot: {description}",
         "style": f"{style}, shallow depth of field, golden hour"},
        {"id": f"{run_id}-thumb-3", "title": f"{title} — action moment",
         "desc": f"Peak action moment: {description}",
         "style": f"{style}, dynamic composition, high contrast"},
    ]

    for p in prompts:
        concept = ThumbnailConcept(
            concept_id=p["id"],
            title=p["title"],
            description=p["desc"],
            style=p["style"],
            text_overlay=title,
        )
        ts.add_concept(concept)

    return ts


def generate_placeholder_thumbnail(
    concept: ThumbnailConcept,
    output_dir: Path,
) -> str:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return ""

    img = Image.new("RGB", (THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT), color=(30, 30, 60))
    draw = ImageDraw.Draw(img)

    draw.rectangle([(20, 20), (THUMBNAIL_WIDTH - 20, THUMBNAIL_HEIGHT - 20)],
                   outline=(200, 150, 50), width=3)

    try:
        font = ImageFont.truetype("arial.ttf", 48)
        small_font = ImageFont.truetype("arial.ttf", 24)
    except (OSError, IOError):
        font = ImageFont.load_default()
        small_font = font

    title_text = concept.text_overlay or concept.title
    if len(title_text) > 40:
        title_text = title_text[:37] + "..."

    bbox = draw.textbbox((0, 0), title_text, font=font)
    tw = bbox[2] - bbox[0]
    x = (THUMBNAIL_WIDTH - tw) // 2
    draw.text((x, THUMBNAIL_HEIGHT // 2 - 40), title_text, fill=(255, 255, 255), font=font)

    draw.text((40, THUMBNAIL_HEIGHT - 60), concept.style, fill=(180, 180, 180), font=small_font)

    draw.text((THUMBNAIL_WIDTH - 200, 30), "AI-GENERATED", fill=(255, 100, 100), font=small_font)

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{concept.concept_id}.png"
    img.save(str(path))
    concept.file_path = str(path)
    concept.compute_hash()
    return str(path)
