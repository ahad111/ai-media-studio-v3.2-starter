"""Role registry: maps 45 canonical agent IDs into 12 pilot bundles.
Loads from production/config/pilot-role-bundles.json and production/agent-registry.json.
Provides lookup by agent ID, bundle name, phase, and skill.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AgentDef:
    id: str
    name: str
    phase: str
    skills: tuple[str, ...]
    deployment: str
    permissions: str
    bundle: str


@dataclass
class RoleRegistry:
    agents: dict[str, AgentDef] = field(default_factory=dict)
    bundles: dict[str, tuple[str, ...]] = field(default_factory=dict)
    _phase_index: dict[str, list[str]] = field(default_factory=dict)
    _skill_index: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls, root: Path | None = None) -> RoleRegistry:
        root = root or _ROOT
        with open(root / "production" / "agent-registry.json", encoding="utf-8") as f:
            raw_agents: list[dict[str, Any]] = json.load(f)
        with open(root / "production" / "config" / "pilot-role-bundles.json", encoding="utf-8") as f:
            raw_bundles = json.load(f)

        id_to_bundle: dict[str, str] = {}
        bundles: dict[str, tuple[str, ...]] = {}
        for b in raw_bundles["bundles"]:
            name = b["name"]
            ids = tuple(b["canonical_ids"])
            bundles[name] = ids
            for aid in ids:
                id_to_bundle[aid] = name

        agents: dict[str, AgentDef] = {}
        phase_index: dict[str, list[str]] = {}
        skill_index: dict[str, list[str]] = {}

        for a in raw_agents:
            aid = a["id"]
            bundle = id_to_bundle.get(aid, "unassigned")
            skills = tuple(a.get("skills", []))
            agent = AgentDef(
                id=aid,
                name=a["name"],
                phase=a.get("phase", ""),
                skills=skills,
                deployment=a.get("deployment", "runtime_role"),
                permissions=a.get("permissions", "propose_only"),
                bundle=bundle,
            )
            agents[aid] = agent

            for phase_part in agent.phase.split("–"):
                for p in phase_part.split(","):
                    p = p.strip()
                    if p:
                        phase_index.setdefault(p, []).append(aid)

            for skill in skills:
                skill_index.setdefault(skill, []).append(aid)

        reg = cls(agents=agents, bundles=bundles)
        reg._phase_index = phase_index
        reg._skill_index = skill_index
        return reg

    def get(self, agent_id: str) -> AgentDef:
        if agent_id not in self.agents:
            raise KeyError(f"Unknown agent: {agent_id}")
        return self.agents[agent_id]

    def bundle_agents(self, bundle_name: str) -> tuple[AgentDef, ...]:
        if bundle_name not in self.bundles:
            raise KeyError(f"Unknown bundle: {bundle_name}")
        return tuple(self.agents[aid] for aid in self.bundles[bundle_name] if aid in self.agents)

    def by_phase(self, phase: str) -> tuple[AgentDef, ...]:
        return tuple(self.agents[aid] for aid in self._phase_index.get(phase, []))

    def by_skill(self, skill: str) -> tuple[AgentDef, ...]:
        return tuple(self.agents[aid] for aid in self._skill_index.get(skill, []))

    @property
    def all_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self.agents.keys()))

    @property
    def bundle_names(self) -> tuple[str, ...]:
        return tuple(self.bundles.keys())

    def validate_canonical_count(self) -> bool:
        return len(self.agents) == 45
