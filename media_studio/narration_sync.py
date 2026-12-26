"""Narration sync — align TTS audio with scene clips.

Maps dialogue lines to their clip timings, generates audio requests,
and builds a sync manifest for final assembly.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any


@dataclass
class NarrationSegment:
    clip_id: str
    line_index: int
    text: str
    speaker_tag: str
    voice_id: str
    start_ms: int
    end_ms: int
    audio_path: str = ""
    audio_hash: str = ""
    generated: bool = False

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms


@dataclass
class NarrationPlan:
    run_id: str
    segments: list[NarrationSegment] = field(default_factory=list)
    voice_map: dict[str, str] = field(default_factory=dict)
    total_duration_ms: int = 0

    def add_segment(self, seg: NarrationSegment) -> None:
        self.segments.append(seg)
        if seg.end_ms > self.total_duration_ms:
            self.total_duration_ms = seg.end_ms

    def pending_segments(self) -> list[NarrationSegment]:
        return [s for s in self.segments if not s.generated]

    def all_generated(self) -> bool:
        return all(s.generated for s in self.segments)

    def mark_generated(self, clip_id: str, line_index: int, audio_path: str, audio_hash: str) -> None:
        for seg in self.segments:
            if seg.clip_id == clip_id and seg.line_index == line_index:
                seg.audio_path = audio_path
                seg.audio_hash = audio_hash
                seg.generated = True
                return
        raise ValueError(f"Segment not found: {clip_id}:{line_index}")

    def to_tts_requests(self) -> list[dict[str, Any]]:
        requests = []
        for seg in self.segments:
            if seg.generated:
                continue
            requests.append({
                "text": seg.text,
                "voice_id": seg.voice_id,
                "clip_id": seg.clip_id,
                "line_index": seg.line_index,
                "start_ms": seg.start_ms,
                "end_ms": seg.end_ms,
            })
        return requests

    def compute_hash(self) -> str:
        payload = "|".join(
            f"{s.clip_id}:{s.line_index}:{s.text}:{s.voice_id}:{s.start_ms}:{s.end_ms}"
            for s in self.segments
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "total_segments": len(self.segments),
            "generated": sum(1 for s in self.segments if s.generated),
            "pending": sum(1 for s in self.segments if not s.generated),
            "total_duration_ms": self.total_duration_ms,
            "voices_used": list(set(s.voice_id for s in self.segments)),
        }


def build_narration_plan(
    run_id: str,
    clips: list[dict[str, Any]],
    voice_map: dict[str, str] | None = None,
    default_voice: str = "en-US-GuyNeural",
) -> NarrationPlan:
    voice_map = voice_map or {}
    plan = NarrationPlan(run_id=run_id, voice_map=voice_map)

    for clip in clips:
        clip_id = clip.get("clip_id", "")
        lines = clip.get("dialogue_lines", [])
        for i, line in enumerate(lines):
            speaker = line.get("speaker_tag", "@narrator")
            voice = voice_map.get(speaker, default_voice)
            plan.add_segment(NarrationSegment(
                clip_id=clip_id,
                line_index=i,
                text=line.get("text", ""),
                speaker_tag=speaker,
                voice_id=voice,
                start_ms=line.get("start_ms", 0),
                end_ms=line.get("end_ms", 0),
            ))

    return plan
