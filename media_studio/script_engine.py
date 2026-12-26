"""Script engine — structured scene schema with cinematic direction.

Generates production-ready scripts with shot plans, dialogue, camera
direction, and continuity references. All V3.1 cinematic fields.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DialogueLine:
    speaker: str  # @Nox, @Narrator, etc.
    text: str
    voice_id: str = ""
    timing_start: float = 0.0
    timing_end: float = 0.0
    direction: str = ""


@dataclass
class ShotPlan:
    shot_type: str  # establishing, wide, medium, close-up, extreme-close-up
    camera_movement: str = ""  # static, pan, tilt, dolly, tracking, crane
    duration_seconds: float = 5.0
    subject: str = ""
    description: str = ""
    visual_style: str = ""
    continuity_ref: str = ""


@dataclass
class Scene:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    number: int = 0
    title: str = ""
    location: str = ""
    time_of_day: str = ""
    duration_seconds: float = 10.0
    global_visual_style: str = ""
    shots: list[ShotPlan] = field(default_factory=list)
    dialogue: list[DialogueLine] = field(default_factory=list)
    sound_design: str = ""
    transition_in: str = "cut"
    transition_out: str = "cut"
    continuity_notes: str = ""
    opening_state: str = ""
    closing_state: str = ""

    def validate(self) -> list[str]:
        errors = []
        if not self.title:
            errors.append(f"Scene {self.number}: no title")
        if not self.location:
            errors.append(f"Scene {self.number}: no location")
        if not self.global_visual_style:
            errors.append(f"Scene {self.number}: no global visual style")
        if self.duration_seconds <= 0:
            errors.append(f"Scene {self.number}: invalid duration")
        if not self.shots:
            errors.append(f"Scene {self.number}: no shots planned")
        return errors


@dataclass
class Script:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    production_id: str = ""
    title: str = ""
    version: int = 1
    scenes: list[Scene] = field(default_factory=list)
    total_duration_seconds: float = 0.0
    global_style: str = ""
    character_bible_hash: str = ""
    location_bible_hash: str = ""
    script_hash: str = ""
    approved: bool = False
    approved_by: str = ""

    def compute_duration(self) -> float:
        self.total_duration_seconds = sum(s.duration_seconds for s in self.scenes)
        return self.total_duration_seconds

    def compute_hash(self) -> str:
        payload = f"{self.title}:{self.version}:{len(self.scenes)}"
        for s in self.scenes:
            payload += f":{s.title}:{s.duration_seconds}:{len(s.shots)}"
        self.script_hash = hashlib.sha256(payload.encode()).hexdigest()
        return self.script_hash

    def validate(self) -> list[str]:
        errors = []
        if not self.title:
            errors.append("No script title")
        if not self.scenes:
            errors.append("No scenes defined")
        if not self.global_style:
            errors.append("No global visual style")

        for i, scene in enumerate(self.scenes):
            errors.extend(scene.validate())
            if i > 0:
                prev = self.scenes[i - 1]
                if not scene.opening_state and not prev.closing_state:
                    errors.append(
                        f"No continuity reference between scene {prev.number} and {scene.number}"
                    )

        self.compute_duration()
        return errors

    def get_scene(self, number: int) -> Scene | None:
        for s in self.scenes:
            if s.number == number:
                return s
        return None


def create_stallion_script() -> Script:
    style = "Cinematic 90s film grain, warm golden tones, anamorphic lens"

    script = Script(
        title="THE LAST STALLION",
        global_style=style,
        scenes=[
            Scene(
                number=1,
                title="Dawn on the Prairie",
                location="Open grassland, Montana",
                time_of_day="dawn",
                duration_seconds=10.0,
                global_visual_style=style,
                opening_state="Empty prairie, pre-dawn light",
                closing_state="Nox silhouette visible on ridge",
                shots=[
                    ShotPlan(
                        shot_type="establishing",
                        camera_movement="slow pan right",
                        duration_seconds=5.0,
                        subject="prairie landscape",
                        description="Golden sunrise over endless grassland",
                        visual_style=style,
                    ),
                    ShotPlan(
                        shot_type="wide",
                        camera_movement="static",
                        duration_seconds=5.0,
                        subject="Nox on ridge",
                        description="Black stallion silhouette against sunrise",
                        visual_style=style,
                    ),
                ],
                dialogue=[
                    DialogueLine(
                        speaker="@Narrator",
                        text="In the last wild stretch of Montana prairie, one stallion still runs free.",
                        voice_id="en-US-GuyNeural",
                        timing_start=0.0,
                        timing_end=8.0,
                    ),
                ],
                sound_design="Wind through grass, distant bird calls",
                transition_out="dissolve",
            ),
            Scene(
                number=2,
                title="The Herd",
                location="Valley below ridge, Montana",
                time_of_day="morning",
                duration_seconds=10.0,
                global_visual_style=style,
                opening_state="Nox silhouette on ridge (from scene 1)",
                closing_state="Nox leading herd across valley",
                continuity_notes="Nox position matches scene 1 closing",
                shots=[
                    ShotPlan(
                        shot_type="medium",
                        camera_movement="tracking",
                        duration_seconds=5.0,
                        subject="Nox",
                        description="Nox descends ridge toward herd",
                        visual_style=style,
                        continuity_ref="scene_1_closing",
                    ),
                    ShotPlan(
                        shot_type="wide",
                        camera_movement="crane up",
                        duration_seconds=5.0,
                        subject="herd",
                        description="Aerial view of Nox leading small herd",
                        visual_style=style,
                    ),
                ],
                dialogue=[
                    DialogueLine(
                        speaker="@Narrator",
                        text="They called him Nox. The last of the wild ones.",
                        voice_id="en-US-GuyNeural",
                        timing_start=0.0,
                        timing_end=5.0,
                    ),
                ],
                sound_design="Hoofbeats on grass, morning breeze",
                transition_in="dissolve",
                transition_out="cut",
            ),
            Scene(
                number=3,
                title="The Storm",
                location="Open prairie, Montana",
                time_of_day="afternoon",
                duration_seconds=10.0,
                global_visual_style=style,
                opening_state="Nox leading herd (from scene 2)",
                closing_state="Nox standing defiant against storm",
                continuity_notes="Herd visible in background",
                shots=[
                    ShotPlan(
                        shot_type="wide",
                        camera_movement="dolly back",
                        duration_seconds=5.0,
                        subject="storm clouds",
                        description="Dark clouds rolling in over prairie",
                        visual_style=style,
                    ),
                    ShotPlan(
                        shot_type="close-up",
                        camera_movement="static",
                        duration_seconds=5.0,
                        subject="Nox face",
                        description="Nox's eyes, determined, rain starting",
                        visual_style=style,
                    ),
                ],
                dialogue=[
                    DialogueLine(
                        speaker="@Narrator",
                        text="But freedom has a price. And the storm was coming.",
                        voice_id="en-US-GuyNeural",
                        timing_start=1.0,
                        timing_end=6.0,
                    ),
                ],
                sound_design="Thunder, wind intensifying, rain",
                transition_in="cut",
                transition_out="fade to black",
            ),
        ],
    )

    script.compute_duration()
    script.compute_hash()
    return script
