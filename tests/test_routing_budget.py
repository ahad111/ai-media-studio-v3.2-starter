import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from media_studio.routing import Candidate, Request, Mode, select, RouteError
from media_studio.budget import FixtureLedger, BudgetError

NOW=datetime(2026,12,25,tzinfo=timezone.utc)
LOCAL=Candidate("local",("image","video"),True,True,True,85,4000,0,NOW+timedelta(hours=1))
PAID=Candidate("paid",("image","video"),False,True,True,95,0,100,NOW+timedelta(hours=1))
REQ=Request("test-channel","synthetic-hash","video",80,6000,Mode.FREE)
class RoutingTests(unittest.TestCase):
    def plan(self,r=REQ,c=(LOCAL,PAID)):
        return select(r,list(c),at=NOW)
    def test_free(self): self.assertEqual(self.plan()["provider_id"],"local")
    def test_free_never_paid(self):
        r=replace(REQ,quality_floor=90,paid_authorized=True,remaining_microusd=1000)
        self.assertEqual(self.plan(r)["status"],"BLOCKED")
    def test_hybrid_free_first(self):
        self.assertEqual(self.plan(replace(REQ,mode=Mode.HYBRID,paid_authorized=True,remaining_microusd=100))["provider_id"],"local")
    def test_hybrid_needs_approval(self):
        self.assertEqual(self.plan(replace(REQ,mode=Mode.HYBRID,quality_floor=90,remaining_microusd=100))["rejected"]["paid"],"NO_PAID_APPROVAL")
    def test_adaptive_quality_escalation(self):
        self.assertEqual(self.plan(replace(REQ,mode=Mode.ADAPTIVE,quality_floor=90,paid_authorized=True,remaining_microusd=100))["provider_id"],"paid")
    def test_premium_prefers_quality(self):
        self.assertEqual(self.plan(replace(REQ,mode=Mode.PREMIUM,paid_authorized=True,remaining_microusd=100))["provider_id"],"paid")
    def test_cap(self):
        self.assertEqual(self.plan(replace(REQ,mode=Mode.PREMIUM,quality_floor=90,paid_authorized=True,remaining_microusd=99))["status"],"BLOCKED")
    def test_license(self):
        self.assertEqual(self.plan(c=(replace(LOCAL,rights_fixture=False),))["rejected"]["local"],"UNVERIFIED_OR_DISABLED")
    def test_disabled(self):
        self.assertEqual(self.plan(c=(replace(LOCAL,enabled_fixture=False),))["status"],"BLOCKED")
    def test_vram(self):
        self.assertEqual(self.plan(replace(REQ,max_vram_mb=3999))["rejected"]["local"],"VRAM")
    def test_expired(self):
        self.assertEqual(self.plan(c=(replace(LOCAL,quote_expires=NOW),))["status"],"BLOCKED")
    def test_unknown_cost(self):
        self.assertEqual(self.plan(c=(replace(LOCAL,cost_known=False),))["status"],"BLOCKED")
    def test_pin(self):
        self.assertEqual(self.plan(replace(REQ,pinned_provider="other"))["status"],"BLOCKED")
    def test_unsupported(self):
        self.assertEqual(self.plan(replace(REQ,capability="lip_sync"))["status"],"BLOCKED")
    def test_fixture_never_live(self):
        self.assertFalse(self.plan()["live_dispatch"])
    def test_bad_integer(self):
        with self.assertRaises(RouteError): self.plan(replace(REQ,remaining_microusd=True))
    def test_duplicate_provider(self):
        with self.assertRaises(RouteError): self.plan(c=(LOCAL,LOCAL))

class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"budget.db"
        self.l=FixtureLedger(self.path)
        self.l.configure("ch",100,150,100)
    def tearDown(self): self.tmp.cleanup()
    def reserve(self,job="j",run="r",day="2026-12-25",amount=60,scope="ch",approval=True,quote="q"):
        return self.l.reserve(scope,job,run,day,quote,amount,paid_authorized=approval)
    def test_zero_cost_without_approval(self):
        self.assertEqual(self.reserve(amount=0,approval=False)["amount"],0)
    def test_paid_denied(self):
        with self.assertRaises(BudgetError): self.reserve(approval=False)
    def test_duplicate_exact(self):
        self.assertEqual(self.reserve(),self.reserve())
    def test_duplicate_changed_quote(self):
        self.reserve()
        with self.assertRaisesRegex(BudgetError,"IDEMPOTENCY_CONFLICT"): self.reserve(quote="changed")
    def test_day_cap(self):
        self.reserve()
        with self.assertRaisesRegex(BudgetError,"DAY_CAP"): self.reserve(job="j2",run="r2")
    def test_month_cap(self):
        self.reserve(amount=100)
        with self.assertRaisesRegex(BudgetError,"MONTH_CAP"): self.reserve(job="j2",run="r2",day="2026-12-26",amount=60)
    def test_run_cap(self):
        self.reserve()
        with self.assertRaisesRegex(BudgetError,"RUN_CAP"): self.reserve(job="j2",day="2026-12-26")
    def test_scope(self):
        self.reserve(amount=100)
        self.l.configure("ch2",100,150,100)
        self.assertEqual(self.reserve(scope="ch2",amount=100)["status"],"RESERVED")
    def test_unknown_keeps_reservation(self):
        self.reserve()
        self.l.reconcile("ch","j","unknown")
        with self.assertRaises(BudgetError): self.reserve(job="j2")
    def test_actual_releases_difference(self):
        self.reserve()
        self.l.reconcile("ch","j","settle",20)
        self.assertEqual(self.reserve(job="j2",amount=80)["amount"],80)
    def test_no_charge_release(self):
        self.reserve(amount=100)
        self.l.reconcile("ch","j","confirmed_no_charge")
        self.assertEqual(self.reserve(job="j2",amount=100)["status"],"RESERVED")
    def test_overrun_blocks(self):
        self.reserve()
        self.assertEqual(self.l.reconcile("ch","j","settle",70)["status"],"OVERRUN")
        with self.assertRaisesRegex(BudgetError,"UNRESOLVED_OVERRUN"): self.reserve(job="j2",amount=1)
    def test_terminal_conflict(self):
        self.reserve()
        self.l.reconcile("ch","j","settle",10)
        with self.assertRaisesRegex(BudgetError,"TERMINAL_CONFLICT"): self.l.reconcile("ch","j","confirmed_no_charge")
    def test_restart(self):
        self.reserve()
        self.l=FixtureLedger(self.path)
        self.assertEqual(self.reserve()["amount"],60)
    def test_concurrency(self):
        def work(i):
            try: self.reserve(job=str(i),run=str(i));return True
            except BudgetError: return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(work,range(4))),1)
    def test_no_cap(self):
        with self.assertRaisesRegex(BudgetError,"CAP_REQUIRED"): self.reserve(scope="unknown")
    def test_negative(self):
        with self.assertRaises(RouteError): self.reserve(amount=-1)
    def test_reconfigure_refused(self):
        with self.assertRaises(BudgetError): self.l.configure("ch",200,200,200)
