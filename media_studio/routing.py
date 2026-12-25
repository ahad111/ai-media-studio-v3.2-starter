"""Deterministic fixture-only planner. Never imports/calls a media provider.
All quality/cost/capability values accepted here are synthetic test inputs.
Production must authenticate evidence, quotes and user approval server-side.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class RouteError(ValueError):
    pass

class Mode(str, Enum):
    FREE = "FREE_ONLY"
    HYBRID = "HYBRID"
    PREMIUM = "CINEMATIC_PREMIUM"
    ADAPTIVE = "ADAPTIVE"

def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise RouteError(f"INVALID_{label}")
    return value

@dataclass(frozen=True)
class Request:
    scope: str
    revision_hash: str
    capability: str
    quality_floor: int
    max_vram_mb: int
    mode: Mode
    paid_authorized: bool = False
    remaining_microusd: int = 0
    pinned_provider: str | None = None

@dataclass(frozen=True)
class Candidate:
    provider_id: str
    capabilities: tuple[str, ...]
    local: bool
    enabled_fixture: bool
    rights_fixture: bool
    quality_fixture: int
    required_vram_mb: int
    quote_microusd: int
    quote_expires: datetime
    # A provider with an unknown worst-case cost is excluded; do not pass zero.
    cost_known: bool = True

def select(req: Request, candidates: list[Candidate], *, at: datetime | None = None):
    """Return an explainable selection or blocked; no reservation or live dispatch."""
    at = at or datetime.now(timezone.utc)
    if at.tzinfo is None or not req.scope or not req.revision_hash or not req.capability:
        raise RouteError("INVALID_REQUEST")
    if not isinstance(req.mode, Mode) or type(req.paid_authorized) is not bool:
        raise RouteError("INVALID_MODE")
    integer(req.quality_floor,"QUALITY")
    if req.quality_floor > 100:
        raise RouteError("INVALID_QUALITY")
    integer(req.max_vram_mb,"VRAM")
    integer(req.remaining_microusd,"BUDGET")
    if len({c.provider_id for c in candidates}) != len(candidates):
        raise RouteError("DUPLICATE_PROVIDER")
    valid, rejected = [], {}
    for c in candidates:
        integer(c.quality_fixture,"QUALITY")
        integer(c.quote_microusd,"QUOTE")
        integer(c.required_vram_mb,"VRAM")
        if c.quality_fixture > 100 or c.quote_expires.tzinfo is None:
            raise RouteError("INVALID_CANDIDATE")
        reason = None
        if not c.enabled_fixture or not c.rights_fixture: reason = "UNVERIFIED_OR_DISABLED"
        elif req.capability not in c.capabilities: reason = "CAPABILITY"
        elif c.quality_fixture < req.quality_floor: reason = "QUALITY"
        elif c.local and c.required_vram_mb > req.max_vram_mb: reason = "VRAM"
        elif not c.cost_known or c.quote_expires <= at: reason = "QUOTE_UNKNOWN_OR_EXPIRED"
        elif req.pinned_provider and c.provider_id != req.pinned_provider: reason = "CONTINUITY_PIN"
        elif req.mode == Mode.FREE and (not c.local or c.quote_microusd != 0): reason = "FREE_ONLY"
        elif c.quote_microusd > 0 and not req.paid_authorized: reason = "NO_PAID_APPROVAL"
        elif c.quote_microusd > req.remaining_microusd: reason = "BUDGET"
        if reason: rejected[c.provider_id] = reason
        else: valid.append(c)
    # Premium ranks quality first; other modes use cost first among candidates
    # meeting the same pre-agreed floor. Hybrid/adaptive differ at profile/workflow level.
    def rank(c):
        if req.mode == Mode.PREMIUM:
            return (-c.quality_fixture, c.quote_microusd, not c.local, c.provider_id)
        return (c.quote_microusd, not c.local, -c.quality_fixture, c.provider_id)
    chosen = min(valid,key=rank) if valid else None
    return {"status":"FIXTURE_SELECTED" if chosen else "BLOCKED",
            "evidence_class":"SYNTHETIC_FIXTURE", "live_dispatch":False,
            "scope":req.scope,"revision_hash":req.revision_hash,"mode":req.mode.value,
            "provider_id":chosen.provider_id if chosen else None,
            "max_microusd":chosen.quote_microusd if chosen else None,
            "rejected":rejected}
