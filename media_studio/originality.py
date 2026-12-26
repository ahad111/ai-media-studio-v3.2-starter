"""Originality engine — ensures content provides genuine value.

Checks for content overlap with channel history, ensures unique angle,
and tracks viewer payoff commitments.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any


@dataclass
class OriginalityCheck:
    topic: str
    max_similarity: float = 0.0
    most_similar_to: str = ""
    unique_angle: str = ""
    viewer_payoff: str = ""
    owner_perspective: str = ""
    is_original: bool = True
    findings: list[str] = field(default_factory=list)

    SIMILARITY_THRESHOLD = 0.65


def check_originality(
    topic: str,
    description: str = "",
    channel_history: list[dict[str, str]] | None = None,
    unique_angle: str = "",
    viewer_payoff: str = "",
    owner_perspective: str = "",
) -> OriginalityCheck:
    result = OriginalityCheck(
        topic=topic,
        unique_angle=unique_angle,
        viewer_payoff=viewer_payoff,
        owner_perspective=owner_perspective,
    )

    if channel_history:
        for entry in channel_history:
            prev_title = entry.get("title", "")
            prev_desc = entry.get("description", "")
            title_sim = SequenceMatcher(None, topic.lower(), prev_title.lower()).ratio()
            desc_sim = 0.0
            if description and prev_desc:
                desc_sim = SequenceMatcher(None, description.lower(), prev_desc.lower()).ratio()
            combined = max(title_sim, desc_sim)
            if combined > result.max_similarity:
                result.max_similarity = combined
                result.most_similar_to = prev_title

    if result.max_similarity >= OriginalityCheck.SIMILARITY_THRESHOLD:
        result.is_original = False
        result.findings.append(
            f"High similarity ({result.max_similarity:.0%}) to '{result.most_similar_to}'"
        )

    if not unique_angle:
        result.findings.append("No unique angle defined — risk of generic content")

    if not viewer_payoff:
        result.findings.append("No viewer payoff specified — unclear value proposition")

    return result


def compute_content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@dataclass
class ReuseFinding:
    source_id: str
    similarity: float
    passage: str


def detect_reuse(
    new_text: str,
    existing_texts: dict[str, str],
    threshold: float = 0.7,
) -> list[ReuseFinding]:
    findings = []
    new_sentences = [s.strip() for s in new_text.split(".") if len(s.strip()) > 20]

    for source_id, existing in existing_texts.items():
        existing_sentences = [s.strip() for s in existing.split(".") if len(s.strip()) > 20]
        for ns in new_sentences:
            for es in existing_sentences:
                sim = SequenceMatcher(None, ns.lower(), es.lower()).ratio()
                if sim >= threshold:
                    findings.append(ReuseFinding(
                        source_id=source_id,
                        similarity=sim,
                        passage=ns[:100],
                    ))
                    break

    return findings
