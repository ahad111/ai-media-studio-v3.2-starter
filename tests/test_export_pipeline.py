"""Tests for export pipeline."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from media_studio.export_pipeline import (
    ExportArtifact,
    ExportManifest,
    TimelineEntry,
    build_timeline,
    timeline_to_json,
)


class TestExportArtifact(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_compute_hash(self):
        f = self.tmpdir / "test.txt"
        f.write_text("hello world")
        a = ExportArtifact(str(f), "text")
        h = a.compute_hash()
        self.assertTrue(h)
        self.assertGreater(a.size_bytes, 0)

    def test_hash_deterministic(self):
        f = self.tmpdir / "test.txt"
        f.write_text("same content")
        a1 = ExportArtifact(str(f), "text")
        a2 = ExportArtifact(str(f), "text")
        self.assertEqual(a1.compute_hash(), a2.compute_hash())

    def test_missing_file(self):
        a = ExportArtifact("/nonexistent/file.mp4", "video")
        h = a.compute_hash()
        self.assertEqual(h, "")


class TestExportManifest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self.test_file = self.tmpdir / "video.mp4"
        self.test_file.write_bytes(b"fake video data")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_add_artifact(self):
        m = ExportManifest(run_id="r1", title="Test")
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        self.assertEqual(len(m.artifacts), 1)
        self.assertTrue(m.artifacts[0].content_hash)

    def test_manifest_hash(self):
        m = ExportManifest(run_id="r1", title="Test")
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        h = m.compute_manifest_hash()
        self.assertTrue(h)
        self.assertEqual(len(h), 64)

    def test_manifest_hash_deterministic(self):
        m1 = ExportManifest(run_id="r1", title="Test")
        m1.add_artifact(ExportArtifact(str(self.test_file), "video"))
        m2 = ExportManifest(run_id="r1", title="Test")
        m2.add_artifact(ExportArtifact(str(self.test_file), "video"))
        self.assertEqual(m1.compute_manifest_hash(), m2.compute_manifest_hash())

    def test_validate_ok(self):
        m = ExportManifest(run_id="r1", title="Test")
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        m.compute_manifest_hash()
        self.assertEqual(m.validate(), [])

    def test_validate_missing_title(self):
        m = ExportManifest(run_id="r1")
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        m.compute_manifest_hash()
        errors = m.validate()
        self.assertTrue(any("title" in e.lower() for e in errors))

    def test_validate_no_artifacts(self):
        m = ExportManifest(run_id="r1", title="Test")
        m.compute_manifest_hash()
        errors = m.validate()
        self.assertTrue(any("artifact" in e.lower() for e in errors))

    def test_validate_no_hash(self):
        m = ExportManifest(run_id="r1", title="Test")
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        errors = m.validate()
        self.assertTrue(any("manifest hash" in e.lower() for e in errors))

    def test_to_json(self):
        m = ExportManifest(run_id="r1", title="Stallion", duration_s=30.0)
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        m.compute_manifest_hash()
        data = m.to_json()
        self.assertEqual(data["run_id"], "r1")
        self.assertEqual(data["title"], "Stallion")
        self.assertEqual(len(data["artifacts"]), 1)

    def test_save(self):
        m = ExportManifest(run_id="r1", title="Stallion")
        m.add_artifact(ExportArtifact(str(self.test_file), "video"))
        m.compute_manifest_hash()
        out = self.tmpdir / "export"
        path = m.save(out)
        self.assertTrue(os.path.exists(path))
        loaded = json.loads(Path(path).read_text())
        self.assertEqual(loaded["run_id"], "r1")


class TestTimeline(unittest.TestCase):
    def test_build_timeline(self):
        clips = [
            {"id": "c1", "duration_s": 10, "type": "video", "hash": "h1"},
            {"id": "c2", "duration_s": 10, "type": "video", "hash": "h2"},
            {"id": "c3", "duration_s": 10, "type": "video", "hash": "h3"},
        ]
        entries = build_timeline(clips)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].start_s, 0.0)
        self.assertEqual(entries[0].end_s, 10.0)
        self.assertEqual(entries[1].start_s, 10.0)
        self.assertEqual(entries[2].end_s, 30.0)

    def test_stallion_timeline(self):
        clips = [
            {"id": "prairie", "duration_s": 10, "type": "video"},
            {"id": "ridge", "duration_s": 10, "type": "video"},
            {"id": "valley", "duration_s": 10, "type": "video"},
        ]
        entries = build_timeline(clips)
        self.assertEqual(entries[-1].end_s, 30.0)

    def test_timeline_to_json(self):
        entries = [TimelineEntry("c1", 0, 0.0, 10.0, "video", "h1")]
        data = timeline_to_json(entries)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["clip_id"], "c1")
        self.assertEqual(data[0]["start_s"], 0.0)

    def test_empty_timeline(self):
        self.assertEqual(build_timeline([]), [])


if __name__ == "__main__":
    unittest.main()
