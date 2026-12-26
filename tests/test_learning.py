"""Tests for learning engine."""
import unittest

from media_studio.learning import (
    LearningEngine,
    TopicPerformance,
    FormatPerformance,
    Recommendation,
)


class TestTopicTracking(unittest.TestCase):
    def test_record_and_get(self):
        engine = LearningEngine()
        perf = TopicPerformance(topic="AI", times_produced=5, avg_views=1000)
        engine.record_topic(perf)
        result = engine.get_topic_performance("AI")
        self.assertIsNotNone(result)
        self.assertEqual(result.avg_views, 1000)

    def test_top_topics(self):
        engine = LearningEngine()
        engine.record_topic(TopicPerformance(topic="A", avg_views=100))
        engine.record_topic(TopicPerformance(topic="B", avg_views=500))
        engine.record_topic(TopicPerformance(topic="C", avg_views=300))
        top = engine.get_top_topics(2)
        self.assertEqual(len(top), 2)
        self.assertEqual(top[0].topic, "B")

    def test_missing_topic(self):
        engine = LearningEngine()
        self.assertIsNone(engine.get_topic_performance("missing"))


class TestFormatTracking(unittest.TestCase):
    def test_record_and_get(self):
        engine = LearningEngine()
        perf = FormatPerformance(format_type="narrative", times_used=10, avg_completion_rate=0.65)
        engine.record_format(perf)
        result = engine.get_format_performance("narrative")
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result.avg_completion_rate, 0.65)


class TestRecommendations(unittest.TestCase):
    def test_generates_from_data(self):
        engine = LearningEngine()
        engine.record_topic(TopicPerformance(topic="Tech", times_produced=5, avg_views=2000))
        engine.record_format(FormatPerformance(format_type="short", times_used=8, avg_completion_rate=0.75))
        recs = engine.generate_recommendations()
        self.assertGreater(len(recs), 0)

    def test_all_require_approval(self):
        engine = LearningEngine()
        engine.record_topic(TopicPerformance(topic="A", avg_views=100))
        recs = engine.generate_recommendations()
        for r in recs:
            self.assertTrue(r.requires_approval)

    def test_empty_no_recs(self):
        engine = LearningEngine()
        recs = engine.generate_recommendations()
        self.assertEqual(len(recs), 0)

    def test_low_confidence_few_samples(self):
        engine = LearningEngine()
        engine.record_topic(TopicPerformance(topic="X", times_produced=1, avg_views=50))
        recs = engine.generate_recommendations()
        topic_recs = [r for r in recs if r.category == "topic"]
        if topic_recs:
            self.assertEqual(topic_recs[0].confidence, "low")


class TestSummary(unittest.TestCase):
    def test_summary_empty(self):
        engine = LearningEngine()
        s = engine.summary()
        self.assertEqual(s["topics_tracked"], 0)
        self.assertIsNone(s["top_topic"])

    def test_summary_with_data(self):
        engine = LearningEngine()
        engine.record_topic(TopicPerformance(topic="AI", avg_views=1000))
        s = engine.summary()
        self.assertEqual(s["topics_tracked"], 1)
        self.assertEqual(s["top_topic"], "AI")


if __name__ == "__main__":
    unittest.main()
