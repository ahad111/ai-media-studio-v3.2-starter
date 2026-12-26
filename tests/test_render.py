"""Tests for R08: render pipeline — test patterns, command builder, probe, manifest."""
import shutil
import tempfile
import unittest
from pathlib import Path

from media_studio.render import (
    RenderSpec, generate_test_frame, generate_silent_audio,
    execute_ffmpeg, generate_clip_test_patterns,
    build_concat_file, build_assembly_command, build_subtitle_file,
    probe_file, build_export_manifest, _ms_to_srt,
)
from media_studio.storyboard import build_storyboard


FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None


class TestRenderSpec(unittest.TestCase):
    def test_defaults(self):
        spec = RenderSpec()
        self.assertEqual(spec.width, 1920)
        self.assertEqual(spec.height, 1080)
        self.assertEqual(spec.fps, 24)
        self.assertEqual(spec.video_codec, "libx264")

    def test_custom(self):
        spec = RenderSpec(width=1280, height=720, fps=30)
        self.assertEqual(spec.width, 1280)
        self.assertEqual(spec.fps, 30)


class TestTestFrameGeneration(unittest.TestCase):
    def test_command_structure(self):
        td = Path(tempfile.mkdtemp())
        result = generate_test_frame(td / "test.mp4", "C0001", 10.0)
        cmd = result["command"]
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("-y", cmd)
        self.assertEqual(result["clip_id"], "C0001")
        self.assertEqual(result["asset_origin"], "TEST_PATTERN")

    def test_command_has_color_source(self):
        td = Path(tempfile.mkdtemp())
        result = generate_test_frame(td / "test.mp4", "C0001", 5.0)
        cmd_str = " ".join(result["command"])
        self.assertIn("color=c=", cmd_str)
        self.assertIn("lavfi", cmd_str)

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_actual_generation(self):
        td = Path(tempfile.mkdtemp())
        gen = generate_test_frame(td / "test.mp4", "C0001", 2.0,
                                  spec=RenderSpec(width=320, height=240, fps=10))
        result = execute_ffmpeg(gen["command"], timeout=30)
        self.assertTrue(result["success"], f"FFmpeg failed: {result}")
        self.assertTrue(Path(result["output_path"]).exists())
        self.assertTrue(len(result["content_hash"]) == 64)


class TestSilentAudio(unittest.TestCase):
    def test_command_structure(self):
        td = Path(tempfile.mkdtemp())
        result = generate_silent_audio(td / "silent.m4a", 10.0)
        self.assertEqual(result["command"][0], "ffmpeg")
        self.assertEqual(result["asset_origin"], "TEST_PATTERN")

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_actual_generation(self):
        td = Path(tempfile.mkdtemp())
        gen = generate_silent_audio(td / "silent.m4a", 2.0)
        result = execute_ffmpeg(gen["command"], timeout=30)
        self.assertTrue(result["success"], f"FFmpeg failed: {result}")


class TestClipTestPatterns(unittest.TestCase):
    def setUp(self):
        self.clips = build_storyboard()
        self.clip_dicts = [
            {"clip_id": c.clip_id, "duration_ms": c.duration_ms}
            for c in self.clips
        ]

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_generate_all_9_clips(self):
        td = Path(tempfile.mkdtemp())
        spec = RenderSpec(width=320, height=240, fps=10)
        results = generate_clip_test_patterns(td, self.clip_dicts, spec)
        self.assertEqual(len(results), 9)
        for r in results:
            self.assertEqual(r["asset_origin"], "TEST_PATTERN")
            self.assertTrue(r["execution"]["success"],
                            f"{r['clip_id']} failed: {r['execution']}")


class TestConcatFile(unittest.TestCase):
    def test_build_concat_file(self):
        td = Path(tempfile.mkdtemp())
        clips = [
            {"clip_id": "C0001", "file_path": "/tmp/C0001.mp4"},
            {"clip_id": "C0002", "file_path": "/tmp/C0002.mp4"},
        ]
        path = build_concat_file(clips, td / "concat.txt")
        content = path.read_text()
        self.assertIn("C0001.mp4", content)
        self.assertIn("C0002.mp4", content)
        self.assertEqual(content.count("file '"), 2)


class TestAssemblyCommand(unittest.TestCase):
    def test_basic_command(self):
        cmd = build_assembly_command(
            Path("concat.txt"), Path("output.mp4"),
        )
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("-f", cmd)
        self.assertIn("concat", cmd)
        self.assertIn("output.mp4", cmd)

    def test_with_subtitles(self):
        td = Path(tempfile.mkdtemp())
        sub_path = td / "subs.srt"
        sub_path.write_text("1\n00:00:00,000 --> 00:00:05,000\nTest\n")
        cmd = build_assembly_command(
            Path("concat.txt"), Path("output.mp4"),
            subtitle_path=sub_path,
        )
        cmd_str = " ".join(cmd)
        self.assertIn("mov_text", cmd_str)

    def test_custom_spec(self):
        spec = RenderSpec(video_codec="libx265", crf=18, preset="slow")
        cmd = build_assembly_command(
            Path("concat.txt"), Path("output.mp4"), spec=spec,
        )
        self.assertIn("libx265", cmd)
        self.assertIn("18", cmd)
        self.assertIn("slow", cmd)


