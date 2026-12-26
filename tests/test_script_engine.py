"""Tests for script engine."""
import unittest

from media_studio.script_engine import (
    Scene,
    ShotPlan,
    DialogueLine,
    Script,
    create_stallion_script,
)


class TestScene(unittest.TestCase):
    def test_valid_scene(self):
        scene = Scene(
            number=1, title="Test", location="Here",
            global_visual_style="style",
            shots=[ShotPlan(shot_type="wide")],
        )
        errors = scene.validate()
        self.assertEqual(len(errors), 0)

    def test_missing_title(self):
        scene = Scene(number=1, location="Here", global_visual_style="s",
                      shots=[ShotPlan(shot_type="w")])
        errors = scene.validate()
        self.assertTrue(any("no title" in e.lower() for e in errors))

    def test_missing_location(self):
        scene = Scene(number=1, title="T", global_visual_style="s",
                      shots=[ShotPlan(shot_type="w")])
        errors = scene.validate()
        self.assertTrue(any("no location" in e.lower() for e in errors))

    def test_missing_style(self):
        scene = Scene(number=1, title="T", location="L",
                      shots=[ShotPlan(shot_type="w")])
        errors = scene.validate()
        self.assertTrue(any("visual style" in e.lower() for e in errors))

    def test_no_shots(self):
        scene = Scene(number=1, title="T", location="L", global_visual_style="s")
        errors = scene.validate()
        self.assertTrue(any("no shots" in e.lower() for e in errors))


class TestScript(unittest.TestCase):
    def _make_script(self, num_scenes=2):
        scenes = []
        for i in range(num_scenes):
            scenes.append(Scene(
                number=i + 1,
                title=f"Scene {i + 1}",
                location="Location",
                global_visual_style="style",
                duration_seconds=10.0,
                shots=[ShotPlan(shot_type="wide")],
                opening_state=f"state_{i}" if i > 0 else "",
                closing_state=f"state_{i + 1}",
            ))
        return Script(title="Test Script", global_style="style", scenes=scenes)

    def test_compute_duration(self):
        script = self._make_script(3)
        d = script.compute_duration()
        self.assertEqual(d, 30.0)
        self.assertEqual(script.total_duration_seconds, 30.0)

    def test_compute_hash(self):
        script = self._make_script()
        h = script.compute_hash()
        self.assertEqual(len(h), 64)

    def test_hash_deterministic(self):
        s1 = self._make_script()
        s2 = self._make_script()
        self.assertEqual(s1.compute_hash(), s2.compute_hash())

    def test_validate_empty(self):
        script = Script()
        errors = script.validate()
        self.assertTrue(any("no script title" in e.lower() for e in errors))
        self.assertTrue(any("no scenes" in e.lower() for e in errors))

    def test_validate_good(self):
        script = self._make_script()
        errors = script.validate()
        self.assertEqual(len(errors), 0)

    def test_get_scene(self):
        script = self._make_script(3)
        self.assertIsNotNone(script.get_scene(2))
        self.assertIsNone(script.get_scene(99))

    def test_continuity_check(self):
        scenes = [
            Scene(number=1, title="S1", location="L", global_visual_style="s",
                  shots=[ShotPlan(shot_type="w")], closing_state=""),
            Scene(number=2, title="S2", location="L", global_visual_style="s",
                  shots=[ShotPlan(shot_type="w")], opening_state=""),
        ]
        script = Script(title="T", global_style="s", scenes=scenes)
        errors = script.validate()
        self.assertTrue(any("continuity" in e.lower() for e in errors))


class TestStallionScript(unittest.TestCase):
    def test_has_3_scenes(self):
        script = create_stallion_script()
        self.assertEqual(len(script.scenes), 3)

    def test_title(self):
        script = create_stallion_script()
        self.assertEqual(script.title, "THE LAST STALLION")

    def test_30_seconds(self):
        script = create_stallion_script()
        self.assertEqual(script.total_duration_seconds, 30.0)

    def test_global_style(self):
        script = create_stallion_script()
        self.assertIn("90s", script.global_style)

    def test_has_shots(self):
        script = create_stallion_script()
        for scene in script.scenes:
            self.assertGreater(len(scene.shots), 0)

    def test_has_dialogue(self):
        script = create_stallion_script()
        for scene in script.scenes:
            self.assertGreater(len(scene.dialogue), 0)
            for line in scene.dialogue:
                self.assertEqual(line.speaker, "@Narrator")

    def test_continuity_references(self):
        script = create_stallion_script()
        for i in range(1, len(script.scenes)):
            prev = script.scenes[i - 1]
            curr = script.scenes[i]
            self.assertTrue(prev.closing_state or curr.opening_state,
                            f"No continuity between scene {prev.number} and {curr.number}")

    def test_validates(self):
        script = create_stallion_script()
        errors = script.validate()
        self.assertEqual(len(errors), 0)

    def test_hash_computed(self):
        script = create_stallion_script()
        self.assertTrue(len(script.script_hash) == 64)


class TestDialogueLine(unittest.TestCase):
    def test_timing(self):
        line = DialogueLine(speaker="@Narrator", text="Hello", timing_start=0.0, timing_end=3.0)
        self.assertEqual(line.timing_end - line.timing_start, 3.0)


if __name__ == "__main__":
    unittest.main()
