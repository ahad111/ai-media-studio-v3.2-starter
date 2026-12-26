"""Character generation engine — reference sheets and identity tracking.

Creates character bibles with consistent visual identity.
Actual image generation requires FLUX.1 or other image provider.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CharacterIdentity:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    display_name: str = ""
    role: str = ""
    description: str = ""
    visual_traits: dict[str, str] = field(default_factory=dict)
    voice_id: str = ""
    voice_traits: dict[str, str] = field(default_factory=dict)
    wardrobe: list[str] = field(default_factory=list)
    expressions: list[str] = field(default_factory=list)
    reference_hash: str = ""

    def compute_hash(self) -> str:
        payload = f"{self.name}:{self.description}:{sorted(self.visual_traits.items())}"
        self.reference_hash = hashlib.sha256(payload.encode()).hexdigest()
        return self.reference_hash


@dataclass
class CharacterBible:
    production_id: str = ""
    characters: dict[str, CharacterIdentity] = field(default_factory=dict)
    global_style: str = ""
    locked: bool = False
    version: int = 1

    def add_character(self, char: CharacterIdentity) -> CharacterIdentity:
        if self.locked:
            raise ValueError("Character bible is locked — cannot modify")
        char.compute_hash()
        self.characters[char.name] = char
        self.version += 1
        return char

    def get_character(self, name: str) -> CharacterIdentity | None:
        return self.characters.get(name)

    def lock(self):
        self.locked = True

    def validate(self) -> list[str]:
        errors = []
        if not self.characters:
            errors.append("No characters defined")
        if not self.global_style:
            errors.append("No global visual style defined")
        for name, char in self.characters.items():
            if not char.description:
                errors.append(f"Character '{name}' has no description")
            if not char.visual_traits:
                errors.append(f"Character '{name}' has no visual traits")
        return errors

    def get_prompt_context(self, character_name: str) -> str:
        char = self.get_character(character_name)
        if not char:
            return ""
        parts = [f"{char.display_name or char.name}"]
        if char.description:
            parts.append(char.description)
        for trait, value in char.visual_traits.items():
            parts.append(f"{trait}: {value}")
        if self.global_style:
            parts.append(f"Style: {self.global_style}")
        return ", ".join(parts)


def create_stallion_bible() -> CharacterBible:
    bible = CharacterBible(
        global_style="Cinematic 90s film grain, warm golden tones, wide anamorphic lens",
    )

    nox = CharacterIdentity(
        name="Nox",
        display_name="@Nox",
        role="protagonist",
        description="A powerful black stallion with a distinctive white star on forehead",
        visual_traits={
            "breed": "Mustang",
            "color": "jet black coat",
            "markings": "white star on forehead",
            "build": "muscular, wild",
            "mane": "flowing black mane",
            "eyes": "dark, intelligent",
        },
        wardrobe=[],
        expressions=["galloping", "rearing", "grazing", "alert", "defiant"],
    )
    bible.add_character(nox)

    narrator = CharacterIdentity(
        name="Narrator",
        display_name="@Narrator",
        role="narrator",
        description="Unseen narrator voice — warm, contemplative, male",
        visual_traits={},
        voice_id="en-US-GuyNeural",
        voice_traits={
            "tone": "warm, contemplative",
            "pace": "measured, deliberate",
            "style": "documentary narrator",
        },
    )
    bible.add_character(narrator)

    return bible
