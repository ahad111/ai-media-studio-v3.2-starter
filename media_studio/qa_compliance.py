"""R09: QA + compliance — independent quality review, rights/disclosure, release gates."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


RELEASE_BLOCKERS = [
    "MOCK_ONLY",
    "NO_INDEPENDENT_POLICY_CHECK",
    "NO_RIGHTS_EVIDENCE",
    "NO_RENDERED_VIDEO",
    "NO_CONTINUITY_EVIDENCE",
    "NO_AUTHENTICATED_RELEASE_APPROVAL",
    "NO_YOUTUBE_INTEGRATION",
]

DISCLOSURE_TEMPLATE = {
    "ai_generated": True,
    "ai_tools_used": [],
    "human_review": False,
    "human_reviewer": None,
    "original_content": True,
    "third_party_assets": [],
    "music_license": None,
    "voice_consent": None,
    "publication_approved": False,
}


@dataclass(frozen=True)
class QualityCheckResult:
    check_id: str
    category: str
    passed: bool
    detail: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass(frozen=True)
class ComplianceReport:
    run_id: str
    checks: tuple[QualityCheckResult, ...]
    release_allowed: bool
    blockers: tuple[str, ...]
    disclosure: dict
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def check_originality(content_source: str, claim_status: str | None = None) -> QualityCheckResult:
    if content_source == "owner_provided":
        return QualityCheckResult("QC-ORIG-001", "originality", True,
                                  "Owner-provided original content")
    if content_source == "fixture":
        return QualityCheckResult("QC-ORIG-002", "originality", True,
                                  "Fixture content — not for publication")
    return QualityCheckResult("QC-ORIG-003", "originality", False,
                              f"Unknown content source: {content_source}")


def check_rights(assets: list[dict]) -> QualityCheckResult:
    if not assets:
        return QualityCheckResult("QC-RIGHTS-001", "rights", True,
                                  "No external assets — rights check passes")
    for asset in assets:
        if not asset.get("license"):
            return QualityCheckResult("QC-RIGHTS-002", "rights", False,
                                      f"Missing license for asset: {asset.get('id', 'unknown')}")
        if asset.get("license") == "UNKNOWN":
            return QualityCheckResult("QC-RIGHTS-003", "rights", False,
                                      f"Unknown license for asset: {asset.get('id', 'unknown')}")
    return QualityCheckResult("QC-RIGHTS-004", "rights", True,
                              f"All {len(assets)} assets have valid licenses")


def check_disclosure(disclosure: dict) -> QualityCheckResult:
    if not disclosure.get("ai_generated"):
        return QualityCheckResult("QC-DISC-001", "disclosure", False,
                                  "AI-generated flag must be True")
    if not disclosure.get("ai_tools_used"):
        return QualityCheckResult("QC-DISC-002", "disclosure", False,
                                  "Must list AI tools used")
    if disclosure.get("publication_approved") and not disclosure.get("human_review"):
        return QualityCheckResult("QC-DISC-003", "disclosure", False,
                                  "Publication requires human review")
    return QualityCheckResult("QC-DISC-004", "disclosure", True,
                              "Disclosure complete and valid")


def check_budget_compliance(total_spent_microusd: int, cap_microusd: int) -> QualityCheckResult:
    if total_spent_microusd > cap_microusd:
        return QualityCheckResult("QC-BUDGET-001", "budget", False,
                                  f"Overspent: {total_spent_microusd} > {cap_microusd} micro-USD")
    return QualityCheckResult("QC-BUDGET-002", "budget", True,
                              f"Within budget: {total_spent_microusd}/{cap_microusd} micro-USD")


def check_continuity(clips: list[dict]) -> QualityCheckResult:
    if not clips:
        return QualityCheckResult("QC-CONT-001", "continuity", False, "No clips provided")
    total_ms = sum(c.get("duration_ms", 0) for c in clips)
    if total_ms <= 0:
        return QualityCheckResult("QC-CONT-002", "continuity", False,
                                  "Zero total duration")
    for i, clip in enumerate(clips):
        if not clip.get("clip_id"):
            return QualityCheckResult("QC-CONT-003", "continuity", False,
                                      f"Clip {i} missing clip_id")
    for i in range(len(clips) - 1):
        if clips[i].get("transition_to_next") is None:
            return QualityCheckResult("QC-CONT-004", "continuity", False,
                                      f"Clip {clips[i]['clip_id']} missing transition_to_next")
    return QualityCheckResult("QC-CONT-005", "continuity", True,
                              f"{len(clips)} clips, {total_ms}ms, transitions defined")


def check_render_evidence(manifest: dict | None) -> QualityCheckResult:
    if not manifest:
        return QualityCheckResult("QC-REND-001", "render", False,
                                  "No render manifest — no video evidence")
    if manifest.get("asset_origin") == "TEST_PATTERN":
        return QualityCheckResult("QC-REND-002", "render", False,
                                  "Test patterns only — not actual rendered video")
    if manifest.get("evidence_class") == "SYNTHETIC_FIXTURE":
        return QualityCheckResult("QC-REND-003", "render", False,
                                  "Synthetic fixture — no real media")
    if not manifest.get("content_hash"):
        return QualityCheckResult("QC-REND-004", "render", False,
                                  "No content hash — render not verified")
    return QualityCheckResult("QC-REND-005", "render", True,
                              "Rendered video with verified hash")


def check_policy(mode: str, paid_approved: bool = False) -> QualityCheckResult:
    if mode == "FREE_ONLY":
        return QualityCheckResult("QC-POL-001", "policy", True,
                                  "FREE_ONLY mode — no paid API risk")
    if mode in ("HYBRID", "PREMIUM", "ADAPTIVE") and not paid_approved:
        return QualityCheckResult("QC-POL-002", "policy", False,
                                  f"{mode} mode requires explicit paid API approval")
    if mode in ("HYBRID", "PREMIUM", "ADAPTIVE") and paid_approved:
        return QualityCheckResult("QC-POL-003", "policy", True,
                                  f"{mode} mode with paid approval")
    return QualityCheckResult("QC-POL-004", "policy", False,
                              f"Unknown mode: {mode}")


def check_release_gate(core_release: dict) -> QualityCheckResult:
    if core_release.get("allowed"):
        return QualityCheckResult("QC-GATE-001", "release_gate", True,
                                  "Release gate: ALLOWED")
    reasons = core_release.get("reasons", [])
    return QualityCheckResult("QC-GATE-002", "release_gate", False,
                              f"Release BLOCKED: {', '.join(reasons)}")


def build_disclosure(tools_used: list[str],
                     human_reviewed: bool = False,
                     reviewer: str | None = None) -> dict:
    d = dict(DISCLOSURE_TEMPLATE)
    d["ai_tools_used"] = tools_used
    d["human_review"] = human_reviewed
    d["human_reviewer"] = reviewer
    return d


def run_compliance_suite(
    run_id: str,
    content_source: str = "fixture",
    assets: list[dict] | None = None,
    disclosure: dict | None = None,
    total_spent_microusd: int = 0,
    cap_microusd: int = 0,
    clips: list[dict] | None = None,
    render_manifest: dict | None = None,
    mode: str = "FREE_ONLY",
    paid_approved: bool = False,
    core_release: dict | None = None,
) -> ComplianceReport:
    checks = []
    checks.append(check_originality(content_source))
    checks.append(check_rights(assets or []))
    if disclosure:
        checks.append(check_disclosure(disclosure))
    else:
        checks.append(QualityCheckResult("QC-DISC-SKIP", "disclosure", False,
                                         "No disclosure provided"))
    checks.append(check_budget_compliance(total_spent_microusd, cap_microusd))
    checks.append(check_continuity(clips or []))
    checks.append(check_render_evidence(render_manifest))
    checks.append(check_policy(mode, paid_approved))
    if core_release:
        checks.append(check_release_gate(core_release))
    else:
        checks.append(QualityCheckResult("QC-GATE-SKIP", "release_gate", False,
                                         "Release gate not evaluated"))

    all_passed = all(c.passed for c in checks)
    blockers = tuple(c.detail for c in checks if not c.passed)

    return ComplianceReport(
        run_id=run_id,
        checks=tuple(checks),
        release_allowed=all_passed,
        blockers=blockers,
        disclosure=disclosure or dict(DISCLOSURE_TEMPLATE),
    )
