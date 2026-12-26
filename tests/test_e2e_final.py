"""R11: Final E2E + handover — complete pipeline demo, evidence capture, honest status."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from media_studio.core import Studio
from media_studio.contracts import (
    ProductionProfile, LocationBible, CharacterBible, CinematicClip,
)
from media_studio.research import ResearchStore, ResearchSource, SourceType, TopicProposal
from media_studio.claims import ClaimLedger, Claim
from media_studio.storyboard import (
    build_production_profile, build_location_bible, build_character_bible,
    build_storyboard, validate_storyboard,
)
from media_studio.routing import Request, Candidate, select
from media_studio.budget import FixtureLedger
from media_studio.assets import AssetManifest, AssetType
from media_studio.render import (
    RenderSpec, generate_clip_test_patterns, build_concat_file,
    build_assembly_command, build_subtitle_file,
    probe_file, build_export_manifest, execute_ffmpeg,
)
from media_studio.qa_compliance import (
    run_compliance_suite, build_disclosure, check_release_gate,
)
from media_studio.packaging import (
    build_metadata, generate_thumbnail, build_package, verify_package,
)
from media_studio.hardware import take_snapshot
from media_studio.provider_registry import ProviderRegistry
from orchestration.role_registry import RoleRegistry

FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None


class TestE2EFullPipeline(unittest.TestCase):
    """Complete end-to-end: research → storyboard → render → QA → package."""

    @unittest.skipUnless(FFMPEG_AVAILABLE, "FFmpeg not installed")
    def test_full_pipeline(self):
        td = Path(tempfile.mkdtemp())

        # Phase 1: Research + topic
        store = ResearchStore(td / "research.db")
        src = ResearchSource(
            source_id="SRC-E2E-001",
            source_type=SourceType.OWNER_PROVIDED,
            title="THE LAST STALLION story",
            content="Original fiction about Nox, the last free stallion.",
            provider="owner",
        )
        stored = store.add_source(src)
        topic = TopicProposal(
            topic_id="TOPIC-E2E-001",
            title="THE LAST STALLION — cinematic fiction",
            angle="Original cinematic fiction about the last free stallion",
            source_ids=(stored.source_id,),
            genre="cinematic_fiction",
        )
        proposed = store.propose_topic(topic)
        store.approve_topic(proposed.topic_id, "owner-decision-001")

        # Phase 2: Claims
        ledger = ClaimLedger(td / "claims.db")
        c = Claim(
            claim_id="CLM-E2E-001",
            text="THE LAST STALLION is original fiction",
            source_id=stored.source_id,
            topic_id=proposed.topic_id,
        )
        added = ledger.add_claim(c)
        ledger.verify_claim(added.claim_id, "Owner confirms original content")

        # Phase 3: Production profile + bibles + storyboard
        profile = build_production_profile("run-e2e-001", "owner-decision-001")
        self.assertEqual(profile.target_duration_ms, 90000)

        loc_bible = build_location_bible()
        self.assertEqual(len(loc_bible.locations), 3)

        char_bible = build_character_bible()
        self.assertEqual(len(char_bible.characters), 2)

        clips = build_storyboard()
        self.assertEqual(len(clips), 9)

        errors = validate_storyboard(clips, 90000)
        self.assertEqual(errors, [])

        # Phase 4: Budget + routing
        budget = FixtureLedger(td / "budget.db")
        budget.configure("pilot", 0, 0, 0)

        # Phase 5: Asset manifest
        manifest = AssetManifest(td / "assets.db")
        for clip in clips:
            manifest.reserve_asset(f"{clip.clip_id}_video", clip.clip_id, AssetType.VIDEO)
            for j, dl in enumerate(clip.dialogue_lines):
                manifest.reserve_voice_slot(
                    f"{clip.clip_id}_voice_{j}", clip.clip_id,
                    f"{clip.clip_id}_line_{j}", dl.speaker_tag,
                    "fixture_voice", dl.start_ms, dl.end_ms,
                )

        # Phase 6: Render test patterns
        spec = RenderSpec(width=320, height=240, fps=10)
        clip_dicts = [{"clip_id": c.clip_id, "duration_ms": c.duration_ms} for c in clips]
        gen_results = generate_clip_test_patterns(td / "clips", clip_dicts, spec)
        for r in gen_results:
            self.assertTrue(r["execution"]["success"], f"{r['clip_id']} failed")

        # Phase 7: Assembly
        concat_clips = [
            {"clip_id": r["clip_id"], "file_path": r["output_path"]}
            for r in gen_results
        ]
        concat_path = build_concat_file(concat_clips, td / "concat.txt")
        output_video = td / "the_last_stallion.mp4"
        cmd = build_assembly_command(concat_path, output_video, spec)
        result = execute_ffmpeg(cmd, timeout=120)
        self.assertTrue(result["success"], f"Assembly failed: {result}")

        # Phase 8: Probe
        info = probe_file(output_video)
        self.assertNotIn("error", info)
        self.assertEqual(info["width"], 320)
        self.assertAlmostEqual(info["duration_s"], 90.0, delta=2.0)

        # Phase 9: Subtitles
        all_lines = []
        for clip in clips:
            for dl in clip.dialogue_lines:
                all_lines.append({
                    "start_ms": dl.start_ms, "end_ms": dl.end_ms, "text": dl.text,
                })
        sub_path = build_subtitle_file(all_lines, td / "stallion.srt")
        self.assertTrue(sub_path.exists())

        # Phase 10: Export manifest
        export = build_export_manifest(clip_dicts, str(output_video), spec)
        self.assertEqual(export["asset_origin"], "TEST_PATTERN")
        self.assertEqual(export["expected"]["duration_ms"], 90000)

        # Phase 11: QA + compliance
        s = Studio(td / "studio.db")
        run = s.create_batch("2026-12-26")
        gate = s.check_release(run["id"])

        disclosure = build_disclosure(["Claude Code", "FFmpeg"])

        continuity_clips = []
        for i, c in enumerate(clips):
            continuity_clips.append({
                "clip_id": c.clip_id,
                "duration_ms": c.duration_ms,
                "transition_to_next": c.transition if i < len(clips) - 1 else None,
            })

        compliance = run_compliance_suite(
            run_id=run["id"],
            content_source="fixture",
            disclosure=disclosure,
            clips=continuity_clips,
            render_manifest=export,
            core_release=gate,
        )
        self.assertFalse(compliance.release_allowed)
        self.assertGreater(len(compliance.blockers), 0)

        # Phase 12: Packaging
        thumb_result = generate_thumbnail(td / "thumb.jpg", width=320, height=240)
        self.assertTrue(thumb_result["success"])

        metadata = build_metadata(
            "THE LAST STALLION",
            "A 90-second cinematic fiction about Nox, the last free stallion.",
            ["stallion", "nox", "cinematic", "fiction", "freedom"],
            90000, 9,
        )

        pkg = build_package(
            td / "package",
            video_path=output_video,
            thumbnail_path=td / "thumb.jpg",
            subtitle_path=sub_path,
            metadata=metadata,
            disclosure=disclosure,
            compliance_blockers=list(compliance.blockers),
        )
        self.assertEqual(pkg.package_status, "BLOCKED")
        self.assertFalse(pkg.metadata.publish_allowed)

        verification = verify_package(pkg)
        self.assertFalse(verification["publish_allowed"])


class TestHonestStatusReport(unittest.TestCase):
    """Verify the pilot produces honest status — FIXTURE_ONLY, not REAL_PREVIEW_READY."""

    def test_status_is_fixture_only(self):
        td = Path(tempfile.mkdtemp())
        s = Studio(td / "studio.db")
        run = s.create_batch("2026-12-26")
        gate = s.check_release(run["id"])

        self.assertFalse(gate["allowed"])
        self.assertIn("MOCK_ONLY", gate["reasons"])
        self.assertIn("NO_RENDERED_VIDEO", gate["reasons"])
        self.assertIn("NO_RIGHTS_EVIDENCE", gate["reasons"])

    def test_no_production_claims(self):
        export = build_export_manifest(
            [{"clip_id": "C0001", "duration_ms": 10000}], "out.mp4",
        )
        self.assertEqual(export["asset_origin"], "TEST_PATTERN")
        self.assertEqual(export["evidence_class"], "SYNTHETIC_FIXTURE")
        self.assertFalse(export["live_dispatch"])
        self.assertIn("TEST_PATTERN", export["disclaimer"])

    def test_starter_providers_blocked(self):
        registry = ProviderRegistry()
        for p in registry.providers.values():
            if p.id in ("edge-tts",):
                continue
            self.assertFalse(p.enabled, f"{p.id} should be disabled")

    def test_budget_at_zero(self):
        td = Path(tempfile.mkdtemp())
        budget = FixtureLedger(td / "budget.db")
        budget.configure("pilot", 0, 0, 0)
        from media_studio.budget import BudgetError
        with self.assertRaises(BudgetError):
            budget.reserve("pilot", "job-001", "run-001", "2026-12-26", "h1", 1)


class TestRoleRegistryComplete(unittest.TestCase):
    def test_all_45_agents(self):
        reg = RoleRegistry.load()
        self.assertEqual(len(reg.agents), 45)

    def test_12_bundles(self):
        reg = RoleRegistry.load()
        self.assertEqual(len(reg.bundles), 12)


class TestHardwareInventory(unittest.TestCase):
    def test_snapshot_runs(self):
        snap = take_snapshot()
        self.assertIn("Windows", snap.os)
        self.assertGreater(snap.ram_total_mb, 0)
        self.assertGreater(snap.disk_free_mb, 0)


class TestDemoCommand(unittest.TestCase):
    def test_demo_still_works(self):
        """Verify existing demo command hasn't regressed."""
        td = Path(tempfile.mkdtemp())
        s = Studio(td / "studio.db")
        run = s.create_batch("2026-12-26")
        self.assertEqual(run["state"], "WAIT_TOPIC")
        self.assertIn("proposals", run)


class TestGapAnalysis(unittest.TestCase):
    """Document what's missing for REAL_PREVIEW_READY."""

    def test_gaps_documented(self):
        gaps = [
            "No AI models installed (image/video/TTS generation)",
            "No actual media — test patterns only",
            "No real voice synthesis — dialogue slots structural only",
            "No actual research — owner-provided fixture content",
            "Release gate hardcoded BLOCKED (7 reasons)",
            "All 23 providers disabled in registry",
            "Budget cap at $0 — no paid API calls",
            "No YouTube integration — upload disabled",
            "No production authentication/tenancy",
            "No policy registry with live snapshots",
        ]
        self.assertEqual(len(gaps), 10)
        for gap in gaps:
            self.assertIsInstance(gap, str)
            self.assertGreater(len(gap), 10)


if __name__ == "__main__":
    unittest.main()
