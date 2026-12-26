"""Storyboard engine — R04.
Builds location bible, character bible, and 9-clip cinematic storyboard
using frozen contracts. Project-agnostic: THE LAST STALLION is fixture data.
"""
from __future__ import annotations

from media_studio.contracts import (
    ProductionProfile, ProductionMode,
    LocationEntry, LocationBible, ApprovalStatus,
    CharacterEntry, CharacterBible,
    ContinuityState, Shot, DialogueLine, DialogueMode,
    CinematicClip, Scene, TransitionType, DisclosureReview, Transition,
)
from media_studio.continuity import split_timeline, validate_timeline


def build_production_profile(
    run_id: str,
    owner_decision_id: str,
    owner_decision_hash: str = "",
    genre: str = "cinematic_fiction",
    target_duration_ms: int = 90000,
    preferred_clip_ms: int = 10000,
) -> ProductionProfile:
    return ProductionProfile(
        run_id=run_id,
        genre=genre,
        format="short_film",
        target_duration_ms=target_duration_ms,
        preferred_clip_ms=preferred_clip_ms,
        aspect_ratio="16:9",
        language="en",
        style_id="photorealistic_cinematic",
        dialogue_mode="voiceover",
        owner_decision_id=owner_decision_id,
        owner_decision_hash=owner_decision_hash,
        production_mode=ProductionMode.FREE_ONLY,
        budget_policy_version="3.2",
    )


# --- THE LAST STALLION fixture data ---

LAST_STALLION_LOCATIONS = (
    LocationEntry(
        location_id="LOC-001", name="Open Plains at Dawn",
        location_type="exterior", environment="grassland_savanna",
        layout="Wide open grassland stretching to distant mountains; single dead tree left of center; "
               "low scrub vegetation; dirt trail cutting diagonally from southwest to northeast",
        landmarks=("distant_mountain_range", "dead_oak_tree", "dirt_trail"),
        props=(), palette="warm golden amber with cool blue shadows",
        time_of_day="dawn", lighting="golden hour low-angle sun from east",
        weather="clear with light ground mist", era="timeless",
        orientation="camera faces north; sun rises from right",
        version="v1",
    ),
    LocationEntry(
        location_id="LOC-002", name="River Crossing",
        location_type="exterior", environment="river_valley",
        layout="Shallow rocky river 8m wide; grassy banks on both sides; "
               "scattered boulders in water; treeline on far bank",
        landmarks=("river_ford", "boulder_cluster", "far_treeline"),
        props=(), palette="cool blue-greens with warm reflected sky",
        time_of_day="midday", lighting="overhead sun with water reflections",
        weather="clear", era="timeless",
        orientation="camera on south bank facing north across river",
        version="v1",
    ),
    LocationEntry(
        location_id="LOC-003", name="Hilltop Overlook",
        location_type="exterior", environment="elevated_grassland",
        layout="Rocky hilltop clearing; 360-degree vista; windswept grass; "
               "single standing stone marking the summit",
        landmarks=("summit_stone", "panoramic_vista", "windswept_grass"),
        props=(), palette="desaturated earth tones with vivid sky",
        time_of_day="sunset", lighting="golden hour backlight from west",
        weather="windy with scattered clouds", era="timeless",
        orientation="camera faces west toward setting sun",
        version="v1",
    ),
)

LAST_STALLION_CHARACTERS = (
    CharacterEntry(
        character_id="CHAR-001", tag="@Nox", display_name="Nox",
        species="horse", age_range="adult_stallion",
        appearance="Powerful black Friesian stallion; muscular 16.2 hands; "
                   "long flowing black mane and tail; deep chest; strong legs",
        distinguishing_features="White diamond blaze on forehead; "
                                "small scar on left shoulder from old wound",
        hair="Black flowing mane, wavy, reaches below neck; "
             "full black tail nearly touching ground",
        eyes="Deep dark brown, almost black; intelligent and watchful",
        wardrobe="N/A — natural coat",
        accessories="None",
        personality="Wild, proud, cautious but curious; protective of territory",
        posture="Head high, ears alert; powerful stance",
        movement="Fluid powerful gait; explosive gallop; deliberate walking",
        expression="Nostrils flared when alert; ears forward when curious; "
                   "calm soft eyes when at peace",
        voice_id="VOICE-NARRATOR",
        accent="",
        language="en",
        version="v1",
    ),
    CharacterEntry(
        character_id="CHAR-002", tag="@Narrator", display_name="Narrator",
        species="human",
        appearance="Not visible — voiceover only",
        distinguishing_features="N/A — off-screen narrator",
        hair="N/A", eyes="N/A", wardrobe="N/A",
        voice_id="VOICE-NARRATOR",
        language="en",
        personality="Reflective, poetic, measured pace",
        version="v1",
    ),
)

