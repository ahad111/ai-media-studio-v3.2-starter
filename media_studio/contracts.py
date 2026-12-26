"""Frozen domain contracts per §15.4 and production JSON schemas.
These are the canonical Python representations. Changes require version bump and downstream reapproval.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ProductionMode(str, Enum):
    FREE_ONLY = "FREE_ONLY"
    HYBRID = "HYBRID"
    CINEMATIC_PREMIUM = "CINEMATIC_PREMIUM"
    ADAPTIVE = "ADAPTIVE"


class DialogueMode(str, Enum):
    ON_SCREEN = "on_screen"
    OFF_SCREEN = "off_screen"
    VOICEOVER = "voiceover"


class TransitionType(str, Enum):
    START = "start"
    CONTINUOUS = "continuous"
    HARD_CUT = "hard_cut"
    MATCH_CUT = "match_cut"
    DISSOLVE = "dissolve"
    TIME_JUMP = "time_jump"
    LOCATION_CHANGE = "location_change"


class DisclosureReview(str, Enum):
    UNKNOWN = "UNKNOWN"
    REQUIRED = "REQUIRED"
    NOT_REQUIRED = "NOT_REQUIRED"


class CheckResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


class AgentStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class ApprovalStatus(str, Enum):
    NOT_APPROVED = "NOT_APPROVED"
    APPROVED = "APPROVED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


# --- Production Profile ---

@dataclass(frozen=True)
class ProductionProfile:
    run_id: str
    genre: str
    format: str
    target_duration_ms: int
    preferred_clip_ms: int
    aspect_ratio: str
    language: str
    style_id: str
    dialogue_mode: str
    owner_decision_id: str
    production_mode: ProductionMode
    budget_policy_version: str
    owner_decision_hash: str = ""
    provider_sequence_pin: str | None = None
    quality_profile_id: str | None = None
    provider_authorization_id: str | None = None

    def __post_init__(self):
        if self.target_duration_ms < 1:
            raise ValueError("target_duration_ms must be >= 1")
        if self.preferred_clip_ms < 1:
            raise ValueError("preferred_clip_ms must be >= 1")
        if self.preferred_clip_ms > self.target_duration_ms:
            raise ValueError("preferred_clip_ms cannot exceed target_duration_ms")


# --- Location Bible ---

@dataclass(frozen=True)
class LocationEntry:
    location_id: str
    name: str
    location_type: str
    environment: str
    layout: str
    landmarks: tuple[str, ...] = ()
    props: tuple[str, ...] = ()
    palette: str = ""
    time_of_day: str = ""
    lighting: str = ""
    weather: str = ""
    era: str = ""
    orientation: str = ""
    version: str = "v1"
    version_hash: str = ""
    reference_assets: tuple[str, ...] = ()
    approval_status: ApprovalStatus = ApprovalStatus.NOT_APPROVED


@dataclass(frozen=True)
class LocationBible:
    locations: tuple[LocationEntry, ...]
    version: str = "v1"
    approval_status: ApprovalStatus = ApprovalStatus.NOT_APPROVED


# --- Character Bible ---

@dataclass(frozen=True)
class CharacterEntry:
    character_id: str
    tag: str  # @CharacterTag — immutable canonical ID
    display_name: str
    species: str
    appearance: str
    distinguishing_features: str
    hair: str
    eyes: str
    wardrobe: str
    accessories: str = ""
    personality: str = ""
    posture: str = ""
    movement: str = ""
    expression: str = ""
    voice_id: str = ""
    accent: str = ""
    language: str = "en"
    age_range: str = ""
    version: str = "v1"
    version_hash: str = ""
    reference_assets: tuple[str, ...] = ()
    approval_status: ApprovalStatus = ApprovalStatus.NOT_APPROVED

    def __post_init__(self):
        if not self.tag.startswith("@"):
            raise ValueError(f"Character tag must start with @, got: {self.tag}")


@dataclass(frozen=True)
class CharacterBible:
    characters: tuple[CharacterEntry, ...]
    version: str = "v1"
    approval_status: ApprovalStatus = ApprovalStatus.NOT_APPROVED

    def __post_init__(self):
        tags = [c.tag for c in self.characters]
        if len(tags) != len(set(tags)):
            raise ValueError("Duplicate character tags")


# --- Continuity State ---

@dataclass(frozen=True)
class ContinuityState:
    location_id: str
    location_version: str
    story_time: str = ""
    weather: str = ""
    light: str = ""
    character_states: tuple[dict[str, Any], ...] = ()
    prop_states: tuple[dict[str, Any], ...] = ()
    screen_direction: str = ""
    camera_axis: str = ""


# --- Shot ---

@dataclass(frozen=True)
class Shot:
    shot_id: str
    clip_id: str
    start_ms: int
    end_ms: int
    duration_ms: int
    framing: str
    angle: str
    lens: str
    motion: str
    focus: str
    lighting: str
    blocking: str
    action: str
    continuity_refs: tuple[str, ...] = ()
    on_screen_text: str = ""
    dialogue_ids: tuple[str, ...] = ()
    audio_cues: tuple[str, ...] = ()

    def __post_init__(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Shot end_ms must exceed start_ms")
        if self.duration_ms != self.end_ms - self.start_ms:
            raise ValueError("Shot duration_ms must equal end_ms - start_ms")


# --- Dialogue Line ---

@dataclass(frozen=True)
class DialogueLine:
    line_id: str
    speaker_tag: str
    voice_id: str
    clip_id: str
    start_ms: int
    end_ms: int
    text: str
    language: str
    mode: DialogueMode
    lip_sync: bool
    caption: str = ""
    shot_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.speaker_tag.startswith("@"):
            raise ValueError(f"speaker_tag must start with @, got: {self.speaker_tag}")
        if self.end_ms <= self.start_ms:
            raise ValueError("Dialogue end_ms must exceed start_ms")
        if not self.text.strip():
            raise ValueError("Dialogue text must not be empty")


# --- Cinematic Clip ---

@dataclass(frozen=True)
class CinematicClip:
    clip_id: str
    scene_id: str
    location_id: str
    location_version: str
    cast_tags: tuple[str, ...]
    global_visual_style: str
    theme_vibe: str
    start_ms: int
    end_ms: int
    duration_ms: int
    shots: tuple[Shot, ...]
    dialogue_lines: tuple[DialogueLine, ...]
    opening_state: ContinuityState | None
    closing_state: ContinuityState | None
    transition: TransitionType
    opening_reference_sha256: str | None = None
    actual_closing_frame_sha256: str | None = None
    transition_rationale: str = ""
    transition_approved: bool = False
    generation_allowed: bool = False
    asset_origin: str = "NOT_GENERATED"
    disclosure_review: DisclosureReview = DisclosureReview.UNKNOWN

    def __post_init__(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Clip end_ms must exceed start_ms")
        if self.duration_ms != self.end_ms - self.start_ms:
            raise ValueError("Clip duration_ms must equal end_ms - start_ms")
        if not self.global_visual_style:
            raise ValueError("global_visual_style is required")
        if not self.shots:
            raise ValueError("At least one shot required per clip")
        for tag in self.cast_tags:
            if not tag.startswith("@"):
                raise ValueError(f"Cast tag must start with @, got: {tag}")


# --- Scene ---

@dataclass(frozen=True)
class Scene:
    scene_id: str
    start_ms: int
    end_ms: int
    global_style: str
    location_id: str
    mood: str
    clips: tuple[CinematicClip, ...]
    narration: str = ""
    characters: tuple[str, ...] = ()
    asset_origin: str = "NOT_GENERATED"
    disclosure_review: DisclosureReview = DisclosureReview.UNKNOWN


# --- Transition metadata ---

@dataclass(frozen=True)
class Transition:
    preceding_clip_id: str
    next_clip_id: str
    transition_type: TransitionType
    rationale: str
    carryover_state: ContinuityState | None
    approved: bool = False


# --- Agent Result ---

@dataclass(frozen=True)
class CheckEvidence:
    rule_id: str
    result: CheckResult
    evidence_ids: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class ArtifactRef:
    artifact_id: str
    sha256: str


@dataclass(frozen=True)
class AgentResult:
    agent_id: str
    run_id: str
    revision: int
    status: AgentStatus
    artifacts: tuple[ArtifactRef, ...]
    checks: tuple[CheckEvidence, ...]
    issues: tuple[str, ...]
    next_action: str
    prompt_version: str
    model_version: str

    def __post_init__(self):
        if self.revision < 1:
            raise ValueError("revision must be >= 1")


# --- Handover ---

@dataclass(frozen=True)
class Handover:
    run_id: str
    from_agent: str
    to_agent: str
    checkpoint_id: str
    status: str
    completed: tuple[str, ...]
    remaining: tuple[str, ...]
    artifact_hashes: tuple[str, ...]
    issues: tuple[str, ...]
    next_action: str
