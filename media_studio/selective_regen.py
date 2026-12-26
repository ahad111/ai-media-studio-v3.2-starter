"""Selective regeneration — replace individual scenes without full re-render.

Tracks dependency graph between scenes and assets.
Invalidates downstream artifacts when a scene changes.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class SceneAsset:
    scene_id: str
    asset_type: str
    asset_path: str
    content_hash: str
    approved: bool = False
    approval_id: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class DependencyNode:
    scene_id: str
    depends_on: list[str] = field(default_factory=list)
    assets: dict[str, SceneAsset] = field(default_factory=dict)
    invalidated: bool = False
    invalidation_reason: str = ""


class RegenerationTracker:
    def __init__(self):
        self._nodes: dict[str, DependencyNode] = {}

    def register_scene(self, scene_id: str, depends_on: list[str] | None = None) -> DependencyNode:
        node = DependencyNode(scene_id=scene_id, depends_on=depends_on or [])
        self._nodes[scene_id] = node
        return node

    def add_asset(self, scene_id: str, asset: SceneAsset) -> None:
        node = self._nodes.get(scene_id)
        if not node:
            raise ValueError(f"Scene {scene_id} not registered")
        node.assets[asset.asset_type] = asset

    def invalidate(self, scene_id: str, reason: str) -> list[str]:
        node = self._nodes.get(scene_id)
        if not node:
            raise ValueError(f"Scene {scene_id} not registered")

        invalidated = []
        self._invalidate_recursive(scene_id, reason, invalidated, set())
        return invalidated

    def _invalidate_recursive(
        self, scene_id: str, reason: str,
        result: list[str], visited: set[str],
    ) -> None:
        if scene_id in visited:
            return
        visited.add(scene_id)

        node = self._nodes.get(scene_id)
        if not node:
            return

        node.invalidated = True
        node.invalidation_reason = reason
        for asset in node.assets.values():
            asset.approved = False
            asset.approval_id = ""
        result.append(scene_id)

        for other_id, other_node in self._nodes.items():
            if scene_id in other_node.depends_on:
                self._invalidate_recursive(other_id, f"dependency {scene_id} changed", result, visited)

    def regeneration_plan(self) -> list[str]:
        return [
            sid for sid, node in self._nodes.items()
            if node.invalidated
        ]

    def mark_regenerated(self, scene_id: str) -> None:
        node = self._nodes.get(scene_id)
        if not node:
            raise ValueError(f"Scene {scene_id} not registered")
        node.invalidated = False
        node.invalidation_reason = ""

    def get_scene(self, scene_id: str) -> DependencyNode | None:
        return self._nodes.get(scene_id)

    def all_approved(self) -> bool:
        return all(
            all(a.approved for a in node.assets.values())
            for node in self._nodes.values()
            if node.assets
        )

    def unapproved_scenes(self) -> list[str]:
        return [
            sid for sid, node in self._nodes.items()
            if node.assets and not all(a.approved for a in node.assets.values())
        ]

    def summary(self) -> dict[str, Any]:
        total = len(self._nodes)
        invalidated = sum(1 for n in self._nodes.values() if n.invalidated)
        approved = sum(
            1 for n in self._nodes.values()
            if n.assets and all(a.approved for a in n.assets.values())
        )
        return {
            "total_scenes": total,
            "invalidated": invalidated,
            "fully_approved": approved,
            "needs_regen": self.regeneration_plan(),
        }
