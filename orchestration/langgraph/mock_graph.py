"""Optional LangGraph example for a NEW mock database only; not executed in starter tests.
The durable domain workflow in media_studio.core is the tested implementation.
Before implementing production: verify docs, install resolved dependencies,
use durable Postgres checkpointer, versioned event outbox and authenticated approvals.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from media_studio.core import Studio

class GraphState(TypedDict, total=False):
    run_id: str
    state: str
    version: int
    proposal_hash: str

def build_graph(studio: Studio, checkpointer):
    def load(state):
        r = studio.get(state["run_id"])
        return {"state": r["state"], "version": r["version"], "proposal_hash": r["proposal_hash"]}

    def owner_decision(state):
        # This interrupt must come before side effects. For the example, resume with
        # explicit mock approval decision. Production resumes only after authenticated API.
        decision = interrupt({"kind":"MOCK_TOPIC_APPROVAL","run_id":state["run_id"],
            "version":state["version"],"proposal_hash":state["proposal_hash"],
            "warning":"Demo only; no paid or live actions"})
        r=studio.decide(state["run_id"],state["version"],state["proposal_hash"],
            decision["action"],decision.get("topic_id"),decision.get("custom_subject"),decision.get("owner_angle"),target_duration_ms=decision.get("target_duration_ms"),preferred_clip_ms=decision.get("preferred_clip_ms"))
        return {"state":r["state"],"version":r["version"],"proposal_hash":r["proposal_hash"]}

    def draft(state):
        r=studio.draft(state["run_id"],state["version"])
        return {"state":r["state"],"version":r["version"],"proposal_hash":r["proposal_hash"]}

    def route(state):
        return {"WAIT_TOPIC":"owner_decision","TOPIC_APPROVED":"draft"}.get(state["state"],END)

    graph=StateGraph(GraphState)
    graph.add_node("load",load)
    graph.add_node("owner_decision",owner_decision)
    graph.add_node("draft",draft)
    graph.add_edge(START,"load")
    graph.add_conditional_edges("load",route)
    graph.add_conditional_edges("owner_decision",route)
    graph.add_edge("draft",END)
    return graph.compile(checkpointer=checkpointer)
