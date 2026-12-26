"""Editorial scoring engine — evaluates topic quality for production.

Scores are INTERNAL editorial estimates, NOT YouTube performance predictions.
No fabricated metrics or fake engagement projections.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DISCLAIMER = "EDITORIAL ESTIMATE — NOT YOUTUBE PERFORMANCE PREDICTION"


@dataclass(frozen=True)
class EditorialCriteria:
    name: str
    weight: float
    min_score: int = 0
    max_score: int = 100


DEFAULT_CRITERIA = [
    EditorialCriteria("originality", 0.25),
    EditorialCriteria("viewer_value", 0.25),
    EditorialCriteria("production_feasibility", 0.20),
    EditorialCriteria("channel_fit", 0.15),
    EditorialCriteria("timeliness", 0.15),
]


@dataclass
class EditorialScore:
    criteria_scores: dict[str, int] = field(default_factory=dict)
    overall: int = 0
    reasoning: str = ""
    disclaimer: str = DISCLAIMER

    def compute(self, criteria: list[EditorialCriteria] | None = None) -> int:
        criteria = criteria or DEFAULT_CRITERIA
        if not self.criteria_scores:
            return 0
        total = 0.0
        weight_sum = 0.0
        for c in criteria:
            if c.name in self.criteria_scores:
                score = max(c.min_score, min(c.max_score, self.criteria_scores[c.name]))
                total += score * c.weight
                weight_sum += c.weight
        self.overall = round(total / weight_sum) if weight_sum > 0 else 0
        return self.overall


def score_topic(
    title: str,
    description: str,
    evidence: dict[str, Any] | None = None,
    channel_history: list[str] | None = None,
) -> EditorialScore:
    scores = {}
    reasoning_parts = []

    if evidence and evidence.get("sources"):
        scores["originality"] = min(90, 50 + len(evidence["sources"]) * 10)
        reasoning_parts.append(f"{len(evidence['sources'])} verified sources")
    else:
        scores["originality"] = 40
        reasoning_parts.append("no verified sources yet")

    if description and len(description) > 50:
        scores["viewer_value"] = 70
        reasoning_parts.append("detailed description")
    else:
        scores["viewer_value"] = 45
        reasoning_parts.append("brief description")

    scores["production_feasibility"] = 75
    reasoning_parts.append("standard production pipeline")

    if channel_history:
        overlap = any(title.lower() in h.lower() for h in channel_history)
        scores["channel_fit"] = 40 if overlap else 70
        if overlap:
            reasoning_parts.append("similar topic exists on channel")
    else:
        scores["channel_fit"] = 60
        reasoning_parts.append("no channel history to compare")

    scores["timeliness"] = 60

    result = EditorialScore(
        criteria_scores=scores,
        reasoning="; ".join(reasoning_parts),
    )
    result.compute()
    return result


def compare_topics(topics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    scored = []
    for t in topics:
        score = score_topic(
            t.get("title", ""),
            t.get("description", ""),
            t.get("evidence"),
            t.get("channel_history"),
        )
        scored.append({
            "title": t.get("title", ""),
            "overall_score": score.overall,
            "criteria": score.criteria_scores,
            "reasoning": score.reasoning,
            "disclaimer": DISCLAIMER,
        })
    return sorted(scored, key=lambda x: x["overall_score"], reverse=True)
