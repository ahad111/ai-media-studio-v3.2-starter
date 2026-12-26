"""Tests for production API v2 — auth, state machine, tenant isolation."""
import unittest

from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from media_studio.db import create_tables, Base
from media_studio.api_v2 import app, _auth_store, configure_engine


class TestApiV2(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        configure_engine(engine)
        _auth_store._sessions.clear()
        self.client = TestClient(app)

    def _login(self, user_id="owner-1", tenant_id="t-1", role="OWNER"):
        resp = self.client.post("/api/v2/auth/login", json={
            "user_id": user_id,
            "tenant_id": tenant_id,
            "role": role,
        })
        self.assertEqual(resp.status_code, 200)
        return resp.json()["token"]

    def _auth_header(self, token):
        return {"Authorization": f"Bearer {token}"}


class TestHealth(TestApiV2):
    def test_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["mode"], "FREE_ONLY")
        self.assertFalse(data["release_enabled"])

    def test_ready(self):
        resp = self.client.get("/ready")
        self.assertEqual(resp.status_code, 200)


class TestAuth(TestApiV2):
    def test_login(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "user_id": "user-1",
            "tenant_id": "tenant-1",
            "role": "OWNER",
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("token", data)
        self.assertEqual(data["role"], "OWNER")

    def test_login_invalid_role(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "user_id": "user-1",
            "tenant_id": "tenant-1",
            "role": "SUPERADMIN",
        })
        self.assertEqual(resp.status_code, 400)

    def test_unauthorized(self):
        resp = self.client.get("/api/v2/runs")
        self.assertEqual(resp.status_code, 401)

    def test_bad_token(self):
        resp = self.client.get("/api/v2/runs", headers={
            "Authorization": "Bearer bad-token-123"
        })
        self.assertEqual(resp.status_code, 401)


class TestRuns(TestApiV2):
    def test_list_empty(self):
        token = self._login()
        resp = self.client.get("/api/v2/runs", headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), [])

    def test_create_run_needs_channel(self):
        token = self._login()
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-1",
            "local_date": "2026-12-26",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["state"], "DRAFT")
        self.assertEqual(data["version"], 1)

    def test_get_run_not_found(self):
        token = self._login()
        resp = self.client.get("/api/v2/runs/nonexistent", headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 404)


class TestTransitions(TestApiV2):
    def _create_run(self, token):
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-1",
            "local_date": "2026-12-26",
        }, headers=self._auth_header(token))
        return resp.json()["id"]

    def test_valid_transition(self):
        token = self._login()
        run_id = self._create_run(token)
        resp = self.client.post(f"/api/v2/runs/{run_id}/transition", json={
            "to_state": "RESEARCHING",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["state"], "RESEARCHING")
        self.assertEqual(data["version"], 2)

    def test_invalid_transition(self):
        token = self._login()
        run_id = self._create_run(token)
        resp = self.client.post(f"/api/v2/runs/{run_id}/transition", json={
            "to_state": "PUBLISHED",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 409)

    def test_editor_can_transition(self):
        token = self._login(role="EDITOR")
        run_id = self._create_run(token)
        resp = self.client.post(f"/api/v2/runs/{run_id}/transition", json={
            "to_state": "RESEARCHING",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)


class TestApprovals(TestApiV2):
    def _create_run(self, token):
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-1",
            "local_date": "2026-12-27",
        }, headers=self._auth_header(token))
        return resp.json()["id"]

    def test_approve(self):
        token = self._login()
        run_id = self._create_run(token)
        resp = self.client.post(f"/api/v2/runs/{run_id}/approve", json={
            "scope": "script",
            "bound_hash": "h" * 64,
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["decision"], "APPROVE")
        self.assertIn("approval_id", data)


class TestEvents(TestApiV2):
    def _create_and_transition(self, token):
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-1",
            "local_date": "2026-12-28",
        }, headers=self._auth_header(token))
        run_id = resp.json()["id"]
        self.client.post(f"/api/v2/runs/{run_id}/transition", json={
            "to_state": "RESEARCHING",
        }, headers=self._auth_header(token))
        return run_id

    def test_events_list(self):
        token = self._login()
        run_id = self._create_and_transition(token)
        resp = self.client.get(f"/api/v2/runs/{run_id}/events", headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        events = resp.json()
        self.assertGreater(len(events), 0)
        self.assertEqual(events[0]["event_type"], "state_changed")


class TestPilotLogin(TestApiV2):
    def test_pilot_owner_login(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "owner",
            "password": "owner",
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["role"], "OWNER")
        self.assertEqual(data["tenant_id"], "pilot-tenant")

    def test_pilot_editor_login(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "editor",
            "password": "editor",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["role"], "EDITOR")

    def test_pilot_bad_password(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "owner",
            "password": "wrong",
        })
        self.assertEqual(resp.status_code, 401)

    def test_pilot_unknown_user(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "hacker",
            "password": "hacker",
        })
        self.assertEqual(resp.status_code, 401)


