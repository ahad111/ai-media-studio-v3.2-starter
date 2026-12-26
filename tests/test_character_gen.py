"""Tests for character generation engine."""
import unittest

from media_studio.character_gen import (
    CharacterIdentity,
    CharacterBible,
    create_stallion_bible,
)


class TestCharacterIdentity(unittest.TestCase):
    def test_compute_hash(self):
        c = CharacterIdentity(name="Nox", description="Black stallion")
        h = c.compute_hash()
        self.assertEqual(len(h), 64)
        self.assertEqual(c.reference_hash, h)

    def test_hash_deterministic(self):
        c1 = CharacterIdentity(name="Nox", description="Black stallion", visual_traits={"color": "black"})
        c2 = CharacterIdentity(name="Nox", description="Black stallion", visual_traits={"color": "black"})
        self.assertEqual(c1.compute_hash(), c2.compute_hash())

    def test_hash_changes(self):
        c1 = CharacterIdentity(name="Nox", description="Black stallion")
        c2 = CharacterIdentity(name="Nox", description="White stallion")
        self.assertNotEqual(c1.compute_hash(), c2.compute_hash())


class TestCharacterBible(unittest.TestCase):
    def test_add_character(self):
        bible = CharacterBible(global_style="cinematic")
        char = CharacterIdentity(name="Nox", description="Stallion", visual_traits={"color": "black"})
        bible.add_character(char)
        self.assertIn("Nox", bible.characters)
        self.assertTrue(len(char.reference_hash) == 64)

    def test_get_character(self):
        bible = CharacterBible(global_style="cinematic")
        bible.add_character(CharacterIdentity(name="Nox", description="S", visual_traits={"x": "y"}))
        self.assertIsNotNone(bible.get_character("Nox"))
        self.assertIsNone(bible.get_character("Missing"))

    def test_lock(self):
        bible = CharacterBible(global_style="cinematic")
        bible.lock()
        with self.assertRaises(ValueError):
            bible.add_character(CharacterIdentity(name="X"))

    def test_validate_empty(self):
        bible = CharacterBible()
        errors = bible.validate()
        self.assertTrue(any("no characters" in e.lower() for e in errors))
        self.assertTrue(any("global visual style" in e.lower() for e in errors))

    def test_validate_missing_traits(self):
        bible = CharacterBible(global_style="style")
        bible.add_character(CharacterIdentity(name="Bare", description=""))
        errors = bible.validate()
        self.assertTrue(any("no description" in e.lower() for e in errors))

    def test_prompt_context(self):
        bible = CharacterBible(global_style="cinematic 90s")
        bible.add_character(CharacterIdentity(
            name="Nox", display_name="@Nox",
            description="Black stallion",
            visual_traits={"color": "black", "build": "muscular"},
        ))
        ctx = bible.get_prompt_context("Nox")
        self.assertIn("@Nox", ctx)
        self.assertIn("black", ctx)
        self.assertIn("cinematic 90s", ctx)

    def test_prompt_context_missing(self):
        bible = CharacterBible()
        self.assertEqual(bible.get_prompt_context("Missing"), "")

    def test_version_increments(self):
        bible = CharacterBible(global_style="s")
        v1 = bible.version
        bible.add_character(CharacterIdentity(name="A", description="d", visual_traits={"x": "y"}))
        self.assertEqual(bible.version, v1 + 1)


class TestStallionBible(unittest.TestCase):
    def test_has_nox(self):
        bible = create_stallion_bible()
        nox = bible.get_character("Nox")
        self.assertIsNotNone(nox)
        self.assertEqual(nox.role, "protagonist")
        self.assertIn("black", nox.visual_traits.get("color", ""))

    def test_has_narrator(self):
        bible = create_stallion_bible()
        narrator = bible.get_character("Narrator")
        self.assertIsNotNone(narrator)
        self.assertEqual(narrator.voice_id, "en-US-GuyNeural")

    def test_global_style(self):
        bible = create_stallion_bible()
        self.assertIn("90s", bible.global_style)
        self.assertIn("cinematic", bible.global_style.lower())

    def test_validates(self):
        bible = create_stallion_bible()
        errors = bible.validate()
        narrator_errors = [e for e in errors if "Narrator" in e and "visual traits" in e.lower()]
        non_narrator = [e for e in errors if "Narrator" not in e]
        self.assertEqual(len(non_narrator), 0)


if __name__ == "__main__":
    unittest.main()
