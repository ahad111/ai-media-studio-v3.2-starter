"""Tests for location bible."""
import unittest

from media_studio.location_bible import (
    LocationReference,
    LocationBible,
    create_stallion_locations,
)


class TestLocationReference(unittest.TestCase):
    def test_compute_hash(self):
        loc = LocationReference(name="Prairie", description="Open grassland")
        h = loc.compute_hash()
        self.assertEqual(len(h), 64)

    def test_hash_deterministic(self):
        loc1 = LocationReference(name="A", description="B", environment={"x": "y"})
        loc2 = LocationReference(name="A", description="B", environment={"x": "y"})
        self.assertEqual(loc1.compute_hash(), loc2.compute_hash())


class TestLocationBible(unittest.TestCase):
    def test_add_location(self):
        bible = LocationBible(global_style="cinematic")
        loc = LocationReference(name="Prairie", description="d", establishing_prompt="p")
        bible.add_location(loc)
        self.assertIn("Prairie", bible.locations)

    def test_get_location(self):
        bible = LocationBible(global_style="s")
        bible.add_location(LocationReference(name="A", description="d", establishing_prompt="p"))
        self.assertIsNotNone(bible.get_location("A"))
        self.assertIsNone(bible.get_location("Missing"))

    def test_lock(self):
        bible = LocationBible(global_style="s")
        bible.lock()
        with self.assertRaises(ValueError):
            bible.add_location(LocationReference(name="X"))

    def test_validate_empty(self):
        bible = LocationBible()
        errors = bible.validate()
        self.assertTrue(any("no locations" in e.lower() for e in errors))
        self.assertTrue(any("global visual style" in e.lower() for e in errors))

    def test_validate_missing_description(self):
        bible = LocationBible(global_style="s")
        bible.add_location(LocationReference(name="Bare", establishing_prompt="p"))
        errors = bible.validate()
        self.assertTrue(any("no description" in e.lower() for e in errors))

    def test_validate_missing_prompt(self):
        bible = LocationBible(global_style="s")
        bible.add_location(LocationReference(name="X", description="d"))
        errors = bible.validate()
        self.assertTrue(any("establishing prompt" in e.lower() for e in errors))

    def test_get_prompt(self):
        bible = LocationBible(global_style="cinematic 90s")
        bible.add_location(LocationReference(
            name="Prairie",
            description="Open grassland",
            establishing_prompt="Wide prairie shot",
            time_variants={"dawn": "golden sunrise"},
            environment={"terrain": "flat"},
        ))
        prompt = bible.get_prompt("Prairie", "dawn")
        self.assertIn("Wide prairie shot", prompt)
        self.assertIn("golden sunrise", prompt)
        self.assertIn("cinematic 90s", prompt)

    def test_get_prompt_no_time(self):
        bible = LocationBible(global_style="s")
        bible.add_location(LocationReference(
            name="A", description="d", establishing_prompt="base prompt",
        ))
        prompt = bible.get_prompt("A")
        self.assertIn("base prompt", prompt)

    def test_get_prompt_missing(self):
        bible = LocationBible()
        self.assertEqual(bible.get_prompt("Missing"), "")

    def test_version_increments(self):
        bible = LocationBible(global_style="s")
        v1 = bible.version
        bible.add_location(LocationReference(name="A", description="d", establishing_prompt="p"))
        self.assertEqual(bible.version, v1 + 1)


class TestStallionLocations(unittest.TestCase):
    def test_has_3_locations(self):
        bible = create_stallion_locations()
        self.assertEqual(len(bible.locations), 3)

    def test_has_prairie(self):
        bible = create_stallion_locations()
        prairie = bible.get_location("Open Prairie")
        self.assertIsNotNone(prairie)
        self.assertGreater(len(prairie.time_variants), 0)

    def test_has_ridge(self):
        bible = create_stallion_locations()
        self.assertIsNotNone(bible.get_location("Ridge Overlook"))

    def test_has_valley(self):
        bible = create_stallion_locations()
        self.assertIsNotNone(bible.get_location("Valley Floor"))

    def test_global_style(self):
        bible = create_stallion_locations()
        self.assertIn("90s", bible.global_style)

    def test_validates(self):
        bible = create_stallion_locations()
        errors = bible.validate()
        self.assertEqual(len(errors), 0)


if __name__ == "__main__":
    unittest.main()
