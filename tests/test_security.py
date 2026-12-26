"""Security tests — secret handling, tenant isolation, permission bypass, injection.

M09.2 — comprehensive security review test suite.
"""
import unittest
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from media_studio.db import Base, ProductionRun, create_tables
from media_studio.state_machine import transition, approve, TransitionError
from media_studio.auth import AuthStore, Role, Permission, Identity
from media_studio.api_v2 import app, _auth_store, configure_engine
from media_studio.policy import create_default_registry
from media_studio.seo import ReleaseManifest
from integrations.youtube_adapter import YouTubeAdapter, YouTubeConfig, UploadIntent


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


class TestSecretHandling(unittest.TestCase):
    """Verify no secrets leak through API responses or logs."""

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

    def test_token_not_in_error_responses(self):
        resp = self.client.get("/api/v2/runs", headers={
            "Authorization": "Bearer secret-token-value"
        })
        body = resp.text
        self.assertNotIn("secret-token-value", body)

    def test_login_response_has_token_only(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "owner", "password": "owner",
        })
        data = resp.json()
        self.assertNotIn("password", data)
        self.assertNotIn("secret", data)

    def test_health_no_secrets(self):
        resp = self.client.get("/health")
        data = resp.json()
        for key in data:
            self.assertNotIn("token", key.lower())
            self.assertNotIn("secret", key.lower())
            self.assertNotIn("password", key.lower())


class TestTenantIsolation(unittest.TestCase):
    """Verify cross-tenant data cannot be accessed."""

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

    def _login(self, user_id, tenant_id, role="OWNER"):
        resp = self.client.post("/api/v2/auth/login", json={
            "user_id": user_id, "tenant_id": tenant_id, "role": role,
        })
        return resp.json()["token"]

    def test_cannot_see_other_tenant_runs(self):
        t1 = self._login("user-1", "tenant-A")
        t2 = self._login("user-2", "tenant-B")

        self.client.post("/api/v2/runs", json={
            "channel_id": "ch-A", "local_date": "2026-12-26",
        }, headers={"Authorization": f"Bearer {t1}"})

        resp = self.client.get("/api/v2/runs", headers={"Authorization": f"Bearer {t2}"})
        self.assertEqual(len(resp.json()), 0)

    def test_cannot_transition_other_tenant_run(self):
        t1 = self._login("user-1", "tenant-A")
        t2 = self._login("user-2", "tenant-B")

        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-A", "local_date": "2026-12-26",
        }, headers={"Authorization": f"Bearer {t1}"})
        run_id = resp.json()["id"]

        resp = self.client.post(f"/api/v2/runs/{run_id}/transition", json={
            "to_state": "RESEARCHING",
        }, headers={"Authorization": f"Bearer {t2}"})
        self.assertEqual(resp.status_code, 404)

    def test_cannot_approve_other_tenant_run(self):
        t1 = self._login("user-1", "tenant-A")
        t2 = self._login("user-2", "tenant-B")

        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch-A", "local_date": "2026-12-26",
        }, headers={"Authorization": f"Bearer {t1}"})
        run_id = resp.json()["id"]

        resp = self.client.post(f"/api/v2/runs/{run_id}/approve", json={
            "scope": "release", "bound_hash": "h" * 64,
        }, headers={"Authorization": f"Bearer {t2}"})
        self.assertEqual(resp.status_code, 404)


class TestPermissionBypass(unittest.TestCase):
    """Verify RBAC cannot be bypassed."""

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

    def test_no_auth_header_rejected(self):
        resp = self.client.get("/api/v2/runs")
        self.assertEqual(resp.status_code, 401)

    def test_empty_bearer_rejected(self):
        resp = self.client.get("/api/v2/runs", headers={"Authorization": "Bearer "})
        self.assertEqual(resp.status_code, 401)

    def test_malformed_header_rejected(self):
        resp = self.client.get("/api/v2/runs", headers={"Authorization": "Token xyz"})
        self.assertEqual(resp.status_code, 401)

    def test_expired_token_rejected(self):
        import time
        store = AuthStore(session_ttl_seconds=0)
        session = store.create_session("u", "t", Role.OWNER)
        time.sleep(0.01)
        identity = store.validate(session.token)
        self.assertIsNone(identity)

    def test_compliance_cannot_create(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "compliance", "password": "compliance",
        })
        token = resp.json()["token"]
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "ch", "local_date": "2026-12-26",
        }, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(resp.status_code, 403)

    def test_role_escalation_blocked(self):
        identity = Identity(user_id="u", tenant_id="t", role=Role.EDITOR)
        self.assertFalse(identity.has_permission(Permission.PUBLISH))
        self.assertFalse(identity.has_permission(Permission.APPROVE_RELEASE))
        with self.assertRaises(PermissionError):
            identity.require_permission(Permission.PUBLISH)


