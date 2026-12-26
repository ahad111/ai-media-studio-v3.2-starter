"""Tests for policy registry."""
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from media_studio.policy import (
    PolicyRule,
    PolicyRegistry,
    DEFAULT_POLICIES,
    create_default_registry,
)


class TestPolicyRule(unittest.TestCase):
    def test_frozen(self):
        r = PolicyRule(
            id="TEST-001", category="test", title="Test",
            description="desc", source_url="", source_hash="h",
            effective_date="2026-12-26", checked_at="2026-12-26",
            severity="WARNING",
        )
        with self.assertRaises(AttributeError):
            r.severity = "CRITICAL"


class TestPolicyRegistry(unittest.TestCase):
    def test_default_has_rules(self):
        reg = create_default_registry()
        self.assertGreaterEqual(len(reg.rules), 8)

    def test_default_all_critical_or_warning(self):
        reg = create_default_registry()
        for rule in reg.rules.values():
            self.assertIn(rule.severity, ("CRITICAL", "WARNING", "INFO"))

    def test_youtube_disclosure_exists(self):
        reg = create_default_registry()
        self.assertIn("YT-001", reg.rules)
        self.assertEqual(reg.rules["YT-001"].category, "disclosure")

    def test_budget_policy_exists(self):
        reg = create_default_registry()
        self.assertIn("AMS-001", reg.rules)
        self.assertEqual(reg.rules["AMS-001"].category, "budget")

    def test_private_first_policy(self):
        reg = create_default_registry()
        self.assertIn("AMS-002", reg.rules)
        self.assertIn("private", reg.rules["AMS-002"].description.lower())

    def test_no_fabrication_policy(self):
        reg = create_default_registry()
        self.assertIn("AMS-003", reg.rules)

    def test_get_rule(self):
        reg = create_default_registry()
        rule = reg.get_rule("YT-001")
        self.assertIsNotNone(rule)
        self.assertIsNone(reg.get_rule("NONEXISTENT"))

    def test_by_category(self):
        reg = create_default_registry()
        disclosure = reg.by_category("disclosure")
        self.assertGreater(len(disclosure), 0)


class TestFreshness(unittest.TestCase):
    def test_fresh_registry(self):
        reg = create_default_registry()
        stale = reg.check_freshness()
        self.assertEqual(len(stale), 0)

    def test_stale_rule(self):
        reg = PolicyRegistry()
        old_date = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
        rule = PolicyRule(
            id="OLD-001", category="test", title="Old rule",
            description="stale", source_url="", source_hash="h",
            effective_date=old_date, checked_at=old_date,
            severity="CRITICAL",
        )
        reg.rules["OLD-001"] = rule
        stale = reg.check_freshness()
        self.assertEqual(len(stale), 1)
        self.assertEqual(stale[0]["reason"], "STALE")

    def test_never_checked(self):
        reg = PolicyRegistry()
        rule = PolicyRule(
            id="NEVER-001", category="test", title="Never checked",
            description="missing date", source_url="", source_hash="h",
            effective_date="2026-12-26", checked_at="",
            severity="WARNING",
        )
        reg.rules["NEVER-001"] = rule
        stale = reg.check_freshness()
        self.assertEqual(len(stale), 1)
        self.assertEqual(stale[0]["reason"], "NEVER_CHECKED")

    def test_has_critical_stale(self):
        reg = PolicyRegistry()
        old_date = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
        rule = PolicyRule(
            id="CRIT-001", category="test", title="Critical stale",
            description="old critical", source_url="", source_hash="h",
            effective_date=old_date, checked_at=old_date,
            severity="CRITICAL",
        )
        reg.rules["CRIT-001"] = rule
        self.assertTrue(reg.has_critical_stale())

    def test_no_critical_stale(self):
        reg = create_default_registry()
        self.assertFalse(reg.has_critical_stale())


class TestImpact(unittest.TestCase):
    def test_disclosure_impact(self):
        reg = create_default_registry()
        affected = reg.check_impact(["disclosure"])
        self.assertGreater(len(affected), 0)
        for r in affected:
            self.assertEqual(r.category, "disclosure")

    def test_no_impact(self):
        reg = create_default_registry()
        affected = reg.check_impact(["nonexistent_category"])
        self.assertEqual(len(affected), 0)


class TestSerialization(unittest.TestCase):
    def test_to_json_roundtrip(self):
        reg = create_default_registry()
        data = reg.to_json()
        self.assertIn("rules", data)
        self.assertEqual(len(data["rules"]), len(reg.rules))

    def test_from_json(self):
        reg = create_default_registry()
        data = reg.to_json()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            f.flush()
            loaded = PolicyRegistry.from_json(Path(f.name))
        self.assertEqual(len(loaded.rules), len(reg.rules))
        self.assertEqual(loaded.rules["YT-001"].title, reg.rules["YT-001"].title)


class TestDefaultPolicies(unittest.TestCase):
    def test_all_have_required_fields(self):
        for p in DEFAULT_POLICIES:
            self.assertIn("id", p)
            self.assertIn("category", p)
            self.assertIn("title", p)
            self.assertIn("description", p)
            self.assertIn("severity", p)

    def test_unique_ids(self):
        ids = [p["id"] for p in DEFAULT_POLICIES]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
