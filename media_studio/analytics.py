"""Analytics engine — owner-authorized YouTube metrics collection.

Requires explicit authorization to fetch real data.
No fabricated metrics, engagement, or performance claims.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class MetricSnapshot:
    video_id: str
    captured_at: str = ""
    window: str = ""  # 24h, 48h, 7d, 30d
    views: int = 0
    watch_time_minutes: float = 0.0
    average_view_duration_seconds: float = 0.0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    subscribers_gained: int = 0
    subscribers_lost: int = 0
    estimated_revenue: float = 0.0
    retention_curve: list[float] = field(default_factory=list)
    source: str = "mock"


@dataclass
class ChannelHealth:
    channel_id: str
    captured_at: str = ""
    total_subscribers: int = 0
    total_videos: int = 0
    total_views: int = 0
    videos_last_30d: int = 0
    avg_views_last_30d: float = 0.0
    source: str = "mock"


@dataclass
class CostRecord:
    run_id: str
    provider: str
    operation: str
    amount_micro_usd: int = 0
    duration_seconds: float = 0.0
    gpu_memory_mb: int = 0
    timestamp: str = ""


@dataclass
class PerformanceComparison:
    video_ids: list[str] = field(default_factory=list)
    best_performing: str = ""
    metric: str = "views"
    recommendation: str = ""
    disclaimer: str = "Based on available data — not predictive"


class AnalyticsEngine:
    """Mock analytics — no real API calls without authorization."""

    def __init__(self, authorized: bool = False):
        self.authorized = authorized
        self._snapshots: dict[str, list[MetricSnapshot]] = {}
        self._costs: list[CostRecord] = []
        self._channel_health: dict[str, ChannelHealth] = {}

    def record_snapshot(self, snapshot: MetricSnapshot):
        if snapshot.video_id not in self._snapshots:
            self._snapshots[snapshot.video_id] = []
        self._snapshots[snapshot.video_id].append(snapshot)

    def get_snapshots(self, video_id: str) -> list[MetricSnapshot]:
        return self._snapshots.get(video_id, [])

    def record_cost(self, cost: CostRecord):
        self._costs.append(cost)

    def get_run_costs(self, run_id: str) -> list[CostRecord]:
        return [c for c in self._costs if c.run_id == run_id]

    def total_cost_micro_usd(self, run_id: str | None = None) -> int:
        costs = self.get_run_costs(run_id) if run_id else self._costs
        return sum(c.amount_micro_usd for c in costs)

    def record_channel_health(self, health: ChannelHealth):
        self._channel_health[health.channel_id] = health

    def get_channel_health(self, channel_id: str) -> ChannelHealth | None:
        return self._channel_health.get(channel_id)

    def compare_videos(
        self,
        video_ids: list[str],
        metric: str = "views",
    ) -> PerformanceComparison:
        comparison = PerformanceComparison(video_ids=video_ids, metric=metric)

        best_value = -1
        for vid in video_ids:
            snapshots = self.get_snapshots(vid)
            if not snapshots:
                continue
            latest = snapshots[-1]
            value = getattr(latest, metric, 0)
            if isinstance(value, (int, float)) and value > best_value:
                best_value = value
                comparison.best_performing = vid

        if comparison.best_performing:
            comparison.recommendation = (
                f"Video {comparison.best_performing} leads on {metric}"
            )
        else:
            comparison.recommendation = "Insufficient data for comparison"

        return comparison

    def growth_summary(self, channel_id: str) -> dict[str, Any]:
        health = self.get_channel_health(channel_id)
        if not health:
            return {"status": "no_data", "channel_id": channel_id}

        return {
            "channel_id": channel_id,
            "subscribers": health.total_subscribers,
            "videos": health.total_videos,
            "total_views": health.total_views,
            "cadence_30d": health.videos_last_30d,
            "avg_views_30d": health.avg_views_last_30d,
            "source": health.source,
        }