# 9 clips × 10s = 90s storyboard
LAST_STALLION_STORYBOARD = [
    {
        "clip_id": "C0001", "scene_id": "S01", "location_id": "LOC-001",
        "title": "Dawn Awakening",
        "start_ms": 0, "end_ms": 10000,
        "global_visual_style": "Photorealistic cinematic; warm golden dawn light; "
                               "anamorphic lens flare; shallow depth of field",
        "theme_vibe": "Solitude and freedom",
        "transition": "start",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-001", "start_ms": 0, "end_ms": 4000,
             "framing": "extreme_wide", "angle": "low_angle", "lens": "24mm",
             "motion": "slow_crane_up", "focus": "deep",
             "lighting": "golden hour backlight with mist",
             "blocking": "Nox silhouette against dawn sky, center frame",
             "action": "Establish the vast empty plains; Nox stands motionless"},
            {"shot_id": "SH-002", "start_ms": 4000, "end_ms": 7000,
             "framing": "medium", "angle": "eye_level", "lens": "50mm",
             "motion": "static", "focus": "shallow_on_subject",
             "lighting": "warm side light from east",
             "blocking": "Nox turns head toward camera",
             "action": "Nox lifts head, ears forward, sensing the morning"},
            {"shot_id": "SH-003", "start_ms": 7000, "end_ms": 10000,
             "framing": "close_up", "angle": "slightly_low", "lens": "85mm",
             "motion": "slow_push_in", "focus": "eyes_sharp",
             "lighting": "golden catchlight in eyes",
             "blocking": "Nox face, white blaze visible",
             "action": "Hold on Nox's watchful eyes; breath visible in cold air"},
        ],
        "dialogue": [
            {"line_id": "DL-001", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 2000, "end_ms": 8000,
             "text": "He stands where no fence has ever been. The last of a line "
                     "that once thundered across these plains.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0002", "scene_id": "S01", "location_id": "LOC-001",
        "title": "First Steps",
        "start_ms": 10000, "end_ms": 20000,
        "global_visual_style": "Photorealistic cinematic; warm golden dawn light; "
                               "anamorphic lens flare; shallow depth of field",
        "theme_vibe": "Awakening purpose",
        "transition": "continuous",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-004", "start_ms": 10000, "end_ms": 14000,
             "framing": "wide", "angle": "eye_level", "lens": "35mm",
             "motion": "slow_dolly_right", "focus": "deep",
             "lighting": "rising sun warm light",
             "blocking": "Nox begins walking along dirt trail",
             "action": "Nox steps forward deliberately, mane catching light"},
            {"shot_id": "SH-005", "start_ms": 14000, "end_ms": 17000,
             "framing": "medium_close", "angle": "tracking_side", "lens": "50mm",
             "motion": "tracking_alongside", "focus": "subject_sharp",
             "lighting": "warm side key",
             "blocking": "Profile view of Nox walking",
             "action": "Powerful stride, muscles visible under coat"},
            {"shot_id": "SH-006", "start_ms": 17000, "end_ms": 20000,
             "framing": "insert", "angle": "low_ground", "lens": "35mm",
             "motion": "static", "focus": "hooves_sharp",
             "lighting": "backlit dust particles",
             "blocking": "Ground-level view of hooves",
             "action": "Hooves on dry earth; dust rises with each step"},
        ],
        "dialogue": [
            {"line_id": "DL-002", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 11000, "end_ms": 18000,
             "text": "They called him Nox. Not because he was dark — though he was — "
                     "but because he moved like night itself. Silent. Certain.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0003", "scene_id": "S01", "location_id": "LOC-001",
        "title": "The Memory",
        "start_ms": 20000, "end_ms": 30000,
        "global_visual_style": "Photorealistic cinematic; warm tones shifting cooler; "
                               "slightly desaturated for memory tone",
        "theme_vibe": "Loss and remembrance",
        "transition": "continuous",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-007", "start_ms": 20000, "end_ms": 24000,
             "framing": "wide", "angle": "high_angle", "lens": "24mm",
             "motion": "slow_crane_down", "focus": "deep",
             "lighting": "sun higher, slightly cooler",
             "blocking": "Nox stops at the dead oak tree",
             "action": "Nox halts beside the dead tree; looks at empty ground beside it"},
            {"shot_id": "SH-008", "start_ms": 24000, "end_ms": 27000,
             "framing": "medium", "angle": "eye_level", "lens": "50mm",
             "motion": "slow_orbit_left", "focus": "subject_sharp",
             "lighting": "dappled through dead branches",
             "blocking": "Nox standing beside tree, head lowered",
             "action": "Nox lowers head; a moment of stillness and grief"},
            {"shot_id": "SH-009", "start_ms": 27000, "end_ms": 30000,
             "framing": "close_up", "angle": "slightly_high", "lens": "85mm",
             "motion": "static", "focus": "eye_detail",
             "lighting": "soft diffused",
             "blocking": "Nox's eye reflecting the landscape",
             "action": "Single tear track on face; breath slow"},
        ],
        "dialogue": [
            {"line_id": "DL-003", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 21000, "end_ms": 29000,
             "text": "This tree once sheltered a herd. His mother stood here when the "
                     "rains came. His brothers drank from the stream below. Now the "
                     "branches hold only sky.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0004", "scene_id": "S02", "location_id": "LOC-001",
        "title": "The Decision",
        "start_ms": 30000, "end_ms": 40000,
        "global_visual_style": "Photorealistic cinematic; warm midmorning light; "
                               "increasing contrast and saturation",
        "theme_vibe": "Resolve and determination",
        "transition": "hard_cut",
        "transition_rationale": "Time skip from reflective moment to decisive action",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-010", "start_ms": 30000, "end_ms": 34000,
             "framing": "wide", "angle": "eye_level", "lens": "35mm",
             "motion": "static_then_pan_right", "focus": "deep",
             "lighting": "bright midmorning directional",
             "blocking": "Nox facing the distant mountains",
             "action": "Nox raises head sharply; ears forward; decision made"},
            {"shot_id": "SH-011", "start_ms": 34000, "end_ms": 37000,
             "framing": "medium", "angle": "low_heroic", "lens": "35mm",
             "motion": "slow_push_in", "focus": "subject_sharp",
             "lighting": "strong backlight creating rim light on mane",
             "blocking": "Nox from below, heroic framing",
             "action": "Nox snorts, stamps hoof; turns toward mountains"},
            {"shot_id": "SH-012", "start_ms": 37000, "end_ms": 40000,
             "framing": "extreme_wide", "angle": "eye_level", "lens": "24mm",
             "motion": "static", "focus": "deep",
             "lighting": "bright with long shadow",
             "blocking": "Nox small in frame against vast landscape",
             "action": "Nox breaks into trot toward mountains; dust rises"},
        ],
        "dialogue": [
            {"line_id": "DL-004", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 31000, "end_ms": 39000,
             "text": "But a stallion does not stand still. Not when the wind carries "
                     "something — a scent, a sound, a memory of water. Not when the "
                     "mountains are calling.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0005", "scene_id": "S02", "location_id": "LOC-001",
        "title": "The Run Begins",
        "start_ms": 40000, "end_ms": 50000,
        "global_visual_style": "Photorealistic cinematic; bright dynamic light; "
                               "high contrast; motion energy",
        "theme_vibe": "Power and velocity",
        "transition": "continuous",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-013", "start_ms": 40000, "end_ms": 43500,
             "framing": "wide", "angle": "eye_level", "lens": "35mm",
             "motion": "fast_tracking_alongside", "focus": "subject_sharp",
             "lighting": "bright directional sun",
             "blocking": "Nox in full gallop left to right",
             "action": "Full gallop; mane and tail streaming; dust cloud behind"},
            {"shot_id": "SH-014", "start_ms": 43500, "end_ms": 47000,
             "framing": "close_up", "angle": "low_angle", "lens": "85mm",
             "motion": "tracking", "focus": "mane_detail",
             "lighting": "backlit mane glow",
             "blocking": "Close on mane and neck in motion",
             "action": "Mane whipping; muscles rippling; raw power"},
            {"shot_id": "SH-015", "start_ms": 47000, "end_ms": 50000,
             "framing": "extreme_wide", "angle": "aerial_high", "lens": "16mm",
             "motion": "drone_tracking", "focus": "deep",
             "lighting": "overhead sun casting long shadow",
             "blocking": "Nox as small figure crossing vast plains",
             "action": "Aerial view; Nox's shadow races alongside him"},
        ],
        "dialogue": [
            {"line_id": "DL-005", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 41000, "end_ms": 49000,
             "text": "When Nox runs, the earth remembers what it was made for. "
                     "Every hoofbeat is a heartbeat. Every stride, a declaration.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0006", "scene_id": "S03", "location_id": "LOC-002",
        "title": "The Crossing",
        "start_ms": 50000, "end_ms": 60000,
        "global_visual_style": "Photorealistic cinematic; cool blue-greens with warm highlights; "
                               "water reflections and spray",
        "theme_vibe": "Obstacle and perseverance",
        "transition": "location_change",
        "transition_rationale": "Journey progresses from plains to river valley",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-016", "start_ms": 50000, "end_ms": 53500,
             "framing": "wide", "angle": "eye_level", "lens": "35mm",
             "motion": "static", "focus": "deep",
             "lighting": "midday overhead with water sparkle",
             "blocking": "Nox arrives at river bank; stops; assesses",
             "action": "Nox slows to walk, approaches water's edge cautiously"},
            {"shot_id": "SH-017", "start_ms": 53500, "end_ms": 57000,
             "framing": "medium", "angle": "low_water_level", "lens": "50mm",
             "motion": "static", "focus": "water_splash_sharp",
             "lighting": "reflected light from water surface",
             "blocking": "Nox stepping into river, water at knees",
             "action": "Nox enters water deliberately; spray catches light"},
            {"shot_id": "SH-018", "start_ms": 57000, "end_ms": 60000,
             "framing": "wide", "angle": "far_bank", "lens": "35mm",
             "motion": "static", "focus": "deep",
             "lighting": "backlit water spray",
             "blocking": "Nox crossing mid-river among boulders",
             "action": "Nox pushes through current; determination visible"},
        ],
        "dialogue": [
            {"line_id": "DL-006", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 51000, "end_ms": 59000,
             "text": "The river does not care who crosses it. It takes what it takes. "
                     "But Nox has crossed rivers before — when the herd still followed.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0007", "scene_id": "S03", "location_id": "LOC-002",
        "title": "Far Bank",
        "start_ms": 60000, "end_ms": 70000,
        "global_visual_style": "Photorealistic cinematic; transitioning from cool water tones "
                               "to warm afternoon light",
        "theme_vibe": "Triumph over obstacle",
        "transition": "continuous",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-019", "start_ms": 60000, "end_ms": 64000,
             "framing": "medium", "angle": "low_angle", "lens": "35mm",
             "motion": "tracking_alongside", "focus": "subject_sharp",
             "lighting": "water droplets catching afternoon light",
             "blocking": "Nox emerging from river, water streaming off coat",
             "action": "Nox climbs far bank; water cascades off mane and body"},
            {"shot_id": "SH-020", "start_ms": 64000, "end_ms": 67000,
             "framing": "medium_close", "angle": "eye_level", "lens": "50mm",
             "motion": "static", "focus": "body_detail",
             "lighting": "warm afternoon side light on wet coat",
             "blocking": "Nox shaking water off",
             "action": "Full body shake; water droplets explode in slow motion"},
            {"shot_id": "SH-021", "start_ms": 67000, "end_ms": 70000,
             "framing": "wide", "angle": "eye_level", "lens": "35mm",
             "motion": "slow_dolly_back", "focus": "deep",
             "lighting": "warm afternoon glow",
             "blocking": "Nox resuming walk toward treeline",
             "action": "Nox shakes once more, resumes purposeful walk inland"},
        ],
        "dialogue": [
            {"line_id": "DL-007", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 61000, "end_ms": 69000,
             "text": "On the far side, the air is different. Warmer. The grass "
                     "is taller here. Something in him knows this place.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0008", "scene_id": "S04", "location_id": "LOC-003",
        "title": "The Summit",
        "start_ms": 70000, "end_ms": 80000,
        "global_visual_style": "Photorealistic cinematic; dramatic sunset light; "
                               "long shadows; epic scale; golden and amber",
        "theme_vibe": "Majesty and solitude",
        "transition": "location_change",
        "transition_rationale": "Journey reaches climax at hilltop overlook",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-022", "start_ms": 70000, "end_ms": 74000,
             "framing": "extreme_wide", "angle": "low_angle", "lens": "24mm",
             "motion": "slow_crane_up", "focus": "deep",
             "lighting": "dramatic sunset backlight; golden rim on everything",
             "blocking": "Nox ascending final ridge; silhouette against sky",
             "action": "Nox crests the hilltop; epic silhouette moment"},
            {"shot_id": "SH-023", "start_ms": 74000, "end_ms": 77000,
             "framing": "medium", "angle": "eye_level", "lens": "50mm",
             "motion": "slow_orbit_right", "focus": "subject_sharp",
             "lighting": "golden hour wrap light",
             "blocking": "Nox at summit stone, surveying the vista",
             "action": "Nox stands at peak; wind in mane; surveys everything below"},
            {"shot_id": "SH-024", "start_ms": 77000, "end_ms": 80000,
             "framing": "close_up", "angle": "slightly_low", "lens": "85mm",
             "motion": "slow_push_in", "focus": "eyes_sharp",
             "lighting": "golden catchlight; warm wrap",
             "blocking": "Nox face against sunset sky",
             "action": "Eyes reflect the landscape; calm, knowing expression"},
        ],
        "dialogue": [
            {"line_id": "DL-008", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 71000, "end_ms": 79000,
             "text": "From the summit, the world opens. Every valley, every shadow, "
                     "every river he has crossed laid out behind him. And ahead — "
                     "just the wind, and the promise of morning.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
    {
        "clip_id": "C0009", "scene_id": "S04", "location_id": "LOC-003",
        "title": "The Last Stallion",
        "start_ms": 80000, "end_ms": 90000,
        "global_visual_style": "Photorealistic cinematic; deep sunset into blue hour; "
                               "emotional final light; warm-to-cool transition",
        "theme_vibe": "Legacy and endurance",
        "transition": "continuous",
        "cast": ("@Nox",),
        "shots": [
            {"shot_id": "SH-025", "start_ms": 80000, "end_ms": 84000,
             "framing": "extreme_wide", "angle": "aerial_high", "lens": "16mm",
             "motion": "slow_drone_orbit", "focus": "deep",
             "lighting": "last golden light on hilltop; blue shadows in valleys",
             "blocking": "Nox alone on hilltop; tiny against vast landscape",
             "action": "Final aerial orbit showing Nox's solitary majesty"},
            {"shot_id": "SH-026", "start_ms": 84000, "end_ms": 87000,
             "framing": "medium", "angle": "eye_level", "lens": "50mm",
             "motion": "static", "focus": "subject_sharp",
             "lighting": "blue hour with last warm rim light",
             "blocking": "Nox turns away from camera toward horizon",
             "action": "Nox turns; begins walking toward the last light"},
            {"shot_id": "SH-027", "start_ms": 87000, "end_ms": 90000,
             "framing": "extreme_wide", "angle": "low_angle", "lens": "24mm",
             "motion": "static_hold", "focus": "deep",
             "lighting": "silhouette against fading sky; first stars visible",
             "blocking": "Nox walking away into horizon; growing smaller",
             "action": "Nox walks into the last light; hold as figure fades to silhouette"},
        ],
        "dialogue": [
            {"line_id": "DL-009", "speaker_tag": "@Narrator",
             "voice_id": "VOICE-NARRATOR", "start_ms": 81000, "end_ms": 89000,
             "text": "They will say he was the last. But the last stallion does not "
                     "know he is the last. He only knows the next step, the next "
                     "horizon, the next breath. And that is enough.",
             "mode": "voiceover", "lip_sync": False},
        ],
    },
]


def build_location_bible() -> LocationBible:
    return LocationBible(locations=LAST_STALLION_LOCATIONS, version="v1")


def build_character_bible() -> CharacterBible:
    return CharacterBible(characters=LAST_STALLION_CHARACTERS, version="v1")


def _make_shot(clip_id: str, shot_data: dict) -> Shot:
    return Shot(
        shot_id=shot_data["shot_id"],
        clip_id=clip_id,
        start_ms=shot_data["start_ms"],
        end_ms=shot_data["end_ms"],
        duration_ms=shot_data["end_ms"] - shot_data["start_ms"],
        framing=shot_data["framing"],
        angle=shot_data["angle"],
        lens=shot_data["lens"],
        motion=shot_data["motion"],
        focus=shot_data["focus"],
        lighting=shot_data["lighting"],
        blocking=shot_data["blocking"],
        action=shot_data["action"],
    )


def _make_dialogue(clip_id: str, dl_data: dict) -> DialogueLine:
    return DialogueLine(
        line_id=dl_data["line_id"],
        speaker_tag=dl_data["speaker_tag"],
        voice_id=dl_data["voice_id"],
        clip_id=clip_id,
        start_ms=dl_data["start_ms"],
        end_ms=dl_data["end_ms"],
        text=dl_data["text"],
        language="en",
        mode=DialogueMode(dl_data["mode"]),
        lip_sync=dl_data["lip_sync"],
    )


def build_storyboard() -> list[CinematicClip]:
    """Build 9-clip THE LAST STALLION storyboard using frozen contracts."""
    location_bible = build_location_bible()
    loc_map = {loc.location_id: loc for loc in location_bible.locations}

    clips = []
    for entry in LAST_STALLION_STORYBOARD:
        clip_id = entry["clip_id"]
        loc = loc_map[entry["location_id"]]

        shots = tuple(_make_shot(clip_id, s) for s in entry["shots"])
        dialogue = tuple(_make_dialogue(clip_id, d) for d in entry["dialogue"])

        state = ContinuityState(
            location_id=entry["location_id"],
            location_version=loc.version,
        )

        clip = CinematicClip(
            clip_id=clip_id,
            scene_id=entry["scene_id"],
            location_id=entry["location_id"],
            location_version=loc.version,
            cast_tags=tuple(entry["cast"]),
            global_visual_style=entry["global_visual_style"],
            theme_vibe=entry["theme_vibe"],
            start_ms=entry["start_ms"],
            end_ms=entry["end_ms"],
            duration_ms=entry["end_ms"] - entry["start_ms"],
            shots=shots,
            dialogue_lines=dialogue,
            opening_state=state,
            closing_state=state,
            transition=TransitionType(entry["transition"]),
            transition_rationale=entry.get("transition_rationale", ""),
            transition_approved=entry.get("transition") != "continuous",
        )
        clips.append(clip)
    return clips


def validate_storyboard(clips: list[CinematicClip], target_ms: int = 90000) -> list[str]:
    """Validate storyboard timeline coverage and structure."""
    errors = []
    clip_dicts = [
        {"clip_id": c.clip_id, "start_ms": c.start_ms,
         "end_ms": c.end_ms, "duration_ms": c.duration_ms}
        for c in clips
    ]
    errors.extend(validate_timeline(clip_dicts, target_ms))

    for clip in clips:
        if not clip.global_visual_style:
            errors.append(f"{clip.clip_id}: MISSING_GLOBAL_STYLE")
        if not clip.shots:
            errors.append(f"{clip.clip_id}: NO_SHOTS")

        shot_coverage = sum(s.duration_ms for s in clip.shots)
        if shot_coverage != clip.duration_ms:
            errors.append(f"{clip.clip_id}: SHOT_DURATION_MISMATCH "
                          f"({shot_coverage} vs {clip.duration_ms})")

        for dl in clip.dialogue_lines:
            if dl.start_ms < clip.start_ms or dl.end_ms > clip.end_ms:
                errors.append(f"{clip.clip_id}/{dl.line_id}: DIALOGUE_OUTSIDE_CLIP")

    return errors