class TestRunWithTitle(TestApiV2):
    def test_create_with_title(self):
        token = self._login()
        resp = self.client.post("/api/v2/runs", json={
            "title": "THE LAST STALLION",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)

    def test_list_has_title(self):
        token = self._login()
        self.client.post("/api/v2/runs", json={
            "title": "My Video",
            "channel_id": "ch-t",
        }, headers=self._auth_header(token))
        resp = self.client.get("/api/v2/runs", headers=self._auth_header(token))
        runs = resp.json()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["title"], "My Video")


class TestPermissions(TestApiV2):
    def test_compliance_cannot_create_run(self):
        token = self._login(role="COMPLIANCE")
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-1",
            "local_date": "2026-12-29",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 403)

    def test_compliance_cannot_transition(self):
        owner_token = self._login(user_id="owner-perm", tenant_id="t-perm")
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-1",
            "local_date": "2026-12-30",
        }, headers=self._auth_header(owner_token))
        run_id = resp.json()["id"]

        comp_token = self._login(user_id="comp-1", tenant_id="t-perm", role="COMPLIANCE")
        resp = self.client.post(f"/api/v2/runs/{run_id}/transition", json={
            "to_state": "RESEARCHING",
        }, headers=self._auth_header(comp_token))
        self.assertEqual(resp.status_code, 403)


