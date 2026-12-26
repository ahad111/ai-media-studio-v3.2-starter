"""Tests for SEO engine and release manifest."""
import unittest

from media_studio.seo import (
    TitleOption,
    VideoDescription,
    SEOPackage,
    ReleaseManifest,
    generate_titles,
    generate_description,
    generate_tags,
    build_seo_package,
)


class TestTitleOption(unittest.TestCase):
    def test_valid(self):
        t = TitleOption(text="The Last Stallion Story")
        self.assertTrue(t.valid)
        self.assertEqual(t.character_count, 23)

    def test_too_short(self):
        t = TitleOption(text="Short")
        self.assertFalse(t.valid)

    def test_too_long(self):
        t = TitleOption(text="x" * 101)
        self.assertFalse(t.valid)


class TestGenerateTitles(unittest.TestCase):
    def test_generates_up_to_5(self):
        titles = generate_titles("The Last Stallion")
        self.assertGreater(len(titles), 0)
        self.assertLessEqual(len(titles), 5)

    def test_all_valid(self):
        titles = generate_titles("The Last Stallion")
        for t in titles:
            self.assertTrue(t.valid, f"Invalid title: {t.text}")


class TestVideoDescription(unittest.TestCase):
    def test_render_basic(self):
        desc = VideoDescription(summary="A story about a stallion.")
        rendered = desc.render()
        self.assertIn("A story about a stallion", rendered)
        self.assertIn("Disclosure:", rendered)

    def test_render_with_sources(self):
        desc = VideoDescription(summary="Story", sources=["wiki", "book"])
        rendered = desc.render()
        self.assertIn("Sources:", rendered)
        self.assertIn("wiki", rendered)

    def test_render_with_timestamps(self):
        desc = VideoDescription(
            summary="Story",
            timestamps=[("0:00", "Intro"), ("1:30", "Act 1")],
        )
        rendered = desc.render()
        self.assertIn("Timestamps:", rendered)
        self.assertIn("0:00 Intro", rendered)


class TestGenerateTags(unittest.TestCase):
    def test_includes_topic(self):
        tags = generate_tags("The Last Stallion")
        self.assertIn("the last stallion", tags)

    def test_max_limit(self):
        tags = generate_tags("word " * 20, max_tags=10)
        self.assertLessEqual(len(tags), 10)

    def test_unique(self):
        tags = generate_tags("test test test unique")
        self.assertEqual(len(tags), len(set(tags)))

    def test_includes_ai_generated(self):
        tags = generate_tags("Any Topic")
        self.assertIn("ai generated", tags)


class TestSEOPackage(unittest.TestCase):
    def test_build(self):
        pkg = build_seo_package(
            "The Last Stallion",
            "A cinematic narrative about a wild stallion.",
            sources=["Research Paper"],
            chapters=[{"timestamp": "0:00", "title": "Intro"}],
            video_hash="abc123",
        )
        self.assertGreater(len(pkg.title_options), 0)
        self.assertIsNotNone(pkg.description)
        self.assertGreater(len(pkg.tags), 0)
        self.assertTrue(pkg.disclosure_label)
        self.assertEqual(pkg.content_hash, "abc123")


class TestReleaseManifest(unittest.TestCase):
    def test_compute_hash(self):
        m = ReleaseManifest(
            video_id="v1",
            selected_title="The Last Stallion",
            channel_id="ch1",
            content_hash="h" * 64,
        )
        h = m.compute_hash()
        self.assertEqual(len(h), 64)
        self.assertEqual(m.manifest_hash, h)

    def test_hash_deterministic(self):
        m1 = ReleaseManifest(video_id="v1", selected_title="T", channel_id="c", content_hash="h")
        m2 = ReleaseManifest(video_id="v1", selected_title="T", channel_id="c", content_hash="h")
        self.assertEqual(m1.compute_hash(), m2.compute_hash())

    def test_validate_complete(self):
        m = ReleaseManifest(
            selected_title="Title",
            channel_id="ch1",
            content_hash="h" * 64,
            approved_by="owner",
        )
        errors = m.validate()
        self.assertEqual(len(errors), 0)

    def test_validate_missing_title(self):
        m = ReleaseManifest(channel_id="ch1", content_hash="h", approved_by="owner")
        errors = m.validate()
        self.assertIn("No title selected", errors)

    def test_validate_disclosure_required(self):
        m = ReleaseManifest(
            selected_title="T", channel_id="c", content_hash="h",
            approved_by="o", disclosure_enabled=False,
        )
        errors = m.validate()
        self.assertIn("AI disclosure must be enabled", errors)

    def test_validate_no_approval(self):
        m = ReleaseManifest(selected_title="T", channel_id="c", content_hash="h")
        errors = m.validate()
        self.assertIn("No owner approval", errors)


if __name__ == "__main__":
    unittest.main()
