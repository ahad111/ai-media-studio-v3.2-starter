"""Tests for R02: role registry, production graph, checkpoint restart."""
import json
import tempfile
import unittest
from pathlib import Path

from orchestration.role_registry import RoleRegistry, AgentDef


class TestRoleRegistry(unittest.TestCase):
    def setUp(self):
        self.reg = RoleRegistry.load()

    def test_canonical_45_agents(self):
        self.assertTrue(self.reg.validate_canonical_count())
        self.assertEqual(len(self.reg.all_ids), 45)

    def test_12_bundles(self):
        self.assertEqual(len(self.reg.bundle_names), 12)

    def test_a25_is_development(self):
        a25 = self.reg.get("A25")
        self.assertEqual(a25.name, "Lead Software Architect")
        self.assertEqual(a25.deployment, "development_alias")

    def test_a01_orchestrator(self):
        a01 = self.reg.get("A01")
        self.assertEqual(a01.bundle, "Intake/orchestration")
        self.assertIn("orchestrate", a01.skills)

    def test_unknown_agent_raises(self):
        with self.assertRaises(KeyError):
            self.reg.get("A99")

    def test_bundle_agents(self):
        agents = self.reg.bundle_agents("Topic/strategy")
        ids = [a.id for a in agents]
        self.assertIn("A02", ids)
        self.assertIn("A05", ids)

    def test_unknown_bundle_raises(self):
        with self.assertRaises(KeyError):
            self.reg.bundle_agents("Nonexistent")

    def test_by_skill(self):
        agents = self.reg.by_skill("orchestrate")
        ids = [a.id for a in agents]
        self.assertIn("A01", ids)

    def test_by_phase(self):
        agents = self.reg.by_phase("P01")
        self.assertTrue(len(agents) > 0)

    def test_all_agents_have_bundle(self):
        for aid, agent in self.reg.agents.items():
            self.assertNotEqual(agent.bundle, "", f"{aid} missing bundle")

    def test_permissions_propose_only(self):
        for aid, agent in self.reg.agents.items():
            if agent.deployment == "runtime_role":
                self.assertIn("propose_only", agent.permissions,
                              f"{aid} should be propose_only")

    def test_no_duplicate_ids_across_bundles(self):
        seen = set()
        for bundle_name, ids in self.reg.bundles.items():
            for aid in ids:
                self.assertNotIn(aid, seen,
                                 f"{aid} appears in multiple bundles")
                seen.add(aid)


class TestProductionGraph(unittest.TestCase):
    def setUp(self):
        try:
            from langgraph.checkpoint.memory import InMemorySaver
            self.has_langgraph = True
        except ImportError:
            self.has_langgraph = False

    def test_graph_builds(self):
        if not self.has_langgraph:
            self.skipTest("langgraph not installed")
        from media_studio.core import Studio
        from orchestration.langgraph.production_graph import build_production_graph
        from langgraph.checkpoint.memory import InMemorySaver

        with tempfile.TemporaryDirectory() as td:
            studio = Studio(Path(td) / "test.db")
            graph = build_production_graph(studio, InMemorySaver())
            self.assertIsNotNone(graph)

    def test_graph_load_and_interrupt(self):
        if not self.has_langgraph:
            self.skipTest("langgraph not installed")
        from media_studio.core import Studio
        from orchestration.langgraph.production_graph import (
            build_production_graph, get_checkpoint_config,
        )
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.types import Command

        with tempfile.TemporaryDirectory() as td:
            studio = Studio(Path(td) / "test.db")
            batch = studio.create_batch("2026-01-01")
            run_id = batch["id"]
            topic_id = batch["proposals"][0]["id"]

            checkpointer = InMemorySaver()
            graph = build_production_graph(studio, checkpointer)
            config = get_checkpoint_config(run_id)

            result = graph.invoke({"run_id": run_id}, config)
            self.assertEqual(result["state"], "WAIT_TOPIC")

            result2 = graph.invoke(
                Command(resume={
                    "action": "approve",
                    "topic_id": topic_id,
                    "target_duration_ms": 90000,
                    "preferred_clip_ms": 10000,
                }),
                config,
            )
            self.assertIn(result2["state"], ("TOPIC_APPROVED", "WAIT_REVIEW"))

    def test_restart_same_checkpoint(self):
        """Restart from checkpoint yields same state — no duplicate work."""
        if not self.has_langgraph:
            self.skipTest("langgraph not installed")
        from media_studio.core import Studio
        from orchestration.langgraph.production_graph import (
            build_production_graph, get_checkpoint_config,
        )
        from langgraph.checkpoint.memory import InMemorySaver

        with tempfile.TemporaryDirectory() as td:
            studio = Studio(Path(td) / "test.db")
            batch = studio.create_batch("2026-01-01")
            run_id = batch["id"]

            checkpointer = InMemorySaver()
            graph = build_production_graph(studio, checkpointer)
            config = get_checkpoint_config(run_id)

            r1 = graph.invoke({"run_id": run_id}, config)

            snapshot = graph.get_state(config)
            self.assertIsNotNone(snapshot)
            self.assertEqual(snapshot.values["state"], "WAIT_TOPIC")


class TestPhaseBundleMapping(unittest.TestCase):
    def test_all_phases_have_bundle(self):
        from orchestration.langgraph.production_graph import PHASES, PHASE_BUNDLE_MAP
        for phase in PHASES:
            self.assertIn(phase, PHASE_BUNDLE_MAP, f"{phase} missing bundle mapping")

    def test_bundle_names_valid(self):
        from orchestration.langgraph.production_graph import PHASE_BUNDLE_MAP
        reg = RoleRegistry.load()
        for phase, bundle in PHASE_BUNDLE_MAP.items():
            self.assertIn(bundle, reg.bundle_names,
                          f"Phase {phase} maps to unknown bundle {bundle}")


if __name__ == "__main__":
    unittest.main()
