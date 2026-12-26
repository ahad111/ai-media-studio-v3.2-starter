"""SEO engine — YouTube-ready title, description, tags, chapters.

Generates accurate metadata from actual video content.
No fabricated engagement metrics or fake performance claims.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class TitleOption:
    text: str
    character_count: int = 0

    def __post_init__(self):
        self.character_count = len(self.text)

    @property
    def valid(self) -> bool:
        return 10 <= self.character_count <= 100


@dataclass
class VideoDescription:
    summary: str
    sources: list[str] = field(default_factory=list)
    disclosure: str = "This video contains AI-generated content."
    timestamps: list[tuple[str, str]] = field(default_factory=list)

    def render(self) -> str:
        parts = [self.summary, ""]
        if self.timestamps:
            parts.append("Timestamps:")
            for ts, label in self.timestamps:
                parts.append(f"{ts} {label}")
            parts.append("")
        if self.sources:
            parts.append("Sources:")
            for src in self.sources:
                parts.append(f"- {src}")
            parts.append("")
        parts.append(f"Disclosure: {self.disclosure}")
        return "\n".join(parts)


@dataclass
class SEOPackage:
    title_options: list[TitleOption] = field(default_factory=list)
    description: VideoDescription | None = None
    tags: list[str] = field(default_factory=list)
    category: str = "Entertainment"
    language: str = "en"
    disclosure_label: bool = True
    content_hash: str = ""


def generate_titles(topic: str, style: str = "engaging") -> list[TitleOption]:
    base = topic.strip()
    options = [
        TitleOption(text=base),
        TitleOption(text=f"{base} — Full Story"),
        TitleOption(text=f"The Story of {base}"),
        TitleOption(text=f"{base}: An AI-Crafted Narrative"),
        TitleOption(text=f"Exploring {base}"),
    ]
    return [o for o in options if o.valid][:5]


def generate_description(
    topic: str,
    summary: str,
    sources: list[str] | None = None,
    chapters: list[dict[str, str]] | None = None,
) -> VideoDescription:
    timestamps = []
    if chapters:
        for ch in chapters:
            ts = ch.get("timestamp", "0:00")
            label = ch.get("title", "")
            if label:
                timestamps.append((ts, label))

    return VideoDescription(
        summary=summary or f"An exploration of {topic}.",
        sources=sources or [],
        timestamps=timestamps,
    )


def generate_tags(topic: str, max_tags: int = 15) -> list[str]:
    words = topic.lower().split()
    tags = [topic.lower()]
    for w in words:
        if len(w) > 3 and w not in tags:
            tags.append(w)
    tags.extend(["ai generated", "storytelling", "narrative"])
    seen = set()
    unique = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique[:max_tags]


def build_seo_package(
    topic: str,
    summary: str,
    sources: list[str] | None = None,
    chapters: list[dict[str, str]] | None = None,
    video_hash: str = "",
) -> SEOPackage:
    return SEOPackage(
        title_options=generate_titles(topic),
        description=generate_description(topic, summary, sources, chapters),
        tags=generate_tags(topic),
        content_hash=video_hash,
        disclosure_label=True,
    )


@dataclass
class ReleaseManifest:
    video_id: str = ""
    selected_title: str = ""
    selected_thumbnail_hash: str = ""
    description_hash: str = ""
    caption_hash: str = ""
    channel_id: str = ""
    disclosure_enabled: bool = True
    audience: str = "general"
    schedule: str | None = None
    content_hash: str = ""
    manifest_hash: str = ""
    created_at: str = ""
    approved_by: str = ""

    def compute_hash(self) -> str:
        payload = f"{self.video_id}:{self.selected_title}:{self.content_hash}:{self.channel_id}:{self.disclosure_enabled}"
        self.manifest_hash = hashlib.sha256(payload.encode()).hexdigest()
        return self.manifest_hash

    def validate(self) -> list[str]:
        errors = []
        if not self.selected_title:
            errors.append("No title selected")
        if not self.channel_id:
            errors.append("No channel specified")
        if not self.disclosure_enabled:
            errors.append("AI disclosure must be enabled")
        if not self.content_hash:
            errors.append("No content hash — video not finalized")
        if not self.approved_by:
            errors.append("No owner approval")
        return errors
