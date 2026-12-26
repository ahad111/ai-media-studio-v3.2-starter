"""Authentication and RBAC — single-owner pilot, production-ready structure.

Roles: OWNER, EDITOR, COMPLIANCE, OPERATOR, ARCHITECT.
In pilot mode, only OWNER role exists with all permissions.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any


class Role(str, Enum):
    OWNER = "OWNER"
    EDITOR = "EDITOR"
    COMPLIANCE = "COMPLIANCE"
    OPERATOR = "OPERATOR"
    ARCHITECT = "ARCHITECT"


class Permission(str, Enum):
    RUN_CREATE = "run:create"
    RUN_READ = "run:read"
    RUN_TRANSITION = "run:transition"
    APPROVE_TOPIC = "approve:topic"
    APPROVE_SCRIPT = "approve:script"
    APPROVE_RELEASE = "approve:release"
    APPROVE_BUDGET = "approve:budget"
    PROVIDER_MANAGE = "provider:manage"
    ANALYTICS_READ = "analytics:read"
    SETTINGS_WRITE = "settings:write"
    PUBLISH = "publish"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    Role.EDITOR: frozenset({
        Permission.RUN_CREATE,
        Permission.RUN_READ,
        Permission.RUN_TRANSITION,
    }),
    Role.COMPLIANCE: frozenset({
        Permission.RUN_READ,
        Permission.APPROVE_TOPIC,
        Permission.APPROVE_SCRIPT,
        Permission.APPROVE_RELEASE,
    }),
    Role.OPERATOR: frozenset({
        Permission.RUN_READ,
        Permission.RUN_TRANSITION,
        Permission.PROVIDER_MANAGE,
        Permission.ANALYTICS_READ,
    }),
    Role.ARCHITECT: frozenset({
        Permission.RUN_READ,
        Permission.SETTINGS_WRITE,
        Permission.PROVIDER_MANAGE,
    }),
}


@dataclass(frozen=True)
class Identity:
    user_id: str
    tenant_id: str
    role: Role

    def has_permission(self, permission: Permission) -> bool:
        return permission in ROLE_PERMISSIONS.get(self.role, frozenset())

    def require_permission(self, permission: Permission) -> None:
        if not self.has_permission(permission):
            raise PermissionError(
                f"Role {self.role.value} lacks permission {permission.value}"
            )


@dataclass(frozen=True)
class SessionToken:
    token: str
    user_id: str
    tenant_id: str
    role: Role
    created_at: float
    expires_at: float

    @property
    def is_expired(self) -> bool:
        return time.time() > self.expires_at


class AuthStore:
    """In-memory session store for pilot mode. Production would use Redis/DB."""

    def __init__(self, session_ttl_seconds: int = 86400):
        self._sessions: dict[str, SessionToken] = {}
        self._ttl = session_ttl_seconds

    def create_session(
        self,
        user_id: str,
        tenant_id: str,
        role: Role = Role.OWNER,
    ) -> SessionToken:
        token = secrets.token_urlsafe(32)
        now = time.time()
        session = SessionToken(
            token=token,
            user_id=user_id,
            tenant_id=tenant_id,
            role=role,
            created_at=now,
            expires_at=now + self._ttl,
        )
        self._sessions[token] = session
        return session

    def validate(self, token: str) -> Identity | None:
        session = self._sessions.get(token)
        if session is None:
            return None
        if session.is_expired:
            del self._sessions[token]
            return None
        return Identity(
            user_id=session.user_id,
            tenant_id=session.tenant_id,
            role=session.role,
        )

    def revoke(self, token: str) -> bool:
        return self._sessions.pop(token, None) is not None

    def revoke_all(self, user_id: str) -> int:
        to_remove = [
            t for t, s in self._sessions.items()
            if s.user_id == user_id
        ]
        for t in to_remove:
            del self._sessions[t]
        return len(to_remove)
