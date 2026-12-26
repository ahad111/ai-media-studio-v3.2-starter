"""Tests for originality engine."""
import unittest

from media_studio.originality import (
    OriginalityCheck,
    check_originality,
    compute_content_hash,
    detect_reuse,
)


class TestCheckOriginality(unittest.TestCase):
    def test_original_topic(self):
        result = check_originality(
            "Quantum Computing Breakthrough",
            unique_angle="New 2027 results",
            viewer_payoff="Understand quantum advantage",
        )
        self.assertTrue(result.is_original)
        self.assertEqual(len(result.findings), 0)

    def test_similar_to_history(self):
        history = [{"title": "AI Testing Guide", "description": "How to test AI"}]
        result = check_originality(
            "AI Testing Guide Updated",
            channel_history=history,
        )
        self.assertGreater(result.max_similarity, 0.5)

    def test_exact_duplicate(self):
        history = [{"title": "The Last Stallion", "description": "Wild horse story"}]
        result = check_originality(
            "The Last Stallion",
            description="Wild horse story",
            channel_history=history,
        )
        self.assertFalse(result.is_original)
        self.assertGreater(result.max_similarity, 0.9)

    def test_no_unique_angle_warning(self):
        result = check_originality("Topic")
        self.assertTrue(any("unique angle" in f.lower() for f in result.findings))

    def test_no_viewer_payoff_warning(self):
        result = check_originality("Topic")
        self.assertTrue(any("viewer payoff" in f.lower() for f in result.findings))

    def test_with_all_fields(self):
        result = check_originality(
            "Unique Topic",
            unique_angle="Never covered before",
            viewer_payoff="Learn something new",
            owner_perspective="My personal experience",
        )
        self.assertTrue(result.is_original)
        self.assertEqual(result.owner_perspective, "My personal experience")

    def test_empty_history(self):
        result = check_originality(
            "Fresh Topic",
            channel_history=[],
            unique_angle="angle",
            viewer_payoff="payoff",
        )
        self.assertTrue(result.is_original)
        self.assertEqual(result.max_similarity, 0.0)


class TestContentHash(unittest.TestCase):
    def test_deterministic(self):
        h1 = compute_content_hash("test content")
        h2 = compute_content_hash("test content")
        self.assertEqual(h1, h2)

    def test_different(self):
        h1 = compute_content_hash("content a")
        h2 = compute_content_hash("content b")
        self.assertNotEqual(h1, h2)

    def test_sha256_length(self):
        h = compute_content_hash("test")
        self.assertEqual(len(h), 64)


class TestDetectReuse(unittest.TestCase):
    def test_no_reuse(self):
        findings = detect_reuse(
            "This is completely unique content that nobody has ever written before.",
            {"old": "Something entirely different from what we have here in this document."},
        )
        self.assertEqual(len(findings), 0)

    def test_exact_reuse(self):
        text = "The quick brown fox jumps over the lazy sleeping dog near the river."
        findings = detect_reuse(text, {"prev": text})
        self.assertGreater(len(findings), 0)

    def test_empty_existing(self):
        findings = detect_reuse("Some new text here.", {})
        self.assertEqual(len(findings), 0)


class TestOriginalityCheckThreshold(unittest.TestCase):
    def test_threshold_value(self):
        self.assertEqual(OriginalityCheck.SIMILARITY_THRESHOLD, 0.65)


if __name__ == "__main__":
    unittest.main()
