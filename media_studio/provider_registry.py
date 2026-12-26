"""Provider registry — R06.
Loads provider candidates from production/config/provider-registry.json.
Verifies license, capability, VRAM. Builds route preview without dispatch.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from media_studio.routing import Mode, Request, Candidate, select
from media_studio.hardware import HardwareSnapshot, check_vram_fit

REGISTRY_PATH = Path(__file__).resolve().parent.parent / "production" / "config" / "provider-registry.json"

CAPABILITY_VRAM_ESTIMATES: dict[str, int] = {
    "ollama": 4000,
    "sdxl": 5000,
    "flux-schnell": 5500,
    "zimage": 4000,
    "wan": 8200,
    "framepack": 6000,
    "wangp": 4000,
    "ltx": 5000,
    "kokoro": 500,
    "edge-tts": 0,
    "qwen-tts": 2000,
    "openvoice": 1500,
    "whisper": 1500,
    "musetalk": 4000,
    "ffmpeg": 0,
    "obs": 0,
    "searxng": 0,
    "comfy": 4000,
    "youtube": 0,
    "veo": 0,
    "kling": 0,
    "seedance": 0,
    "elevenlabs": 0,
    "claude-api": 0,
}

PAID_API_COST_ESTIMATES: dict[str, int] = {
    "veo": 50000,
    "kling": 30000,
    "seedance": 25000,
    "elevenlabs": 5000,
    "claude-api": 1000,
    "youtube": 0,
}


@dataclass(frozen=True)
class ProviderEntry:
    id: str
    name: str
    capability: str
    mode: str
    enabled: bool
    verified_license: str | None
    verified_benchmark: str | None
    verified_quote: str | None
    review_note: str
    source: str
    checked_at: str | None


class ProviderRegistry:
    def __init__(self, path: Path | None = None):
        self._path = path or REGISTRY_PATH
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        self.version = raw["version"]
        self.default_mode = raw["default_mode"]
        self.live_dispatch_enabled = raw["live_dispatch_enabled"]
        self._providers: dict[str, ProviderEntry] = {}
        for p in raw["providers"]:
            entry = ProviderEntry(
                id=p["id"], name=p["name"], capability=p["capability"],
                mode=p["mode"], enabled=p["enabled"],
                verified_license=p.get("verified_license"),
                verified_benchmark=p.get("verified_benchmark"),
                verified_quote=p.get("verified_quote"),
                review_note=p.get("review_note", ""),
                source=p.get("source", ""),
                checked_at=p.get("checked_at"),
            )
            self._providers[entry.id] = entry

    @property
    def providers(self) -> dict[str, ProviderEntry]:
        return dict(self._providers)

    def get(self, provider_id: str) -> ProviderEntry | None:
        return self._providers.get(provider_id)

    def by_capability(self, capability: str) -> list[ProviderEntry]:
        return [p for p in self._providers.values() if capability in p.capability]

    def local_providers(self) -> list[ProviderEntry]:
        return [p for p in self._providers.values() if p.mode == "local"]

    def paid_providers(self) -> list[ProviderEntry]:
        return [p for p in self._providers.values() if p.mode == "paid_api"]

    def verify_provider(self, provider_id: str, hw: HardwareSnapshot | None = None) -> dict[str, Any]:
        entry = self._providers.get(provider_id)
        if not entry:
            return {"provider_id": provider_id, "status": "UNKNOWN_PROVIDER"}

        checks: dict[str, Any] = {
            "provider_id": provider_id,
            "name": entry.name,
            "capability": entry.capability,
            "mode": entry.mode,
        }

        checks["enabled"] = entry.enabled
        checks["license_verified"] = entry.verified_license is not None
        checks["benchmark_verified"] = entry.verified_benchmark is not None
        checks["quote_verified"] = entry.verified_quote is not None

        blockers = []
        if not entry.enabled:
            blockers.append("DISABLED")
        if entry.verified_license is None:
            blockers.append("LICENSE_UNVERIFIED")
        if entry.verified_benchmark is None:
            blockers.append("BENCHMARK_UNVERIFIED")

        if entry.mode == "local" and hw:
            vram_est = CAPABILITY_VRAM_ESTIMATES.get(provider_id, 0)
            if vram_est > 0:
                fit = check_vram_fit(hw.gpu, vram_est)
                checks["vram_check"] = fit
                if not fit["fits"]:
                    blockers.append(f"VRAM_{fit['reason']}")

        if entry.mode == "paid_api":
            if entry.verified_quote is None:
                blockers.append("QUOTE_UNVERIFIED")
            blockers.append("PAID_REQUIRES_APPROVAL")

        checks["blockers"] = blockers
        checks["status"] = "BLOCKED" if blockers else "READY"
        return checks

    def to_candidates(self, *, hw: HardwareSnapshot | None = None) -> list[Candidate]:
        now = datetime.now(timezone.utc)
        future = now + timedelta(hours=1)
        candidates = []
        for entry in self._providers.values():
            is_local = entry.mode == "local"
            vram_est = CAPABILITY_VRAM_ESTIMATES.get(entry.id, 0) if is_local else 0
            cost_est = PAID_API_COST_ESTIMATES.get(entry.id, 0) if not is_local else 0

            candidates.append(Candidate(
                provider_id=entry.id,
                capabilities=(entry.capability,),
                local=is_local,
                enabled_fixture=entry.enabled,
                rights_fixture=entry.verified_license is not None,
                quality_fixture=50,
                required_vram_mb=vram_est,
                quote_microusd=cost_est,
                quote_expires=future,
                cost_known=entry.verified_quote is not None or cost_est == 0,
            ))
        return candidates

    def route_preview(self, capability: str, hw: HardwareSnapshot | None = None,
                      mode: Mode = Mode.FREE) -> dict[str, Any]:
        candidates = self.to_candidates(hw=hw)
        cap_candidates = [c for c in candidates if capability in c.capabilities]

        if not cap_candidates:
            return {
                "capability": capability, "mode": mode.value,
                "status": "NO_CANDIDATES", "would_select": None,
                "all_rejected": {}, "note": f"No providers registered for '{capability}'",
            }

        req = Request(
            scope="preview", revision_hash="preview",
            capability=capability, quality_floor=0,
            max_vram_mb=hw.gpu.vram_mb if hw and hw.gpu else 0,
            mode=mode,
        )

        result = select(req, cap_candidates)
        return {
            "capability": capability, "mode": mode.value,
            "status": result["status"],
            "would_select": result.get("provider_id"),
            "estimated_cost_microusd": result.get("max_microusd"),
            "all_rejected": result.get("rejected", {}),
            "live_dispatch": False,
            "evidence_class": "SYNTHETIC_FIXTURE",
        }
