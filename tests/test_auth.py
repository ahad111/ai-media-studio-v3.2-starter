"""Tests for authentication and RBAC."""
import time
import unittest

from media_studio.auth import (
    Role,
    Permission,
    Identity,
    SessionToken,
    AuthStore,
    ROLE_PERMISSIONS,
)


class TestRole(unittest.TestCase):
    def test_all_roles(self):
        self.assertEqual(len(Role), 5)
        self.assertIn(Role.OWNER, Role)
        self.assertIn(Role.EDITOR, Role)

    def test_role_values(self):
        self.assertEqual(Role.OWNER.value, "OWNER")


class TestPermission(unittest.TestCase):
    def test_all_permissions(self):
        self.assertGreaterEqual(len(Permission), 10)

    def test_publish_permission(self):
        self.assertIn(Permission.PUBLISH, Permission)


class TestRolePermissions(unittest.TestCase):
    def test_owner_has_all(self):
        perms = ROLE_PERMISSIONS[Role.OWNER]
        for p in Permission:
            self.assertIn(p, perms, f"Owner missing {p.value}")

    def test_editor_limited(self):
        perms = ROLE_PERMISSIONS[Role.EDITOR]
        self.assertIn(Permission.RUN_CREATE, perms)
        self.assertNotIn(Permission.PUBLISH, perms)
        self.assertNotIn(Permission.APPROVE_RELEASE, perms)

    def test_compliance_limited(self):
        perms = ROLE_PERMISSIONS[Role.COMPLIANCE]
        self.assertIn(Permission.APPROVE_RELEASE, perms)
        self.assertNotIn(Permission.PUBLISH, perms)
        self.assertNotIn(Permission.RUN_CREATE, perms)

    def test_no_role_can_publish_except_owner(self):
        for role in Role:
            if role == Role.OWNER:
                continue
            self.assertNotIn(
                Permission.PUBLISH, ROLE_PERMISSIONS[role],
                f"{role.value} should not have PUBLISH",
            )


class TestIdentity(unittest.TestCase):
    def test_owner_has_permission(self):
        ident = Identity(user_id="u1", tenant_id="t1", role=Role.OWNER)
        self.assertTrue(ident.has_permission(Permission.PUBLISH))
        self.assertTrue(ident.has_permission(Permission.RUN_CREATE))

    def test_editor_lacks_publish(self):
        ident = Identity(user_id="u1", tenant_id="t1", role=Role.EDITOR)
        self.assertFalse(ident.has_permission(Permission.PUBLISH))

    def test_require_permission_raises(self):
        ident = Identity(user_id="u1", tenant_id="t1", role=Role.EDITOR)
        with self.assertRaises(PermissionError):
            ident.require_permission(Permission.PUBLISH)

    def test_require_permission_passes(self):
        ident = Identity(user_id="u1", tenant_id="t1", role=Role.OWNER)
        ident.require_permission(Permission.PUBLISH)

    def test_frozen(self):
        ident = Identity(user_id="u1", tenant_id="t1", role=Role.OWNER)
        with self.assertRaises(AttributeError):
            ident.user_id = "u2"


class TestAuthStore(unittest.TestCase):
    def setUp(self):
        self.store = AuthStore(session_ttl_seconds=3600)

    def test_create_session(self):
        session = self.store.create_session("user-1", "tenant-1")
        self.assertIsNotNone(session.token)
        self.assertEqual(session.user_id, "user-1")
        self.assertEqual(session.role, Role.OWNER)

    def test_validate_valid(self):
        session = self.store.create_session("user-1", "tenant-1")
        identity = self.store.validate(session.token)
        self.assertIsNotNone(identity)
        self.assertEqual(identity.user_id, "user-1")
        self.assertEqual(identity.tenant_id, "tenant-1")

    def test_validate_invalid_token(self):
        self.assertIsNone(self.store.validate("bad-token"))

    def test_validate_expired(self):
        store = AuthStore(session_ttl_seconds=0)
        session = store.create_session("user-1", "tenant-1")
        time.sleep(0.01)
        self.assertIsNone(store.validate(session.token))

    def test_revoke(self):
        session = self.store.create_session("user-1", "tenant-1")
        self.assertTrue(self.store.revoke(session.token))
        self.assertIsNone(self.store.validate(session.token))

    def test_revoke_nonexistent(self):
        self.assertFalse(self.store.revoke("bad-token"))

    def test_revoke_all(self):
        s1 = self.store.create_session("user-1", "tenant-1")
        s2 = self.store.create_session("user-1", "tenant-1")
        s3 = self.store.create_session("user-2", "tenant-1")
        count = self.store.revoke_all("user-1")
        self.assertEqual(count, 2)
        self.assertIsNone(self.store.validate(s1.token))
        self.assertIsNone(self.store.validate(s2.token))
        self.assertIsNotNone(self.store.validate(s3.token))

    def test_custom_role(self):
        session = self.store.create_session("user-1", "tenant-1", role=Role.EDITOR)
        identity = self.store.validate(session.token)
        self.assertEqual(identity.role, Role.EDITOR)
        self.assertFalse(identity.has_permission(Permission.PUBLISH))

    def test_session_token_frozen(self):
        session = self.store.create_session("user-1", "tenant-1")
        with self.assertRaises(AttributeError):
            session.token = "hack"


if __name__ == "__main__":
    unittest.main()
