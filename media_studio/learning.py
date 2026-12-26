"""Learning engine — topic/format effectiveness tracking.

Correlates production decisions with outcomes to recommend improvements.
All recommendations require owner approval before action.
No fabricated performance data or false optimization claims.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TopicPerformance:
    topic: str
    category: str = ""
    times_produced: int = 0
    avg_editorial_score: float = 0.0
    avg_views: float = 0.0
    avg_retention: float = 0.0
    best_video_id: str = ""


@dataclass
class FormatPerformance:
    format_type: str
    duration_range: str = ""
    times_used: int = 0
    avg_views: float = 0.0
    avg_completion_rate: float = 0.0


@dataclass
class Recommendation:
    category: str  # topic, format, timing, thumbnail
    suggestion: str
    confidence: str = "low"  # low, medium, high
    evidence: list[str] = field(default_factory=list)
    requires_approval: bool = True


class LearningEngine:
    def __init__(self):
        self._topic_perf: dict[str, TopicPerformance] = {}
        self._format_perf: dict[str, FormatPerformance] = {}
        self._recommendations: list[Recommendation] = []

    def record_topic(self, perf: TopicPerformance):
        self._topic_perf[perf.topic] = perf

    def record_format(self, perf: FormatPerformance):
        self._format_perf[perf.format_type] = perf

    def get_topic_performance(self, topic: str) -> TopicPerformance | None:
        return self._topic_perf.get(topic)

    def get_top_topics(self, n: int = 5, by: str = "avg_views") -> list[TopicPerformance]:
        return sorted(
            self._topic_perf.values(),
            key=lambda t: getattr(t, by, 0),
            reverse=True,
        )[:n]

    def get_format_performance(self, fmt: str) -> FormatPerformance | None:
        return self._format_perf.get(fmt)

    def generate_recommendations(self) -> list[Recommendation]:
        recs = []

        topics = self.get_top_topics(3)
        if topics:
            top = topics[0]
            recs.append(Recommendation(
                category="topic",
                suggestion=f"Consider more content in '{top.topic}' category — highest avg views",
                confidence="medium" if top.times_produced >= 3 else "low",
                evidence=[f"{top.times_produced} videos, avg {top.avg_views:.0f} views"],
            ))

        formats = sorted(
            self._format_perf.values(),
            key=lambda f: f.avg_completion_rate,
            reverse=True,
        )
        if formats:
            best = formats[0]
            recs.append(Recommendation(
                category="format",
                suggestion=f"'{best.format_type}' format has best completion rate ({best.avg_completion_rate:.0%})",
                confidence="medium" if best.times_used >= 5 else "low",
                evidence=[f"{best.times_used} uses, avg {best.avg_completion_rate:.0%} completion"],
            ))

        self._recommendations = recs
        return recs

    def summary(self) -> dict[str, Any]:
        return {
            "topics_tracked": len(self._topic_perf),
            "formats_tracked": len(self._format_perf),
            "recommendations": len(self._recommendations),
            "top_topic": self.get_top_topics(1)[0].topic if self._topic_perf else None,
        }
