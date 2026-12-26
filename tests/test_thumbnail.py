"""Tests for thumbnail generation."""
import tempfile
import unittest
from pathlib import Path

from media_studio.thumbnail import (
    ThumbnailConcept,
    ThumbnailSet,
    generate_thumbnail_concepts,
    generate_placeholder_thumbnail,
    THUMBNAIL_WIDTH,
    THUMBNAIL_HEIGHT,
)


class TestThumbnailConcept(unittest.TestCase):
    def test_create(self):
        c = ThumbnailConcept("t1", "Title", "Desc", "cinematic")
        self.assertEqual(c.concept_id, "t1")
        self.assertFalse(c.selected)

    def test_hash_no_file(self):
        c = ThumbnailConcept("t1", "Title", "Desc")
        self.assertEqual(c.compute_hash(), "")

    def test_hash_with_file(self):
        tmpdir = Path(tempfile.mkdtemp())
        f = tmpdir / "thumb.png"
        f.write_bytes(b"fake image data")
        c = ThumbnailConcept("t1", "Title", "Desc", file_path=str(f))
        h = c.compute_hash()
        self.assertEqual(len(h), 64)


class TestThumbnailSet(unittest.TestCase):
    def test_add_and_select(self):
        ts = ThumbnailSet("r1", "Video Title")
        ts.add_concept(ThumbnailConcept("c1", "A", "D"))
        ts.add_concept(ThumbnailConcept("c2", "B", "D"))
        ts.add_concept(ThumbnailConcept("c3", "C", "D"))
        selected = ts.select("c2")
        self.assertTrue(selected.selected)
        self.assertEqual(ts.selected_id, "c2")
        self.assertEqual(ts.selected_concept.concept_id, "c2")

    def test_select_missing(self):
        ts = ThumbnailSet("r1", "T")
        with self.assertRaises(KeyError):
            ts.select("missing")

    def test_validate_empty(self):
        ts = ThumbnailSet("r1", "T")
        errors = ts.validate()
        self.assertTrue(any("No thumbnail" in e for e in errors))

    def test_validate_too_few(self):
        ts = ThumbnailSet("r1", "T")
        ts.add_concept(ThumbnailConcept("c1", "A", "D"))
        errors = ts.validate()
        self.assertTrue(any("Need 3" in e for e in errors))

    def test_validate_ok(self):
        ts = ThumbnailSet("r1", "T")
        for i in range(3):
            ts.add_concept(ThumbnailConcept(f"c{i}", f"T{i}", "D"))
        self.assertEqual(ts.validate(), [])


class TestGenerateConcepts(unittest.TestCase):
    def test_generates_three(self):
        ts = generate_thumbnail_concepts("r1", "THE LAST STALLION",
                                         "Wild stallion journey")
        self.assertEqual(len(ts.concepts), 3)
        self.assertEqual(ts.video_title, "THE LAST STALLION")

    def test_concept_styles(self):
        ts = generate_thumbnail_concepts("r1", "Title", "Desc", style="noir")
        for c in ts.concepts:
            self.assertIn("noir", c.style)


class TestPlaceholderThumbnail(unittest.TestCase):
    def test_generates_image(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("PIL not installed")

        tmpdir = Path(tempfile.mkdtemp())
        concept = ThumbnailConcept("t1", "THE LAST STALLION", "Wild stallion",
                                   "cinematic", "THE LAST STALLION")
        path = generate_placeholder_thumbnail(concept, tmpdir)
        self.assertTrue(Path(path).exists())
        img = Image.open(path)
        self.assertEqual(img.size, (THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT))
        self.assertTrue(len(concept.file_hash) == 64)

    def test_stallion_thumbnails(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("PIL not installed")

        tmpdir = Path(tempfile.mkdtemp())
        ts = generate_thumbnail_concepts("stallion-1", "THE LAST STALLION",
                                         "A wild stallion's journey across open prairies",
                                         "90s cinematic fiction")
        for concept in ts.concepts:
            path = generate_placeholder_thumbnail(concept, tmpdir)
            self.assertTrue(Path(path).exists())
        self.assertEqual(len(ts.concepts), 3)
        ts.select(ts.concepts[0].concept_id)
        self.assertIsNotNone(ts.selected_concept)


if __name__ == "__main__":
    unittest.main()
