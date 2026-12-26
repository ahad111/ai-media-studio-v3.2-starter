"""Tests for R10: packaging + preview — thumbnail, metadata, package assembly."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from media_studio.packaging import (
    VideoMetadata, PackageManifest,
    build_metadata, generate_thumbnail, extract_thumbnail_from_video,
    build_package, verify_package,
)
from media_studio.qa_compliance import build_disclosure
from media_studio.render import (
    RenderSpec, generate_test_frame, execute_ffmpeg,
    build_subtitle_file,
)
from media_studio.storyboard import build_storyboard

FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None


class TestVideoMetadata(unittest.TestCase):
    def test_build_metadata(self):
        m = build_metadata(
            "THE LAST STALLION",
            "A cinematic fiction about freedom.",
            ["stallion", "cinematic", "fiction"],
            90000, 9,
        )
        self.assertEqual(m.title, "THE LAST STALLION")
        self.assertEqual(m.duration_ms, 90000)
        self.assertEqual(m.clip_count, 9)
        self.assertEqual(m.tags, ("stallion", "cinematic", "fiction"))
        self.assertFalse(m.publish_allowed)
        self.assertEqual(m.visibility, "PRIVATE")
        self.assertTrue(m.ai_generated)

    def test_metadata_frozen(self):
        m = build_metadata("T", "D", [], 1000, 1)
        with self.assertRaises(AttributeError):
            m.publish_allowed = True

    def test_metadata_defaults(self):
        m = build_metadata("T", "D", [], 5000, 2)
        self.assertEqual(m.aspect_ratio, "16:9")
        self.assertEqual(m.language, "en")
        self.assertEqual(m.category, "Entertainment")

    def test_custom_category(self):
        m = build_metadata("T", "D", [], 5000, 2, category="Education")
        self.assertEqual(m.category, "Education")


class TestGenerateThumbnail(unittest.TestCase):
    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_generate_thumbnail(self):
        td = Path(tempfile.mkdtemp())
        result = generate_thumbnail(td / "thumb.jpg")
        self.assertTrue(result["success"])
        self.assertTrue(Path(result["path"]).exists())
        self.assertEqual(result["width"], 1280)
        self.assertEqual(result["height"], 720)
        self.assertEqual(result["asset_origin"], "TEST_PATTERN")

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_custom_size_thumbnail(self):
        td = Path(tempfile.mkdtemp())
        result = generate_thumbnail(td / "thumb.jpg", width=640, height=360)
        self.assertTrue(result["success"])
        self.assertEqual(result["width"], 640)

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_extract_from_video(self):
        td = Path(tempfile.mkdtemp())
        spec = RenderSpec(width=320, height=240, fps=10)
        gen = generate_test_frame(td / "clip.mp4", "C0001", 2.0, spec=spec)
        exec_result = execute_ffmpeg(gen["command"], timeout=30)
        if not exec_result["success"]:
            self.skipTest("FFmpeg generation failed")

        result = extract_thumbnail_from_video(
            td / "clip.mp4", td / "extracted.jpg", timestamp="00:00:00",
        )
        self.assertTrue(result["success"])
        self.assertTrue(Path(result["path"]).exists())


class TestBuildPackage(unittest.TestCase):
    def test_package_no_video(self):
        td = Path(tempfile.mkdtemp())
        metadata = build_metadata("T", "D", [], 5000, 1)
        pkg = build_package(td / "pkg", metadata=metadata)
        self.assertEqual(pkg.package_status, "NO_VIDEO")
        self.assertIsNone(pkg.video_path)

    def test_package_with_blockers(self):
        td = Path(tempfile.mkdtemp())
        metadata = build_metadata("T", "D", [], 5000, 1)
        pkg = build_package(
            td / "pkg", metadata=metadata,
            compliance_blockers=["NO_REAL_VIDEO", "NO_DISCLOSURE"],
        )
        self.assertEqual(pkg.package_status, "BLOCKED")
        self.assertEqual(len(pkg.compliance_blockers), 2)

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_full_package(self):
        td = Path(tempfile.mkdtemp())
        spec = RenderSpec(width=320, height=240, fps=10)
        gen = generate_test_frame(td / "video.mp4", "C0001", 2.0, spec=spec)
        execute_ffmpeg(gen["command"], timeout=30)

        thumb_result = generate_thumbnail(td / "thumb.jpg", width=320, height=240)

        clips = build_storyboard()
        all_lines = [
            {"start_ms": dl.start_ms, "end_ms": dl.end_ms, "text": dl.text}
            for c in clips for dl in c.dialogue_lines
        ]
        sub_path = build_subtitle_file(all_lines, td / "subs.srt")

        metadata = build_metadata(
            "THE LAST STALLION", "Test preview", ["test"], 90000, 9,
        )
        disclosure = build_disclosure(["Claude Code", "FFmpeg"])

        pkg = build_package(
            td / "pkg",
            video_path=td / "video.mp4",
            thumbnail_path=td / "thumb.jpg",
            subtitle_path=sub_path,
            metadata=metadata,
            disclosure=disclosure,
        )

        self.assertEqual(pkg.package_status, "PREVIEW_ONLY")
        self.assertIsNotNone(pkg.video_path)
        self.assertIsNotNone(pkg.thumbnail_path)
        self.assertIsNotNone(pkg.subtitle_path)

        meta_file = td / "pkg" / "metadata.json"
        self.assertTrue(meta_file.exists())
        meta = json.loads(meta_file.read_text())
        self.assertEqual(meta["title"], "THE LAST STALLION")
        self.assertFalse(meta["publish_allowed"])

        disc_file = td / "pkg" / "disclosure.json"
        self.assertTrue(disc_file.exists())


class TestVerifyPackage(unittest.TestCase):
    def test_blocked_package(self):
        metadata = build_metadata("T", "D", [], 5000, 1)
        pkg = PackageManifest(
            video_path=None,
            thumbnail_path=None,
            subtitle_path=None,
            metadata=metadata,
            disclosure={},
            compliance_blockers=("NO_REAL_VIDEO",),
            package_status="BLOCKED",
        )
        v = verify_package(pkg)
        self.assertFalse(v["valid"])
        self.assertIn("NO_VIDEO", v["issues"])
        self.assertIn("NO_THUMBNAIL", v["issues"])
        self.assertFalse(v["publish_allowed"])

    def test_test_pattern_flagged(self):
        metadata = build_metadata("T", "D", [], 5000, 1)
        pkg = PackageManifest(
            video_path="/fake/video.mp4",
            thumbnail_path="/fake/thumb.jpg",
            subtitle_path=None,
            metadata=metadata,
            disclosure={},
            compliance_blockers=(),
        )
        v = verify_package(pkg)
        self.assertIn("TEST_PATTERN_ONLY", v["issues"])
        self.assertIn("VIDEO_MISSING", v["issues"])

    def test_publish_blocked(self):
        metadata = build_metadata("T", "D", [], 5000, 1)
        pkg = PackageManifest(
            video_path=None,
            thumbnail_path=None,
            subtitle_path=None,
            metadata=metadata,
            disclosure={},
            compliance_blockers=(),
        )
        v = verify_package(pkg)
        self.assertFalse(v["publish_allowed"])

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_valid_preview_package(self):
        td = Path(tempfile.mkdtemp())
        spec = RenderSpec(width=320, height=240, fps=10)
        gen = generate_test_frame(td / "video.mp4", "C0001", 2.0, spec=spec)
        execute_ffmpeg(gen["command"], timeout=30)
        generate_thumbnail(td / "thumb.jpg", width=320, height=240)

        metadata = build_metadata("T", "D", [], 2000, 1)
        pkg = PackageManifest(
            video_path=str(td / "video.mp4"),
            thumbnail_path=str(td / "thumb.jpg"),
            subtitle_path=None,
            metadata=metadata,
            disclosure={},
            compliance_blockers=(),
        )
        v = verify_package(pkg)
        self.assertIn("TEST_PATTERN_ONLY", v["issues"])
        self.assertFalse(v["publish_allowed"])


class TestPackageManifestFrozen(unittest.TestCase):
    def test_immutable(self):
        metadata = build_metadata("T", "D", [], 5000, 1)
        pkg = PackageManifest(
            video_path=None, thumbnail_path=None, subtitle_path=None,
            metadata=metadata, disclosure={}, compliance_blockers=(),
        )
        with self.assertRaises(AttributeError):
            pkg.package_status = "PUBLISHED"


class TestStoryboardPackage(unittest.TestCase):
    def test_stallion_metadata(self):
        clips = build_storyboard()
        total_ms = sum(c.duration_ms for c in clips)
        m = build_metadata(
            "THE LAST STALLION",
            "A 90-second cinematic fiction about Nox, the last free stallion.",
            ["stallion", "nox", "cinematic", "fiction", "freedom", "horses"],
            total_ms, len(clips),
        )
        self.assertEqual(m.duration_ms, 90000)
        self.assertEqual(m.clip_count, 9)
        self.assertEqual(len(m.tags), 6)
        self.assertEqual(m.asset_origin, "TEST_PATTERN")


if __name__ == "__main__":
    unittest.main()
