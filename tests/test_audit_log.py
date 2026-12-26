"""Tests for audit log."""
import unittest

from media_studio.audit_log import AuditEntry, AuditLog


class TestAuditEntry(unittest.TestCase):
    def test_frozen(self):
        e = AuditEntry("AUD-1", "2026-12-26T00:00:00", "owner", "create", "run", "r1")
        with self.assertRaises(AttributeError):
            e.actor = "other"

    def test_content_hash(self):
        e = AuditEntry("AUD-1", "2026-12-26T00:00:00", "owner", "create", "run", "r1")
        self.assertEqual(len(e.content_hash), 64)

    def test_hash_deterministic(self):
        e = AuditEntry("AUD-1", "2026-12-26T00:00:00", "owner", "create", "run", "r1")
        self.assertEqual(e.content_hash, e.content_hash)


class TestAuditLog(unittest.TestCase):
    def setUp(self):
        self.log = AuditLog()

    def test_append(self):
        entry = self.log.append("owner", "create_run", "run", "r1")
        self.assertEqual(entry.entry_id, "AUD-000001")
        self.assertEqual(self.log.size, 1)

    def test_chain(self):
        self.log.append("owner", "create", "run", "r1")
        self.log.append("owner", "approve", "run", "r1")
        self.log.append("system", "export", "run", "r1")
        self.assertTrue(self.log.verify_chain())

    def test_first_entry_no_prev(self):
        entry = self.log.append("owner", "create", "run", "r1")
        self.assertEqual(entry.prev_hash, "")

    def test_entries_for(self):
        self.log.append("owner", "create", "run", "r1")
        self.log.append("owner", "create", "run", "r2")
        self.log.append("owner", "approve", "run", "r1")
        entries = self.log.entries_for("r1")
        self.assertEqual(len(entries), 2)

    def test_entries_by_actor(self):
        self.log.append("owner", "create", "run", "r1")
        self.log.append("compliance", "review", "run", "r1")
        owner_entries = self.log.entries_by_actor("owner")
        self.assertEqual(len(owner_entries), 1)

    def test_last_n(self):
        for i in range(5):
            self.log.append("owner", f"action-{i}", "run", "r1")
        last3 = self.log.last_n(3)
        self.assertEqual(len(last3), 3)

    def test_to_json(self):
        self.log.append("owner", "create", "run", "r1")
        data = self.log.to_json()
        self.assertEqual(len(data), 1)
        self.assertIn("hash", data[0])

    def test_stallion_audit_trail(self):
        self.log.append("owner", "approve_topic", "topic", "stallion-001")
        self.log.append("system", "start_research", "run", "stallion-run")
        self.log.append("system", "complete_script", "run", "stallion-run")
        self.log.append("system", "generate_media", "run", "stallion-run")
        self.log.append("compliance", "review_qa", "run", "stallion-run")
        self.log.append("owner", "approve_release", "run", "stallion-run")
        self.assertTrue(self.log.verify_chain())
        self.assertEqual(self.log.size, 6)
        trail = self.log.entries_for("stallion-run")
        self.assertEqual(len(trail), 5)


if __name__ == "__main__":
    unittest.main()