class TestInputInjection(unittest.TestCase):
    """Verify SQL injection and XSS prevention."""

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

    def _login(self):
        resp = self.client.post("/api/v2/auth/login", json={
            "username": "owner", "password": "owner",
        })
        return resp.json()["token"]

    def test_sql_injection_in_run_id(self):
        token = self._login()
        resp = self.client.get(
            "/api/v2/runs/'; DROP TABLE production_runs; --",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertIn(resp.status_code, [404, 422])
        resp2 = self.client.get("/api/v2/runs", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(resp2.status_code, 200)

    def test_xss_in_channel_id(self):
        token = self._login()
        resp = self.client.post("/api/v2/runs", json={
            "channel_id": "<script>alert('xss')</script>",
            "local_date": "2026-12-26",
        }, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertNotIn("<script>", str(data.get("channel_id", "")))

    def test_long_input_handled(self):
        token = self._login()
        resp = self.client.post("/api/v2/runs", json={
            "title": "A" * 10000,
            "channel_id": "ch",
        }, headers={"Authorization": f"Bearer {token}"})
        self.assertIn(resp.status_code, [200, 422])


class TestYouTubeSafety(unittest.TestCase):
    """Verify YouTube safety constraints."""

    def test_disabled_by_default(self):
        adapter = YouTubeAdapter()
        self.assertFalse(adapter.enabled)

    def test_always_starts_private(self):
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h" * 64, manifest_hash="m" * 64,
        )
        self.assertEqual(intent.privacy_status, "private")

    def test_public_intent_rejected(self):
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h" * 64, manifest_hash="m" * 64,
            privacy_status="public",
        )
        errors = intent.validate()
        self.assertTrue(any("private" in e.lower() for e in errors))


class TestDisclosureEnforcement(unittest.TestCase):
    """Verify AI disclosure is always enabled."""

    def test_policy_requires_disclosure(self):
        registry = create_default_registry()
        rule = registry.get_rule("YT-001")
        self.assertIsNotNone(rule)
        self.assertEqual(rule.severity, "CRITICAL")

    def test_manifest_requires_disclosure(self):
        m = ReleaseManifest(
            selected_title="T", channel_id="c", content_hash="h",
            approved_by="o", disclosure_enabled=False,
        )
        errors = m.validate()
        self.assertTrue(any("disclosure" in e.lower() for e in errors))

    def test_upload_requires_disclosure(self):
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h" * 64, manifest_hash="m" * 64,
            disclosure_label=False,
        )
        errors = intent.validate()
        self.assertTrue(any("disclosure" in e.lower() for e in errors))


class TestNoFabrication(unittest.TestCase):
    """Verify no fabricated content passes through."""

    def test_no_fabricated_policy(self):
        registry = create_default_registry()
        rule = registry.get_rule("AMS-003")
        self.assertIsNotNone(rule)
        self.assertIn("fabricated", rule.description.lower())


class TestAuditSecurity(unittest.TestCase):
    """Audit log tamper resistance."""

    def test_chain_detects_tamper(self):
        from media_studio.audit_log import AuditLog
        log = AuditLog()
        log.append("owner", "create", "run", "r1")
        log.append("owner", "approve", "run", "r1")
        self.assertTrue(log.verify_chain())
        # Tamper with an entry
        log._entries[0] = log._entries[0].__class__(
            entry_id=log._entries[0].entry_id,
            timestamp=log._entries[0].timestamp,
            actor="hacker",
            action=log._entries[0].action,
            resource_type=log._entries[0].resource_type,
            resource_id=log._entries[0].resource_id,
            prev_hash=log._entries[0].prev_hash,
        )
        self.assertFalse(log.verify_chain())

    def test_audit_append_only(self):
        from media_studio.audit_log import AuditLog
        log = AuditLog()
        log.append("owner", "create", "run", "r1")
        initial_count = len(log._entries)
        log.append("owner", "update", "run", "r1")
        self.assertEqual(len(log._entries), initial_count + 1)


class TestNotificationSecurity(unittest.TestCase):
    """Notification service boundary checks."""

    def test_mark_nonexistent_raises(self):
        from media_studio.notifications import NotificationService
        svc = NotificationService()
        with self.assertRaises(KeyError):
            svc.mark_read("NOTIF-FAKE")

    def test_notification_isolation_by_run(self):
        from media_studio.notifications import NotificationService, NotificationType
        svc = NotificationService()
        svc.send(NotificationType.STAGE_COMPLETED.value, "A", run_id="r1")
        svc.send(NotificationType.STAGE_COMPLETED.value, "B", run_id="r2")
        self.assertEqual(len(svc.for_run("r1")), 1)
        self.assertEqual(len(svc.for_run("r2")), 1)


class TestPipelineApiSecurity(unittest.TestCase):
    """Pipeline API requires auth."""

    def setUp(self):
        from fastapi.testclient import TestClient
        from media_studio.api_v2 import app
        self.client = TestClient(app)

    def test_pipeline_no_auth(self):
        resp = self.client.post("/api/v2/pipeline/create",
                                json={"channel_id": "ch-1"})
        self.assertEqual(resp.status_code, 401)

    def test_notifications_no_auth(self):
        resp = self.client.get("/api/v2/notifications/unread")
        self.assertEqual(resp.status_code, 401)

    def test_audit_no_auth(self):
        resp = self.client.get("/api/v2/audit/verify")
        self.assertEqual(resp.status_code, 401)

    def test_channels_no_auth(self):
        resp = self.client.get("/api/v2/channels")
        self.assertEqual(resp.status_code, 401)

    def test_config_no_auth(self):
        resp = self.client.get("/api/v2/config")
        self.assertEqual(resp.status_code, 401)


class TestConfigSecurity(unittest.TestCase):
    """Configuration security constraints."""

    def test_free_only_blocks_youtube(self):
        from media_studio.config import AppConfig, ProviderConfig
        cfg = AppConfig(providers=ProviderConfig(youtube_enabled=True))
        errors = cfg.validate()
        self.assertTrue(any("YouTube" in e for e in errors))

    def test_config_frozen(self):
        from media_studio.config import AppConfig
        cfg = AppConfig()
        with self.assertRaises(AttributeError):
            cfg.host = "0.0.0.0"

    def test_budget_config_frozen(self):
        from media_studio.config import BudgetConfig
        cfg = BudgetConfig()
        with self.assertRaises(AttributeError):
            cfg.mode = "PAID"


if __name__ == "__main__":
    unittest.main()
