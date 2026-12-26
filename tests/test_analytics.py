"""Tests for analytics engine."""
import unittest

from media_studio.analytics import (
    AnalyticsEngine,
    MetricSnapshot,
    ChannelHealth,
    CostRecord,
)


class TestMetricSnapshots(unittest.TestCase):
    def test_record_and_retrieve(self):
        engine = AnalyticsEngine()
        snap = MetricSnapshot(video_id="v1", views=100, window="24h")
        engine.record_snapshot(snap)
        result = engine.get_snapshots("v1")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].views, 100)

    def test_multiple_snapshots(self):
        engine = AnalyticsEngine()
        engine.record_snapshot(MetricSnapshot(video_id="v1", views=100, window="24h"))
        engine.record_snapshot(MetricSnapshot(video_id="v1", views=500, window="7d"))
        result = engine.get_snapshots("v1")
        self.assertEqual(len(result), 2)

    def test_empty(self):
        engine = AnalyticsEngine()
        self.assertEqual(engine.get_snapshots("nonexistent"), [])


class TestCostTracking(unittest.TestCase):
    def test_record_cost(self):
        engine = AnalyticsEngine()
        cost = CostRecord(run_id="r1", provider="edge-tts", operation="tts", amount_micro_usd=0)
        engine.record_cost(cost)
        costs = engine.get_run_costs("r1")
        self.assertEqual(len(costs), 1)

    def test_total_cost(self):
        engine = AnalyticsEngine()
        engine.record_cost(CostRecord(run_id="r1", provider="a", operation="x", amount_micro_usd=100))
        engine.record_cost(CostRecord(run_id="r1", provider="b", operation="y", amount_micro_usd=200))
        self.assertEqual(engine.total_cost_micro_usd("r1"), 300)

    def test_total_cost_all(self):
        engine = AnalyticsEngine()
        engine.record_cost(CostRecord(run_id="r1", provider="a", operation="x", amount_micro_usd=100))
        engine.record_cost(CostRecord(run_id="r2", provider="b", operation="y", amount_micro_usd=50))
        self.assertEqual(engine.total_cost_micro_usd(), 150)

    def test_free_only(self):
        engine = AnalyticsEngine()
        engine.record_cost(CostRecord(run_id="r1", provider="edge-tts", operation="tts", amount_micro_usd=0))
        engine.record_cost(CostRecord(run_id="r1", provider="flux", operation="image", amount_micro_usd=0))
        self.assertEqual(engine.total_cost_micro_usd("r1"), 0)


class TestChannelHealth(unittest.TestCase):
    def test_record_and_get(self):
        engine = AnalyticsEngine()
        health = ChannelHealth(channel_id="ch1", total_subscribers=1000, total_videos=50)
        engine.record_channel_health(health)
        result = engine.get_channel_health("ch1")
        self.assertIsNotNone(result)
        self.assertEqual(result.total_subscribers, 1000)

    def test_missing_channel(self):
        engine = AnalyticsEngine()
        self.assertIsNone(engine.get_channel_health("nonexistent"))

    def test_growth_summary(self):
        engine = AnalyticsEngine()
        health = ChannelHealth(
            channel_id="ch1", total_subscribers=5000,
            total_videos=100, total_views=500000,
            videos_last_30d=4, avg_views_last_30d=2500,
        )
        engine.record_channel_health(health)
        summary = engine.growth_summary("ch1")
        self.assertEqual(summary["subscribers"], 5000)
        self.assertEqual(summary["cadence_30d"], 4)

    def test_growth_no_data(self):
        engine = AnalyticsEngine()
        summary = engine.growth_summary("missing")
        self.assertEqual(summary["status"], "no_data")


class TestVideoComparison(unittest.TestCase):
    def test_compare(self):
        engine = AnalyticsEngine()
        engine.record_snapshot(MetricSnapshot(video_id="v1", views=100))
        engine.record_snapshot(MetricSnapshot(video_id="v2", views=500))
        result = engine.compare_videos(["v1", "v2"])
        self.assertEqual(result.best_performing, "v2")

    def test_compare_no_data(self):
        engine = AnalyticsEngine()
        result = engine.compare_videos(["v1", "v2"])
        self.assertEqual(result.recommendation, "Insufficient data for comparison")

    def test_disclaimer(self):
        engine = AnalyticsEngine()
        result = engine.compare_videos(["v1"])
        self.assertIn("not predictive", result.disclaimer.lower())


if __name__ == "__main__":
    unittest.main()
