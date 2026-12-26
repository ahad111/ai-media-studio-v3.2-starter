"""Tests for deterministic fixture-only routing."""
import unittest
from datetime import datetime, timezone, timedelta

from media_studio.routing import (
    Candidate,
    Mode,
    Request,
    RouteError,
    select,
)


def _now():
    return datetime.now(timezone.utc)


def _candidate(pid="p1", caps=("image",), local=True, enabled=True, rights=True,
               quality=80, vram=4000, quote=0, expires_delta=3600):
    return Candidate(
        provider_id=pid, capabilities=caps, local=local,
        enabled_fixture=enabled, rights_fixture=rights,
        quality_fixture=quality, required_vram_mb=vram,
        quote_microusd=quote,
        quote_expires=_now() + timedelta(seconds=expires_delta),
    )


def _request(scope="scene-1", rev="a" * 64, cap="image", quality=50,
             vram=6000, mode=Mode.FREE, paid=False, budget=0, pin=None):
    return Request(scope=scope, revision_hash=rev, capability=cap,
                   quality_floor=quality, max_vram_mb=vram, mode=mode,
                   paid_authorized=paid, remaining_microusd=budget,
                   pinned_provider=pin)


class TestRoutingBasic(unittest.TestCase):
    def test_free_local_selected(self):
        result = select(_request(), [_candidate()])
        self.assertEqual(result["status"], "FIXTURE_SELECTED")
        self.assertEqual(result["provider_id"], "p1")

    def test_no_candidates_blocked(self):
        result = select(_request(), [])
        self.assertEqual(result["status"], "BLOCKED")

    def test_disabled_rejected(self):
        result = select(_request(), [_candidate(enabled=False)])
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["rejected"]["p1"], "UNVERIFIED_OR_DISABLED")

    def test_capability_mismatch(self):
        result = select(_request(cap="video"), [_candidate(caps=("image",))])
        self.assertEqual(result["rejected"]["p1"], "CAPABILITY")

    def test_quality_below_floor(self):
        result = select(_request(quality=90), [_candidate(quality=50)])
        self.assertEqual(result["rejected"]["p1"], "QUALITY")

    def test_vram_exceeded(self):
        result = select(_request(vram=2000), [_candidate(vram=4000)])
        self.assertEqual(result["rejected"]["p1"], "VRAM")

    def test_free_only_blocks_paid(self):
        result = select(_request(), [_candidate(quote=100)])
        self.assertEqual(result["rejected"]["p1"], "FREE_ONLY")

    def test_paid_no_approval(self):
        result = select(_request(mode=Mode.HYBRID), [_candidate(quote=100, local=False)])
        self.assertEqual(result["rejected"]["p1"], "NO_PAID_APPROVAL")

    def test_paid_over_budget(self):
        result = select(_request(mode=Mode.HYBRID, paid=True, budget=50),
                        [_candidate(quote=100, local=False)])
        self.assertEqual(result["rejected"]["p1"], "BUDGET")

    def test_paid_within_budget(self):
        result = select(_request(mode=Mode.HYBRID, paid=True, budget=200),
                        [_candidate(pid="cloud", quote=100, local=False)])
        self.assertEqual(result["status"], "FIXTURE_SELECTED")
        self.assertEqual(result["provider_id"], "cloud")

    def test_expired_quote(self):
        result = select(_request(), [_candidate(expires_delta=-1)])
        self.assertEqual(result["rejected"]["p1"], "QUOTE_UNKNOWN_OR_EXPIRED")

    def test_pinned_provider(self):
        c1 = _candidate(pid="p1", quality=90)
        c2 = _candidate(pid="p2", quality=80)
        result = select(_request(pin="p2"), [c1, c2])
        self.assertEqual(result["provider_id"], "p2")

    def test_premium_ranks_quality(self):
        c1 = _candidate(pid="hi-q", quality=95)
        c2 = _candidate(pid="lo-q", quality=60)
        result = select(_request(mode=Mode.PREMIUM), [c1, c2])
        self.assertEqual(result["provider_id"], "hi-q")


class TestRoutingValidation(unittest.TestCase):
    def test_invalid_scope(self):
        with self.assertRaises(RouteError):
            select(Request("", "h" * 64, "image", 50, 6000, Mode.FREE), [])

    def test_duplicate_provider(self):
        with self.assertRaises(RouteError):
            select(_request(), [_candidate(pid="p1"), _candidate(pid="p1")])

    def test_quality_over_100(self):
        with self.assertRaises(RouteError):
            select(_request(quality=101), [])


class TestRoutingEvidence(unittest.TestCase):
    def test_always_fixture(self):
        result = select(_request(), [_candidate()])
        self.assertEqual(result["evidence_class"], "SYNTHETIC_FIXTURE")
        self.assertFalse(result["live_dispatch"])


if __name__ == "__main__":
    unittest.main()
