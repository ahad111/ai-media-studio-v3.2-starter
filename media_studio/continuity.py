"""Deterministic planning helpers; never certify visual identity or generate media."""
from decimal import Decimal, InvalidOperation

MAX_MS=120*60*1000
DURATION_QUESTION="How long should the finished video be (seconds or minutes), and what clip length do you prefer?"

def normalize_duration(value, unit):
    if unit not in {"seconds","minutes"} or isinstance(value,bool):
        raise ValueError("Use seconds or minutes")
    try:
        ms=Decimal(str(value))*(1000 if unit=="seconds" else 60000)
        if not ms.is_finite() or ms != ms.to_integral_value() or not 1 <= ms <= MAX_MS:
            raise ValueError("Mock duration must be 1 ms to 120 minutes, millisecond precision")
        return int(ms)
    except (InvalidOperation,TypeError,OverflowError):
        raise ValueError("Invalid duration") from None

def duration_profile(target_ms, preferred_clip_ms):
    if type(target_ms) is not int or type(preferred_clip_ms) is not int:
        raise ValueError(DURATION_QUESTION)
    if not 1<=target_ms<=MAX_MS or not 1<=preferred_clip_ms<=target_ms:
        raise ValueError("Invalid duration or clip length; clip cannot exceed total")
    # Avoid runaway fixture allocation. Production must batch and check provider constraints.
    if (target_ms+preferred_clip_ms-1)//preferred_clip_ms > 2000:
        raise ValueError("Mock supports at most 2000 planned clips; choose feasible clip length")
    return {"target_duration_ms":target_ms,"preferred_clip_ms":preferred_clip_ms,
            "status":"LOCAL_DEMO_DECISION_UNVERIFIED","provider_feasibility":"UNKNOWN"}

def split_timeline(target_ms, preferred_clip_ms):
    duration_profile(target_ms,preferred_clip_ms)
    return [{"clip_id":f"C{i+1:04d}","start_ms":start,"end_ms":min(start+preferred_clip_ms,target_ms),
             "duration_ms":min(preferred_clip_ms,target_ms-start)}
            for i,start in enumerate(range(0,target_ms,preferred_clip_ms))]

def validate_timeline(clips,target_ms):
    errors=[]; end=0; ids=set()
    for clip in clips:
        cid=clip.get("clip_id")
        if not cid or cid in ids: errors.append("DUPLICATE_OR_MISSING_CLIP_ID")
        ids.add(cid)
        a,b,n=(clip.get(k) for k in ("start_ms","end_ms","duration_ms"))
        if not all(type(v) is int for v in (a,b,n)):
            errors.append("INVALID_TIME"); continue
        if a!=end or b<=a or n!=b-a: errors.append("GAP_OVERLAP_OR_DURATION")
        end=b
    if not clips or end!=target_ms: errors.append("TARGET_DURATION_MISMATCH")
    return errors

def validate_character_dialogue(line,cast,voice_map,clip):
    """Structural check only; actual voice identity and lip sync require rendered evidence."""
    errors=[]
    tag=line.get("speaker_tag")
    if tag not in voice_map or line.get("voice_id")!=voice_map.get(tag): errors.append("SPEAKER_VOICE_MISMATCH")
    if line.get("mode") not in {"on_screen","off_screen","voiceover"}: errors.append("INVALID_DIALOGUE_MODE")
    if line.get("mode")=="on_screen" and (tag not in cast or line.get("lip_sync") is not True):
        errors.append("ON_SCREEN_SPEAKER_OR_LIP_SYNC_MISSING")
    a,b=line.get("start_ms"),line.get("end_ms")
    if type(a) is not int or type(b) is not int or not clip["start_ms"]<=a<b<=clip["end_ms"]: errors.append("DIALOGUE_OUTSIDE_CLIP")
    if not isinstance(line.get("text"),str) or not line["text"].strip(): errors.append("MISSING_LINE_TEXT")
    return errors

def validate_boundary(previous,next_clip):
    """Check presence of actual frame anchor and declared state; never visual QA."""
    transition=next_clip.get("transition")
    if transition=="continuous":
        anchor=previous.get("actual_closing_frame_sha256")
        if not isinstance(anchor,str) or len(anchor)!=64 or any(c not in "0123456789abcdef" for c in anchor) or next_clip.get("opening_reference_sha256")!=anchor:
            return ["MISSING_OR_MISMATCHED_ACTUAL_ANCHOR"]
        if previous.get("closing_state") is None or previous.get("closing_state")!=next_clip.get("opening_state"):
            return ["CONTINUITY_STATE_MISMATCH"]
        return []
    if transition in {"hard_cut","match_cut","dissolve","time_jump","location_change"} and next_clip.get("transition_rationale") and next_clip.get("transition_approved") is True:
        return [] # structural only; persistent state still requires independent review
    return ["UNAPPROVED_TRANSITION"]
