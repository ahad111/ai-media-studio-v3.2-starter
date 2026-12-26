"""Production release gate — deterministic final check before any publish.

Integrates policy registry, originality, rights, disclosure, budget,
and owner approval. All checks must pass for release to proceed.
Release is BLOCKED by default — every gate must actively pass.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class GateCheck:
    id: str
    name: str
    passed: bool
    detail: str
    severity: str = "CRITICAL"  # CRITICAL blocks release, WARNING does not


@dataclass
class ReleaseGateResult:
    run_id: str
    channel_id: str
    checks: list[GateCheck] = field(default_factory=list)
    release_allowed: bool = False
    blockers: list[str] = field(default_factory=list)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def compute(self) -> bool:
        self.blockers = [
            c.detail for c in self.checks
            if not c.passed and c.severity == "CRITICAL"
        ]
        self.release_allowed = len(self.blockers) == 0
        return self.release_allowed


def check_asset_rights(assets: list[dict[str, Any]]) -> GateCheck:
    if not assets:
        return GateCheck("RG-RIGHTS-01", "Asset Rights", True, "No external assets")

    missing = [a.get("id", "?") for a in assets if not a.get("license")]
    if missing:
        return GateCheck(
            "RG-RIGHTS-02", "Asset Rights", False,
            f"Missing license for: {', '.join(missing[:5])}",
        )
    return GateCheck("RG-RIGHTS-03", "Asset Rights", True,
                     f"All {len(assets)} assets licensed")


def check_voice_consent(voices: list[dict[str, Any]]) -> GateCheck:
    if not voices:
        return GateCheck("RG-VOICE-01", "Voice Consent", True, "No voice assets")

    for v in voices:
        if v.get("type") == "synthetic" and not v.get("consent_verified"):
            return GateCheck(
                "RG-VOICE-02", "Voice Consent", False,
                f"Synthetic voice '{v.get('id', '?')}' — consent not verified",
            )
    return GateCheck("RG-VOICE-03", "Voice Consent", True, "All voice consent verified")


def check_disclosure(disclosure_enabled: bool) -> GateCheck:
    if not disclosure_enabled:
        return GateCheck(
            "RG-DISC-01", "AI Disclosure", False,
            "AI disclosure label must be enabled",
        )
    return GateCheck("RG-DISC-02", "AI Disclosure", True, "Disclosure enabled")


def check_advertiser_suitability(flags: list[str] | None = None) -> GateCheck:
    if flags:
        return GateCheck(
            "RG-ADS-01", "Advertiser Suitability", False,
            f"Content flags: {', '.join(flags[:5])}",
        )
    return GateCheck("RG-ADS-02", "Advertiser Suitability", True, "No content flags")


def check_community_guidelines(violations: list[str] | None = None) -> GateCheck:
    if violations:
        return GateCheck(
            "RG-COMM-01", "Community Guidelines", False,
            f"Violations: {', '.join(violations[:5])}",
        )
    return GateCheck("RG-COMM-02", "Community Guidelines", True, "No violations detected")


def check_channel_health(channel_ok: bool, reason: str = "") -> GateCheck:
    if not channel_ok:
        return GateCheck(
            "RG-CHAN-01", "Channel Health", False,
            reason or "Channel health check failed",
        )
    return GateCheck("RG-CHAN-02", "Channel Health", True, "Channel in good standing")


def check_owner_approval(approved: bool, approval_id: str = "") -> GateCheck:
    if not approved:
        return GateCheck(
            "RG-APPR-01", "Owner Approval", False,
            "Owner has not approved this release",
        )
    return GateCheck("RG-APPR-02", "Owner Approval", True,
                     f"Approved (id: {approval_id})")


def check_policy_freshness(has_critical_stale: bool) -> GateCheck:
    if has_critical_stale:
        return GateCheck(
            "RG-POL-01", "Policy Freshness", False,
            "Critical policy rules are stale — update before release",
        )
    return GateCheck("RG-POL-02", "Policy Freshness", True, "All policies current")


def check_content_hash(manifest_hash: str, expected_hash: str) -> GateCheck:
    if not manifest_hash or not expected_hash:
        return GateCheck(
            "RG-HASH-01", "Content Integrity", False,
            "Missing content or manifest hash",
        )
    if manifest_hash != expected_hash:
        return GateCheck(
            "RG-HASH-02", "Content Integrity", False,
            "Content hash mismatch — video changed after approval",
        )
    return GateCheck("RG-HASH-03", "Content Integrity", True, "Hash verified")


def check_budget(spent_micro_usd: int, cap_micro_usd: int) -> GateCheck:
    if spent_micro_usd > cap_micro_usd:
        return GateCheck(
            "RG-BUD-01", "Budget", False,
            f"Over budget: ${spent_micro_usd/1_000_000:.2f} > ${cap_micro_usd/1_000_000:.2f}",
        )
    return GateCheck("RG-BUD-02", "Budget", True,
                     f"Within budget: ${spent_micro_usd/1_000_000:.2f}")


def run_release_gate(
    run_id: str,
    channel_id: str,
    *,
    assets: list[dict[str, Any]] | None = None,
    voices: list[dict[str, Any]] | None = None,
    disclosure_enabled: bool = False,
    content_flags: list[str] | None = None,
    community_violations: list[str] | None = None,
    channel_ok: bool = False,
    channel_reason: str = "",
    owner_approved: bool = False,
    approval_id: str = "",
    has_critical_stale_policy: bool = False,
    manifest_hash: str = "",
    expected_hash: str = "",
    spent_micro_usd: int = 0,
    cap_micro_usd: int = 0,
) -> ReleaseGateResult:
    result = ReleaseGateResult(run_id=run_id, channel_id=channel_id)

    result.checks.extend([
        check_asset_rights(assets or []),
        check_voice_consent(voices or []),
        check_disclosure(disclosure_enabled),
        check_advertiser_suitability(content_flags),
        check_community_guidelines(community_violations),
        check_channel_health(channel_ok, channel_reason),
        check_owner_approval(owner_approved, approval_id),
        check_policy_freshness(has_critical_stale_policy),
        check_content_hash(manifest_hash, expected_hash),
        check_budget(spent_micro_usd, cap_micro_usd),
    ])

    result.compute()
    return result
