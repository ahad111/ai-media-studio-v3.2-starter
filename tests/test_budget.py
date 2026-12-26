"""Tests for budget ledger."""
import tempfile
import unittest
from pathlib import Path

from media_studio.budget import BudgetError, FixtureLedger


class TestFixtureLedger(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db_path = Path(self.tmpdir) / "budget.db"
        self.ledger = FixtureLedger(self.db_path)

    def test_configure(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)

    def test_configure_empty_scope_raises(self):
        with self.assertRaises(BudgetError):
            self.ledger.configure("", 100000, 500000, 50000)

    def test_configure_idempotent(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.configure("ch-1", 100000, 500000, 50000)

    def test_configure_change_raises(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        with self.assertRaises(BudgetError):
            self.ledger.configure("ch-1", 200000, 500000, 50000)

    def test_reserve_free(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        result = self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 0)
        self.assertEqual(result["status"], "RESERVED")

    def test_reserve_paid_no_approval_raises(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 1000)

    def test_reserve_paid_with_approval(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        result = self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 1000, paid_authorized=True)
        self.assertEqual(result["amount"], 1000)

    def test_reserve_idempotent(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 0)
        result = self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 0)
        self.assertEqual(result["status"], "RESERVED")

    def test_reserve_idempotency_conflict(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 0)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("ch-1", "job-1", "run-2", "2026-12-26", "hash1", 0)

    def test_cap_exceeded(self):
        self.ledger.configure("ch-1", 100, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 90, paid_authorized=True)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("ch-1", "job-2", "run-1", "2026-12-26", "hash2", 20, paid_authorized=True)

    def test_missing_binding_raises(self):
        with self.assertRaises(BudgetError):
            self.ledger.reserve("", "job-1", "run-1", "2026-12-26", "hash1", 0)

    def test_invalid_date_raises(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("ch-1", "job-1", "run-1", "not-a-date", "hash1", 0)

    def test_no_cap_raises(self):
        with self.assertRaises(BudgetError):
            self.ledger.reserve("nocap", "job-1", "run-1", "2026-12-26", "hash1", 0)

    def test_reconcile_settle(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 1000, paid_authorized=True)
        result = self.ledger.reconcile("ch-1", "job-1", "settle", actual=800)
        self.assertEqual(result["status"], "SETTLED")
        self.assertEqual(result["actual"], 800)

    def test_reconcile_overrun(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 1000, paid_authorized=True)
        result = self.ledger.reconcile("ch-1", "job-1", "settle", actual=1500)
        self.assertEqual(result["status"], "OVERRUN")

    def test_reconcile_release(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 0)
        result = self.ledger.reconcile("ch-1", "job-1", "confirmed_no_charge")
        self.assertEqual(result["status"], "RELEASED")

    def test_reconcile_unknown_job_raises(self):
        with self.assertRaises(BudgetError):
            self.ledger.reconcile("ch-1", "nope", "settle", actual=0)

    def test_terminal_conflict(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 1000, paid_authorized=True)
        self.ledger.reconcile("ch-1", "job-1", "settle", actual=800)
        with self.assertRaises(BudgetError):
            self.ledger.reconcile("ch-1", "job-1", "settle", actual=900)

    def test_overrun_blocks_new(self):
        self.ledger.configure("ch-1", 100000, 500000, 50000)
        self.ledger.reserve("ch-1", "job-1", "run-1", "2026-12-26", "hash1", 1000, paid_authorized=True)
        self.ledger.reconcile("ch-1", "job-1", "settle", actual=1500)
        with self.assertRaises(BudgetError):
            self.ledger.reserve("ch-1", "job-2", "run-1", "2026-12-26", "hash2", 500, paid_authorized=True)


if __name__ == "__main__":
    unittest.main()
