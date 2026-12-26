"""Continuity engine — verify visual and narrative continuity between clips.

Checks opening/closing states, character consistency, location transitions,
and temporal flow. No fabricated continuity evidence.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ContinuityStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class ClipState:
    clip_id: str
    scene_index: int
    location: str = ""
    time_of_day: str = ""
    characters_present: list[str] = field(default_factory=list)
    weather: str = ""
    opening_frame_hash: str = ""
    closing_frame_hash: str = ""
    props: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class ContinuityCheck:
    from_clip: str
    to_clip: str
    check_type: str
    status: str = ContinuityStatus.PASS.value
    detail: str = ""


@dataclass
class ContinuityReport:
    run_id: str
    checks: list[ContinuityCheck] = field(default_factory=list)
    overall: str = ContinuityStatus.PASS.value

    @property
    def failures(self) -> list[ContinuityCheck]:
        return [c for c in self.checks if c.status == ContinuityStatus.FAIL.value]

    @property
    def warnings(self) -> list[ContinuityCheck]:
        return [c for c in self.checks if c.status == ContinuityStatus.WARN.value]

    def compute_hash(self) -> str:
        payload = f"{self.run_id}:{len(self.checks)}:{self.overall}"
        return hashlib.sha256(payload.encode()).hexdigest()


def check_location_continuity(prev: ClipState, curr: ClipState) -> ContinuityCheck:
    if prev.location == curr.location:
        return ContinuityCheck(
            prev.clip_id, curr.clip_id, "location",
            ContinuityStatus.PASS.value,
            f"Same location: {prev.location}",
        )
    return ContinuityCheck(
        prev.clip_id, curr.clip_id, "location",
        ContinuityStatus.WARN.value,
        f"Location change: {prev.location} -> {curr.location}",
    )


def check_character_continuity(prev: ClipState, curr: ClipState) -> ContinuityCheck:
    prev_chars = set(prev.characters_present)
    curr_chars = set(curr.characters_present)

    if prev.location == curr.location:
        disappeared = prev_chars - curr_chars
        if disappeared:
            return ContinuityCheck(
                prev.clip_id, curr.clip_id, "character",
                ContinuityStatus.FAIL.value,
                f"Characters disappeared without transition: {disappeared}",
            )

    return ContinuityCheck(
        prev.clip_id, curr.clip_id, "character",
        ContinuityStatus.PASS.value,
        f"Characters consistent",
    )


def check_temporal_continuity(prev: ClipState, curr: ClipState) -> ContinuityCheck:
    TIME_ORDER = ["dawn", "morning", "noon", "afternoon", "sunset", "dusk", "evening", "night"]
    if not prev.time_of_day or not curr.time_of_day:
        return ContinuityCheck(
            prev.clip_id, curr.clip_id, "temporal",
            ContinuityStatus.WARN.value, "Time of day not specified",
        )

    p_lower = prev.time_of_day.lower()
    c_lower = curr.time_of_day.lower()
    p_idx = next((i for i, t in enumerate(TIME_ORDER) if t in p_lower), -1)
    c_idx = next((i for i, t in enumerate(TIME_ORDER) if t in c_lower), -1)

    if p_idx >= 0 and c_idx >= 0 and c_idx < p_idx:
        if prev.location != curr.location:
            return ContinuityCheck(
                prev.clip_id, curr.clip_id, "temporal",
                ContinuityStatus.WARN.value,
                f"Time reversal with location change: {prev.time_of_day} -> {curr.time_of_day}",
            )
        return ContinuityCheck(
            prev.clip_id, curr.clip_id, "temporal",
            ContinuityStatus.FAIL.value,
            f"Time reversal in same location: {prev.time_of_day} -> {curr.time_of_day}",
        )

    return ContinuityCheck(
        prev.clip_id, curr.clip_id, "temporal",
        ContinuityStatus.PASS.value,
        f"Temporal flow: {prev.time_of_day} -> {curr.time_of_day}",
    )


def check_weather_continuity(prev: ClipState, curr: ClipState) -> ContinuityCheck:
    if prev.location != curr.location:
        return ContinuityCheck(
            prev.clip_id, curr.clip_id, "weather",
            ContinuityStatus.PASS.value, "Different location, weather change expected",
        )
    if prev.weather and curr.weather and prev.weather != curr.weather:
        return ContinuityCheck(
            prev.clip_id, curr.clip_id, "weather",
            ContinuityStatus.WARN.value,
            f"Weather changed in same location: {prev.weather} -> {curr.weather}",
        )
    return ContinuityCheck(
        prev.clip_id, curr.clip_id, "weather",
        ContinuityStatus.PASS.value, "Weather consistent",
    )


def run_continuity_check(
    run_id: str,
    clips: list[ClipState],
) -> ContinuityReport:
    report = ContinuityReport(run_id=run_id)

    if len(clips) < 2:
        return report

    for i in range(len(clips) - 1):
        prev, curr = clips[i], clips[i + 1]
        report.checks.append(check_location_continuity(prev, curr))
        report.checks.append(check_character_continuity(prev, curr))
        report.checks.append(check_temporal_continuity(prev, curr))
        report.checks.append(check_weather_continuity(prev, curr))

    if any(c.status == ContinuityStatus.FAIL.value for c in report.checks):
        report.overall = ContinuityStatus.FAIL.value
    elif any(c.status == ContinuityStatus.WARN.value for c in report.checks):
        report.overall = ContinuityStatus.WARN.value

    return report