class TestApprovalWorkflow(TestApiV2):
    def test_request_and_approve(self):
        token = self._login()
        resp = self.client.post("/api/v2/approvals/request", json={
            "target": "TOPIC",
            "target_id": "topic-1",
            "content_hash": "h" * 64,
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        approval_id = resp.json()["approval_id"]

        resp = self.client.post(f"/api/v2/approvals/{approval_id}/approve",
                                json={}, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "APPROVED")

    def test_reject_needs_reason(self):
        token = self._login()
        resp = self.client.post("/api/v2/approvals/request", json={
            "target": "SCRIPT",
            "target_id": "script-1",
            "content_hash": "x" * 64,
        }, headers=self._auth_header(token))
        approval_id = resp.json()["approval_id"]

        resp = self.client.post(f"/api/v2/approvals/{approval_id}/reject",
                                json={}, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 400)

    def test_pending_list(self):
        token = self._login()
        self.client.post("/api/v2/approvals/request", json={
            "target": "TOPIC",
            "target_id": "run-1",
            "content_hash": "a" * 64,
        }, headers=self._auth_header(token))

        resp = self.client.get("/api/v2/approvals/run-1/pending",
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.json()), 1)


class TestJobsApi(TestApiV2):
    def test_submit_and_summary(self):
        token = self._login()
        resp = self.client.post("/api/v2/jobs/submit", json={
            "run_id": "run-1",
            "job_type": "TTS",
            "provider_id": "edge-tts",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("job_id", resp.json())

        resp = self.client.get("/api/v2/jobs/summary",
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["total"], 1)


class TestPolicyApi(TestApiV2):
    def test_list_policies(self):
        token = self._login()
        resp = self.client.get("/api/v2/policy",
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertGreater(len(resp.json()), 0)

    def test_policy_health(self):
        token = self._login()
        resp = self.client.get("/api/v2/policy/health",
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("has_critical_stale", data)
        self.assertIn("total_rules", data)


class TestEditorialApi(TestApiV2):
    def test_score(self):
        token = self._login()
        resp = self.client.get("/api/v2/editorial/score",
                               params={"title": "THE LAST STALLION"},
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("overall", data)
        self.assertIn("disclaimer", data)


class TestContinuityApi(TestApiV2):
    def test_check_pass(self):
        token = self._login()
        resp = self.client.post("/api/v2/continuity/check", json={
            "run_id": "run-1",
            "clips": [
                {"clip_id": "c1", "scene_index": 0, "location": "prairie", "time_of_day": "dawn"},
                {"clip_id": "c2", "scene_index": 1, "location": "prairie", "time_of_day": "morning"},
            ],
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["failures"], 0)

    def test_check_failure(self):
        token = self._login()
        resp = self.client.post("/api/v2/continuity/check", json={
            "run_id": "run-bad",
            "clips": [
                {"clip_id": "c1", "scene_index": 0, "location": "prairie",
                 "time_of_day": "sunset", "characters_present": ["Nox"]},
                {"clip_id": "c2", "scene_index": 1, "location": "prairie",
                 "time_of_day": "dawn", "characters_present": []},
            ],
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["overall"], "FAIL")
        self.assertGreater(data["failures"], 0)


class TestRegenApi(TestApiV2):
    def test_register_and_summary(self):
        token = self._login()
        resp = self.client.post("/api/v2/regen/register", json={
            "scene_id": "api-s1",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get("/api/v2/regen/summary", headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreater(data["total_scenes"], 0)

    def test_invalidate(self):
        token = self._login()
        self.client.post("/api/v2/regen/register", json={"scene_id": "api-s2"}, headers=self._auth_header(token))
        resp = self.client.post("/api/v2/regen/invalidate", json={
            "scene_id": "api-s2", "reason": "re-shot",
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("api-s2", data["invalidated"])


class TestTimelineApi(TestApiV2):
    def test_build_timeline(self):
        token = self._login()
        resp = self.client.post("/api/v2/timeline/build", json={
            "clips": [
                {"id": "c1", "duration_s": 10, "type": "video"},
                {"id": "c2", "duration_s": 10, "type": "video"},
            ],
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total_duration_s"], 20.0)
        self.assertEqual(len(data["entries"]), 2)


class TestPipelineApi(TestApiV2):
    def test_create_and_progress(self):
        token = self._login()
        h = self._auth_header(token)
        resp = self.client.post("/api/v2/pipeline/create",
                                json={"channel_id": "ch-1", "topic": "Stallion"}, headers=h)
        self.assertEqual(resp.status_code, 200)
        run_id = resp.json()["run_id"]
        resp = self.client.post(f"/api/v2/pipeline/{run_id}/start",
                                json={"stage": "TOPIC"}, headers=h)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.post(f"/api/v2/pipeline/{run_id}/complete",
                                json={"stage": "TOPIC"}, headers=h)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get(f"/api/v2/pipeline/{run_id}/progress", headers=h)
        self.assertEqual(resp.status_code, 200)
        self.assertGreater(resp.json()["pct"], 0)

    def test_list_pipeline_runs(self):
        token = self._login()
        h = self._auth_header(token)
        self.client.post("/api/v2/pipeline/create",
                         json={"channel_id": "ch-1"}, headers=h)
        resp = self.client.get("/api/v2/pipeline/runs", headers=h)
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.json()["runs"]), 1)


class TestNotificationsApi(TestApiV2):
    def test_send_and_unread(self):
        token = self._login()
        h = self._auth_header(token)
        resp = self.client.post("/api/v2/notifications/send", json={
            "type": "APPROVAL_NEEDED", "title": "Approve topic"
        }, headers=h)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get("/api/v2/notifications/unread", headers=h)
        self.assertGreaterEqual(len(resp.json()["notifications"]), 1)

    def test_mark_read(self):
        token = self._login()
        h = self._auth_header(token)
        resp = self.client.post("/api/v2/notifications/send", json={
            "type": "STAGE_COMPLETED", "title": "Done"
        }, headers=h)
        nid = resp.json()["id"]
        resp = self.client.post(f"/api/v2/notifications/{nid}/read", headers=h)
        self.assertEqual(resp.status_code, 200)

    def test_summary(self):
        token = self._login()
        resp = self.client.get("/api/v2/notifications/summary",
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("total", resp.json())


class TestAuditApi(TestApiV2):
    def test_log_and_list(self):
        token = self._login()
        h = self._auth_header(token)
        resp = self.client.post("/api/v2/audit/log", json={
            "action": "test_action", "resource_type": "test", "resource_id": "r1"
        }, headers=h)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get("/api/v2/audit/entries?resource_id=r1", headers=h)
        self.assertGreaterEqual(len(resp.json()["entries"]), 1)

    def test_verify_chain(self):
        token = self._login()
        resp = self.client.get("/api/v2/audit/verify",
                               headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["chain_valid"])


class TestChannelsApi(TestApiV2):
    def test_register_and_list(self):
        token = self._login()
        h = self._auth_header(token)
        resp = self.client.post("/api/v2/channels/register", json={
            "channel_id": "ch-stallion", "name": "Stallion Channel"
        }, headers=h)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get("/api/v2/channels", headers=h)
        ids = [c["id"] for c in resp.json()["channels"]]
        self.assertIn("ch-stallion", ids)

    def test_get_channel(self):
        token = self._login()
        h = self._auth_header(token)
        self.client.post("/api/v2/channels/register", json={
            "channel_id": "ch-t", "name": "T"
        }, headers=h)
        resp = self.client.get("/api/v2/channels/ch-t", headers=h)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["name"], "T")

    def test_disable(self):
        token = self._login()
        h = self._auth_header(token)
        self.client.post("/api/v2/channels/register", json={
            "channel_id": "ch-d", "name": "D"
        }, headers=h)
        resp = self.client.post("/api/v2/channels/ch-d/disable", headers=h)
        self.assertEqual(resp.json()["enabled"], False)


class TestNarrationApi(TestApiV2):
    def test_plan(self):
        token = self._login()
        resp = self.client.post("/api/v2/narration/plan", json={
            "run_id": "r1",
            "clips": [{"clip_id": "c1", "dialogue_lines": [
                {"speaker_tag": "@narrator", "text": "Hello", "start_ms": 0, "end_ms": 2000}
            ]}],
            "voice_map": {"@narrator": "en-US-GuyNeural"},
        }, headers=self._auth_header(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["segments"], 1)


if __name__ == "__main__":
    unittest.main()
