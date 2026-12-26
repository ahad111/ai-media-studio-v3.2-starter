"""Policy registry — tracks YouTube and platform compliance rules.

Loads policies from JSON config, tracks source hash and freshness,
detects stale/changed policies that affect production decisions.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PolicyRule:
    id: str
    category: str
    title: str
    description: str
    source_url: str
    source_hash: str
    effective_date: str
    checked_at: str
    severity: str  # CRITICAL, WARNING, INFO


@dataclass
class PolicyRegistry:
    rules: dict[str, PolicyRule] = field(default_factory=dict)
    version: str = "1.0"
    last_checked: str | None = None
    stale_threshold_days: int = 30

    @classmethod
    def from_json(cls, path: Path) -> PolicyRegistry:
        data = json.loads(path.read_text(encoding="utf-8"))
        registry = cls(version=data.get("version", "1.0"))
        for r in data.get("rules", []):
            rule = PolicyRule(
                id=r["id"],
                category=r["category"],
                title=r["title"],
                description=r["description"],
                source_url=r.get("source_url", ""),
                source_hash=r.get("source_hash", ""),
                effective_date=r.get("effective_date", ""),
                checked_at=r.get("checked_at", ""),
                severity=r.get("severity", "WARNING"),
            )
            registry.rules[rule.id] = rule
        registry.last_checked = data.get("last_checked")
        return registry

    def to_json(self) -> dict:
        return {
            "version": self.version,
            "last_checked": self.last_checked,
            "rules": [
                {
                    "id": r.id,
                    "category": r.category,
                    "title": r.title,
                    "description": r.description,
                    "source_url": r.source_url,
                    "source_hash": r.source_hash,
                    "effective_date": r.effective_date,
                    "checked_at": r.checked_at,
                    "severity": r.severity,
                }
                for r in self.rules.values()
            ],
        }

    def check_freshness(self) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        threshold = now - timedelta(days=self.stale_threshold_days)
        stale = []
        for rule in self.rules.values():
            if not rule.checked_at:
                stale.append({
                    "rule_id": rule.id,
                    "reason": "NEVER_CHECKED",
                    "severity": rule.severity,
                })
                continue
            try:
                checked = datetime.fromisoformat(rule.checked_at)
                if checked.tzinfo is None:
                    checked = checked.replace(tzinfo=timezone.utc)
                if checked < threshold:
                    days_stale = (now - checked).days
                    stale.append({
                        "rule_id": rule.id,
                        "reason": "STALE",
                        "days_since_check": days_stale,
                        "severity": rule.severity,
                    })
            except ValueError:
                stale.append({
                    "rule_id": rule.id,
                    "reason": "INVALID_DATE",
                    "severity": rule.severity,
                })
        return stale

    def check_impact(self, affected_categories: list[str]) -> list[PolicyRule]:
        return [
            r for r in self.rules.values()
            if r.category in affected_categories
        ]

    def has_critical_stale(self) -> bool:
        stale = self.check_freshness()
        return any(s["severity"] == "CRITICAL" for s in stale)

    def by_category(self, category: str) -> list[PolicyRule]:
        return [r for r in self.rules.values() if r.category == category]

    def get_rule(self, rule_id: str) -> PolicyRule | None:
        return self.rules.get(rule_id)


DEFAULT_POLICIES = [
    {
        "id": "YT-001",
        "category": "disclosure",
        "title": "AI-Generated Content Disclosure",
        "description": "Videos must disclose AI-generated or synthetic content using YouTube's built-in label.",
        "source_url": "https://support.google.com/youtube/answer/14233802",
        "severity": "CRITICAL",
    },
    {
        "id": "YT-002",
        "category": "content",
        "title": "Community Guidelines Compliance",
        "description": "All content must comply with YouTube Community Guidelines.",
        "source_url": "https://www.youtube.com/howyoutubeworks/policies/community-guidelines/",
        "severity": "CRITICAL",
    },
    {
        "id": "YT-003",
        "category": "copyright",
        "title": "Copyright and Fair Use",
        "description": "Content must not infringe copyright. Use original or properly licensed material.",
        "source_url": "https://support.google.com/youtube/answer/2797466",
        "severity": "CRITICAL",
    },
    {
        "id": "YT-004",
        "category": "privacy",
        "title": "Privacy Rights",
        "description": "Do not share personal information without consent.",
        "source_url": "https://support.google.com/youtube/answer/2801895",
        "severity": "CRITICAL",
    },
    {
        "id": "YT-005",
        "category": "monetization",
        "title": "Advertiser-Friendly Content",
        "description": "Content seeking monetization must meet advertiser-friendly guidelines.",
        "source_url": "https://support.google.com/youtube/answer/6162278",
        "severity": "WARNING",
    },
    {
        "id": "AMS-001",
        "category": "budget",
        "title": "Budget Cap Enforcement",
        "description": "No paid API calls without explicit owner approval and budget reservation.",
        "source_url": "",
        "severity": "CRITICAL",
    },
    {
        "id": "AMS-002",
        "category": "release",
        "title": "Private-First Upload",
        "description": "All uploads must be private initially. Public release requires separate approval.",
        "source_url": "",
        "severity": "CRITICAL",
    },
    {
        "id": "AMS-003",
        "category": "authenticity",
        "title": "No Fabricated Content",
        "description": "No fabricated research, testimonials, engagement metrics, or human contributions.",
        "source_url": "",
        "severity": "CRITICAL",
    },
]


def create_default_registry() -> PolicyRegistry:
    now = datetime.now(timezone.utc).isoformat()
    registry = PolicyRegistry()
    for p in DEFAULT_POLICIES:
        source_hash = hashlib.sha256(p["description"].encode()).hexdigest()[:16]
        rule = PolicyRule(
            id=p["id"],
            category=p["category"],
            title=p["title"],
            description=p["description"],
            source_url=p.get("source_url", ""),
            source_hash=source_hash,
            effective_date=now,
            checked_at=now,
            severity=p["severity"],
        )
        registry.rules[rule.id] = rule
    registry.last_checked = now
    return registry
