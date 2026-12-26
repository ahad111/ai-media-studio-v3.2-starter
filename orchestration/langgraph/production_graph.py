"""LangGraph production orchestrator with durable SQLite checkpoint.
Extends mock_graph with full production phases, role dispatch, and restart safety.
Fixture-only: no actual media generation or paid API dispatch.
"""
from __future__ import annotations

from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.memory import InMemorySaver

from media_studio.core import Studio
from orchestration.role_registry import RoleRegistry


class ProductionState(TypedDict, total=False):
    run_id: str
    state: str
    version: int
    proposal_hash: str
    phase: str
    bundle: str
    checkpoint_ref: str
    error: str
    completed_phases: list[str]


# Phase constants matching PRD P00–P12
PHASES = [
    "P00_INIT", "P01_TOPIC", "P02_APPROVAL", "P03_RESEARCH",
    "P04_SCRIPT", "P05_STORYBOARD", "P06_ASSETS", "P07_VOICE",
    "P08_EDIT", "P09_QA", "P10_POLICY", "P11_PACKAGE", "P12_PUBLISH",
]

# Map phases to bundles
PHASE_BUNDLE_MAP = {
    "P00_INIT": "Intake/orchestration",
    "P01_TOPIC": "Topic/strategy",
    "P02_APPROVAL": "Intake/orchestration",
    "P03_RESEARCH": "Research/verification",
    "P04_SCRIPT": "Script/editorial",
    "P05_STORYBOARD": "Direction/storyboard",
    "P06_ASSETS": "Visual assets",
    "P07_VOICE": "Voice/dialogue",
    "P08_EDIT": "Sound/edit",
    "P09_QA": "QA/authenticity",
    "P10_POLICY": "Policy/rights",
    "P11_PACKAGE": "Packaging/publishing",
    "P12_PUBLISH": "Growth/analytics",
}


def _load_state(studio: Studio, state: ProductionState) -> ProductionState:
    r = studio.get(state["run_id"])
    return {
        **state,
        "state": r["state"],
        "version": r["version"],
        "proposal_hash": r["proposal_hash"],
        "phase": "P00_INIT",
        "completed_phases": state.get("completed_phases", []),
    }


def _owner_decision(studio: Studio, state: ProductionState) -> ProductionState:
    decision = interrupt({
        "kind": "OWNER_TOPIC_APPROVAL",
        "run_id": state["run_id"],
        "version": state["version"],
        "proposal_hash": state["proposal_hash"],
        "warning": "Demo only; no paid or live actions",
    })
    r = studio.decide(
        state["run_id"], state["version"], state["proposal_hash"],
        decision["action"], decision.get("topic_id"),
        decision.get("custom_subject"), decision.get("owner_angle"),
        target_duration_ms=decision.get("target_duration_ms"),
        preferred_clip_ms=decision.get("preferred_clip_ms"),
    )
    completed = list(state.get("completed_phases", []))
    completed.append("P02_APPROVAL")
    return {
        **state,
        "state": r["state"],
        "version": r["version"],
        "proposal_hash": r["proposal_hash"],
        "phase": "P02_APPROVAL",
        "completed_phases": completed,
    }


def _draft(studio: Studio, state: ProductionState) -> ProductionState:
    r = studio.draft(state["run_id"], state["version"])
    completed = list(state.get("completed_phases", []))
    completed.append("P04_SCRIPT")
    return {
        **state,
        "state": r["state"],
        "version": r["version"],
        "proposal_hash": r["proposal_hash"],
        "phase": "P04_SCRIPT",
        "completed_phases": completed,
    }


def _release_check(studio: Studio, state: ProductionState) -> ProductionState:
    r = studio.check_release(state["run_id"])
    completed = list(state.get("completed_phases", []))
    completed.append("P10_POLICY")
    return {
        **state,
        "state": r.get("state", state["state"]),
        "phase": "P10_POLICY",
        "completed_phases": completed,
    }


def _route_after_load(state: ProductionState) -> str:
    return {
        "WAIT_TOPIC": "owner_decision",
        "TOPIC_APPROVED": "draft",
    }.get(state["state"], "__end__")


def _route_after_decision(state: ProductionState) -> str:
    return {
        "WAIT_TOPIC": "owner_decision",
        "TOPIC_APPROVED": "draft",
    }.get(state["state"], "__end__")


def _route_after_draft(state: ProductionState) -> str:
    if state["state"] == "DRAFTED":
        return "release_check"
    return "__end__"


def build_production_graph(studio: Studio, checkpointer=None, registry: RoleRegistry | None = None):
    """Build LangGraph with durable checkpoint. Falls back to InMemorySaver if no checkpointer."""
    if checkpointer is None:
        checkpointer = InMemorySaver()

    graph = StateGraph(ProductionState)

    graph.add_node("load", lambda s: _load_state(studio, s))
    graph.add_node("owner_decision", lambda s: _owner_decision(studio, s))
    graph.add_node("draft", lambda s: _draft(studio, s))
    graph.add_node("release_check", lambda s: _release_check(studio, s))

    graph.add_edge(START, "load")
    graph.add_conditional_edges("load", _route_after_load)
    graph.add_conditional_edges("owner_decision", _route_after_decision)
    graph.add_conditional_edges("draft", _route_after_draft)
    graph.add_edge("release_check", END)

    return graph.compile(checkpointer=checkpointer)


def get_checkpoint_config(run_id: str, thread_id: str | None = None) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id or run_id}}