class TestSubtitleFile(unittest.TestCase):
    def test_build_srt(self):
        td = Path(tempfile.mkdtemp())
        lines = [
            {"start_ms": 2000, "end_ms": 8000,
             "text": "He stands where no fence has ever been."},
            {"start_ms": 11000, "end_ms": 18000,
             "text": "They called him Nox."},
        ]
        path = build_subtitle_file(lines, td / "subs.srt")
        content = path.read_text()
        self.assertIn("00:00:02,000 --> 00:00:08,000", content)
        self.assertIn("He stands where no fence", content)
        self.assertEqual(content.count("-->"), 2)

    def test_ms_to_srt_format(self):
        self.assertEqual(_ms_to_srt(0), "00:00:00,000")
        self.assertEqual(_ms_to_srt(2000), "00:00:02,000")
        self.assertEqual(_ms_to_srt(90000), "00:01:30,000")
        self.assertEqual(_ms_to_srt(3661500), "01:01:01,500")


class TestProbe(unittest.TestCase):
    def test_probe_nonexistent(self):
        result = probe_file(Path("/nonexistent/file.mp4"))
        self.assertIn("error", result)

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_probe_generated_file(self):
        td = Path(tempfile.mkdtemp())
        gen = generate_test_frame(td / "probe_test.mp4", "PROBE", 2.0,
                                  spec=RenderSpec(width=320, height=240, fps=10))
        exec_result = execute_ffmpeg(gen["command"], timeout=30)
        if not exec_result["success"]:
            self.skipTest("FFmpeg generation failed")

        info = probe_file(td / "probe_test.mp4")
        self.assertNotIn("error", info)
        self.assertEqual(info["width"], 320)
        self.assertEqual(info["height"], 240)
        self.assertAlmostEqual(info["duration_s"], 2.0, delta=0.5)


class TestExportManifest(unittest.TestCase):
    def test_manifest_structure(self):
        clips = [
            {"clip_id": "C0001", "duration_ms": 10000},
            {"clip_id": "C0002", "duration_ms": 10000},
        ]
        manifest = build_export_manifest(clips, "output.mp4")
        self.assertEqual(manifest["asset_origin"], "TEST_PATTERN")
        self.assertEqual(manifest["evidence_class"], "SYNTHETIC_FIXTURE")
        self.assertFalse(manifest["live_dispatch"])
        self.assertEqual(manifest["expected"]["duration_ms"], 20000)
        self.assertEqual(manifest["expected"]["clip_count"], 2)
        self.assertIn("TEST_PATTERN", manifest["disclaimer"])

    def test_full_storyboard_manifest(self):
        clips = build_storyboard()
        clip_dicts = [
            {"clip_id": c.clip_id, "duration_ms": c.duration_ms}
            for c in clips
        ]
        manifest = build_export_manifest(clip_dicts, "the_last_stallion.mp4")
        self.assertEqual(manifest["expected"]["duration_ms"], 90000)
        self.assertEqual(manifest["expected"]["duration_s"], 90.0)
        self.assertEqual(manifest["expected"]["clip_count"], 9)
        self.assertEqual(manifest["expected"]["aspect_ratio"], "16:9")

    def test_custom_spec_manifest(self):
        spec = RenderSpec(width=3840, height=2160, fps=60)
        manifest = build_export_manifest(
            [{"clip_id": "C1", "duration_ms": 5000}],
            "4k.mp4", spec=spec,
        )
        self.assertEqual(manifest["expected"]["width"], 3840)
        self.assertEqual(manifest["expected"]["fps"], 60)


class TestFullAssemblyPipeline(unittest.TestCase):
    """End-to-end: generate test patterns → concat file → assembly command → probe."""

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_full_pipeline_3_clips(self):
        td = Path(tempfile.mkdtemp())
        clips = build_storyboard()[:3]
        clip_dicts = [
            {"clip_id": c.clip_id, "duration_ms": c.duration_ms}
            for c in clips
        ]

        spec = RenderSpec(width=320, height=240, fps=10)
        gen_results = generate_clip_test_patterns(td / "clips", clip_dicts, spec)
        for r in gen_results:
            self.assertTrue(r["execution"]["success"],
                            f"{r['clip_id']}: {r['execution']}")

        concat_clips = [
            {"clip_id": r["clip_id"], "file_path": r["output_path"]}
            for r in gen_results
        ]
        concat_path = build_concat_file(concat_clips, td / "concat.txt")

        output_path = td / "assembled.mp4"
        cmd = build_assembly_command(concat_path, output_path, spec)
        result = execute_ffmpeg(cmd, timeout=60)
        self.assertTrue(result["success"], f"Assembly failed: {result}")

        info = probe_file(output_path)
        self.assertNotIn("error", info)
        self.assertEqual(info["width"], 320)
        self.assertAlmostEqual(info["duration_s"], 30.0, delta=1.0)


class TestStoryboardSubtitles(unittest.TestCase):
    def test_build_from_storyboard(self):
        td = Path(tempfile.mkdtemp())
        clips = build_storyboard()
        all_lines = []
        for clip in clips:
            for dl in clip.dialogue_lines:
                all_lines.append({
                    "start_ms": dl.start_ms, "end_ms": dl.end_ms,
                    "text": dl.text,
                })
        path = build_subtitle_file(all_lines, td / "stallion.srt")
        content = path.read_text()
        self.assertEqual(content.count("-->"), 9)
        self.assertIn("Nox", content)


if __name__ == "__main__":
    unittest.main()
