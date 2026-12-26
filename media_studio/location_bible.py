"""Location bible — reference views and consistency tracking.

Manages locations with establishing views, environmental details,
and reference image hashes for continuity across scenes.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LocationReference:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    time_variants: dict[str, str] = field(default_factory=dict)
    environment: dict[str, str] = field(default_factory=dict)
    establishing_prompt: str = ""
    reference_image_hash: str = ""
    reference_image_path: str = ""

    def compute_hash(self) -> str:
        payload = f"{self.name}:{self.description}:{sorted(self.environment.items())}"
        self.reference_image_hash = hashlib.sha256(payload.encode()).hexdigest()
        return self.reference_image_hash


@dataclass
class LocationBible:
    production_id: str = ""
    locations: dict[str, LocationReference] = field(default_factory=dict)
    global_style: str = ""
    locked: bool = False
    version: int = 1

    def add_location(self, loc: LocationReference) -> LocationReference:
        if self.locked:
            raise ValueError("Location bible is locked — cannot modify")
        loc.compute_hash()
        self.locations[loc.name] = loc
        self.version += 1
        return loc

    def get_location(self, name: str) -> LocationReference | None:
        return self.locations.get(name)

    def lock(self):
        self.locked = True

    def validate(self) -> list[str]:
        errors = []
        if not self.locations:
            errors.append("No locations defined")
        if not self.global_style:
            errors.append("No global visual style defined")
        for name, loc in self.locations.items():
            if not loc.description:
                errors.append(f"Location '{name}' has no description")
            if not loc.establishing_prompt:
                errors.append(f"Location '{name}' has no establishing prompt")
        return errors

    def get_prompt(self, location_name: str, time_of_day: str = "") -> str:
        loc = self.get_location(location_name)
        if not loc:
            return ""
        parts = [loc.establishing_prompt or loc.description]
        if time_of_day and time_of_day in loc.time_variants:
            parts.append(loc.time_variants[time_of_day])
        for key, value in loc.environment.items():
            parts.append(f"{key}: {value}")
        if self.global_style:
            parts.append(f"Style: {self.global_style}")
        return ", ".join(parts)


def create_stallion_locations() -> LocationBible:
    style = "Cinematic 90s film grain, warm golden tones, anamorphic lens"
    bible = LocationBible(global_style=style)

    prairie = LocationReference(
        name="Open Prairie",
        description="Vast Montana grassland stretching to the horizon",
        time_variants={
            "dawn": "Golden sunrise light, long shadows, dew on grass",
            "morning": "Bright warm light, clear sky, vivid greens and golds",
            "afternoon": "High sun, heat haze, deep shadows",
            "dusk": "Orange and purple sky, silhouettes",
            "storm": "Dark dramatic clouds, wind-bent grass, lightning",
        },
        environment={
            "terrain": "rolling grassland",
            "vegetation": "tall prairie grass, scattered wildflowers",
            "sky": "wide open Montana sky",
            "reference": "American West landscape",
        },
        establishing_prompt="Wide shot of endless Montana prairie under vast sky",
    )
    bible.add_location(prairie)

    ridge = LocationReference(
        name="Ridge Overlook",
        description="Rocky ridge overlooking the valley below",
        time_variants={
            "dawn": "Silhouette against sunrise, dramatic backlight",
            "morning": "Side-lit rocky outcrop, valley visible below",
        },
        environment={
            "terrain": "rocky outcrop, elevated position",
            "vegetation": "sparse grass, exposed rock",
            "view": "panoramic valley view",
        },
        establishing_prompt="Rocky ridge silhouette against sunrise with valley below",
    )
    bible.add_location(ridge)

    valley = LocationReference(
        name="Valley Floor",
        description="Protected valley where the herd grazes",
        time_variants={
            "morning": "Soft light filtering through, peaceful atmosphere",
            "afternoon": "Warm bright light, herd visible grazing",
        },
        environment={
            "terrain": "flat valley floor, stream nearby",
            "vegetation": "lush grass, cottonwood trees along stream",
            "water": "small stream running through",
        },
        establishing_prompt="Sheltered valley with stream and grazing horses",
    )
    bible.add_location(valley)

    return bible
