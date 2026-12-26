"""Tests for editorial scoring engine."""
import unittest

from media_studio.editorial import (
    DISCLAIMER,
    DEFAULT_CRITERIA,
    EditorialCriteria,
    EditorialScore,
    score_topic,
    compare_topics,
)


class TestEditorialCriteria(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(len(DEFAULT_CRITERIA), 5)
        total_weight = sum(c.weight for c in DEFAULT_CRITERIA)
        self.assertAlmostEqual(total_weight, 1.0)

    def test_frozen(self):
        c = EditorialCriteria("test", 0.5)
        with self.assertRaises(AttributeError):
            c.name = "changed"


class TestEditorialScore(unittest.TestCase):
    def test_empty_scores(self):
        s = EditorialScore()
        result = s.compute()
        self.assertEqual(result, 0)

    def test_compute(self):
        s = EditorialScore(criteria_scores={
            "originality": 80,
            "viewer_value": 70,
            "production_feasibility": 60,
            "channel_fit": 50,
            "timeliness": 40,
        })
        result = s.compute()
        self.assertGreater(result, 0)
        self.assertLessEqual(result, 100)
        self.assertEqual(s.overall, result)

    def test_clamped(self):
        s = EditorialScore(criteria_scores={
            "originality": 150,
            "viewer_value": -20,
        })
        s.compute()
        self.assertGreater(s.overall, 0)
        self.assertLessEqual(s.overall, 100)

    def test_disclaimer(self):
        s = EditorialScore()
        self.assertEqual(s.disclaimer, DISCLAIMER)


class TestScoreTopic(unittest.TestCase):
    def test_basic(self):
        result = score_topic("AI Testing", "A deep exploration of testing AI systems")
        self.assertGreater(result.overall, 0)
        self.assertIn("originality", result.criteria_scores)

    def test_with_evidence(self):
        evidence = {"sources": ["paper1", "paper2", "paper3"]}
        result = score_topic("Research Topic", "Deep dive", evidence=evidence)
        self.assertGreater(result.criteria_scores["originality"], 50)

    def test_no_evidence(self):
        result = score_topic("Simple Topic", "Short")
        self.assertEqual(result.criteria_scores["originality"], 40)

    def test_with_channel_history_overlap(self):
        result = score_topic("AI Testing", "desc", channel_history=["AI Testing Guide"])
        self.assertEqual(result.criteria_scores["channel_fit"], 40)

    def test_with_channel_history_unique(self):
        result = score_topic("Quantum Computing", "desc", channel_history=["AI Testing"])
        self.assertEqual(result.criteria_scores["channel_fit"], 70)


class TestCompareTopics(unittest.TestCase):
    def test_sorted_by_score(self):
        topics = [
            {"title": "Bad Topic", "description": "x"},
            {"title": "Good Topic", "description": "A very detailed and long description of this topic with sources",
             "evidence": {"sources": ["s1", "s2"]}},
        ]
        result = compare_topics(topics)
        self.assertEqual(len(result), 2)
        self.assertGreaterEqual(result[0]["overall_score"], result[1]["overall_score"])

    def test_disclaimer_included(self):
        result = compare_topics([{"title": "Test"}])
        self.assertEqual(result[0]["disclaimer"], DISCLAIMER)


if __name__ == "__main__":
    unittest.main()
