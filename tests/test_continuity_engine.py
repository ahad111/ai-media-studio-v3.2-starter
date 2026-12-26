"""Tests for continuity engine."""
import unittest

from media_studio.continuity_engine import (
    ClipState,
    ContinuityCheck,
    ContinuityReport,
    ContinuityStatus,
    check_location_continuity,
    check_character_continuity,
    check_temporal_continuity,
    check_weather_continuity,
    run_continuity_check,
)


class TestLocationContinuity(unittest.TestCase):
    def test_same_location_passes(self):
        a = ClipState("c1", 0, location="prairie")
        b = ClipState("c2", 1, location="prairie")
        r = check_location_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.PASS.value)

    def test_different_location_warns(self):
        a = ClipState("c1", 0, location="prairie")
        b = ClipState("c2", 1, location="ridge")
        r = check_location_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.WARN.value)


class TestCharacterContinuity(unittest.TestCase):
    def test_consistent_passes(self):
        a = ClipState("c1", 0, location="prairie", characters_present=["Nox"])
        b = ClipState("c2", 1, location="prairie", characters_present=["Nox"])
        r = check_character_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.PASS.value)

    def test_disappeared_same_location_fails(self):
        a = ClipState("c1", 0, location="prairie", characters_present=["Nox", "Rider"])
        b = ClipState("c2", 1, location="prairie", characters_present=["Nox"])
        r = check_character_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.FAIL.value)
        self.assertIn("Rider", r.detail)

    def test_different_location_allows_change(self):
        a = ClipState("c1", 0, location="prairie", characters_present=["Nox"])
        b = ClipState("c2", 1, location="ridge", characters_present=[])
        r = check_character_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.PASS.value)


class TestTemporalContinuity(unittest.TestCase):
    def test_forward_time_passes(self):
        a = ClipState("c1", 0, time_of_day="morning")
        b = ClipState("c2", 1, time_of_day="sunset")
        r = check_temporal_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.PASS.value)

    def test_backward_same_location_fails(self):
        a = ClipState("c1", 0, location="prairie", time_of_day="sunset")
        b = ClipState("c2", 1, location="prairie", time_of_day="morning")
        r = check_temporal_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.FAIL.value)

    def test_backward_different_location_warns(self):
        a = ClipState("c1", 0, location="prairie", time_of_day="sunset")
        b = ClipState("c2", 1, location="ridge", time_of_day="dawn")
        r = check_temporal_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.WARN.value)

    def test_missing_time_warns(self):
        a = ClipState("c1", 0)
        b = ClipState("c2", 1)
        r = check_temporal_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.WARN.value)


class TestWeatherContinuity(unittest.TestCase):
    def test_same_weather_passes(self):
        a = ClipState("c1", 0, location="prairie", weather="clear")
        b = ClipState("c2", 1, location="prairie", weather="clear")
        r = check_weather_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.PASS.value)

    def test_changed_same_location_warns(self):
        a = ClipState("c1", 0, location="prairie", weather="clear")
        b = ClipState("c2", 1, location="prairie", weather="rain")
        r = check_weather_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.WARN.value)

    def test_different_location_allows(self):
        a = ClipState("c1", 0, location="prairie", weather="clear")
        b = ClipState("c2", 1, location="ridge", weather="fog")
        r = check_weather_continuity(a, b)
        self.assertEqual(r.status, ContinuityStatus.PASS.value)


class TestRunContinuityCheck(unittest.TestCase):
    def test_empty_clips(self):
        r = run_continuity_check("run-1", [])
        self.assertEqual(r.overall, ContinuityStatus.PASS.value)
        self.assertEqual(len(r.checks), 0)

    def test_single_clip(self):
        r = run_continuity_check("run-1", [ClipState("c1", 0)])
        self.assertEqual(len(r.checks), 0)

    def test_stallion_sequence_passes(self):
        clips = [
            ClipState("c1", 0, location="prairie", time_of_day="dawn",
                      characters_present=["Nox"], weather="clear"),
            ClipState("c2", 1, location="prairie", time_of_day="morning",
                      characters_present=["Nox"], weather="clear"),
            ClipState("c3", 2, location="ridge", time_of_day="sunset",
                      characters_present=["Nox"], weather="clear"),
        ]
        r = run_continuity_check("run-stallion", clips)
        self.assertEqual(len(r.failures), 0)

    def test_failure_propagates(self):
        clips = [
            ClipState("c1", 0, location="prairie", time_of_day="sunset",
                      characters_present=["Nox"]),
            ClipState("c2", 1, location="prairie", time_of_day="dawn",
                      characters_present=["Nox"]),
        ]
        r = run_continuity_check("run-bad", clips)
        self.assertEqual(r.overall, ContinuityStatus.FAIL.value)
        self.assertGreater(len(r.failures), 0)

    def test_report_hash(self):
        r1 = ContinuityReport(run_id="r1")
        r2 = ContinuityReport(run_id="r2")
        self.assertNotEqual(r1.compute_hash(), r2.compute_hash())

    def test_three_clips_8_checks(self):
        clips = [
            ClipState("c1", 0, location="a"),
            ClipState("c2", 1, location="b"),
            ClipState("c3", 2, location="c"),
        ]
        r = run_continuity_check("run-1", clips)
        self.assertEqual(len(r.checks), 8)


if __name__ == "__main__":
    unittest.main()
