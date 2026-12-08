"""graph.py - the same flow as pipeline.py, drawn as a LangGraph graph."""
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.compliance import run_compliance
from app.agents.fairness import run_fairness
from app.agents.guidance import run_guidance
from app.agents.intent import run_intent
from app.knowledge import run_knowledge as run_rag
from app.config import settings
from app.guardrails import check_input
from app.pipeline import blocked_state, clarify_state
from app.router import decide
from app.state import SessionState


class GraphState(TypedDict, total=False):
    question: str
    s: SessionState                 # the session file travels inside the graph state
    feedback: Optional[list]        # Compliance's complaints for the retry


# ---------- nodes: each one does one job and returns what it changed ----------
def n_guard(g):
    guard = check_input(g["question"])
    if not guard.allowed:
        return {"s": blocked_state(guard)}
    s = SessionState(question=guard.clean_text)
    if guard.reasons:
        s.log("guardrails", "; ".join(guard.reasons))
    return {"s": s}


def n_intent(g):
    run_intent(g["s"])
    return {"s": g["s"]}


def n_clarify(g):
    clarify_state(g["s"])
    return {"s": g["s"]}


def n_rag(g):
    run_rag(g["s"])
    return {"s": g["s"]}


def n_guidance(g):
    run_guidance(g["s"], g.get("feedback"))
    return {"s": g["s"]}


def n_compliance(g):
    s = g["s"]
    flags = run_compliance(s)
    if flags and s.retries < settings.max_compliance_retries:
        s.retries += 1
        return {"s": s, "feedback": flags}        # send back to Guidance
    return {"s": s, "feedback": None}


def n_fairness(g):
    run_fairness(g["s"])
    return {"s": g["s"]}


def n_router(g):
    decide(g["s"])
    return {"s": g["s"]}


# ---------- routing functions: the arrows that depend on a decision ----------
def after_guard(g):
    return "end" if g["s"].decision is not None else "intent"


def after_intent(g):
    intent = g["s"].intent
    if intent.needs_human:
        return "router"
    if intent.category == "unclear":
        return "clarify"
    return "rag"


def after_rag(g):
    return "guidance" if g["s"].evidence else "router"


def after_compliance(g):
    if g.get("feedback"):
        return "guidance"                          # the retry loop
    return "router" if g["s"].compliance_flags else "fairness"


def build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("guard", n_guard)
    graph.add_node("intent", n_intent)
    graph.add_node("clarify", n_clarify)
    graph.add_node("rag", n_rag)
    graph.add_node("guidance", n_guidance)
    graph.add_node("compliance", n_compliance)
    graph.add_node("fairness", n_fairness)
    graph.add_node("router", n_router)

    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", after_guard, {"intent": "intent", "end": END})
    graph.add_conditional_edges("intent", after_intent,
                                {"router": "router", "clarify": "clarify", "rag": "rag"})
    graph.add_edge("clarify", END)
    graph.add_conditional_edges("rag", after_rag, {"guidance": "guidance", "router": "router"})
    graph.add_edge("guidance", "compliance")
    graph.add_conditional_edges("compliance", after_compliance,
                                {"guidance": "guidance", "router": "router", "fairness": "fairness"})
    graph.add_edge("fairness", "router")
    graph.add_edge("router", END)
    return graph.compile()


_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def run_graph(question: str) -> SessionState:
    return get_graph().invoke({"question": question})["s"]


if __name__ == "__main__":
    import app.observability as obs
    import app.pipeline as pipe
    import app.router as router
    from app.selftest_data import SCENARIOS

    obs.LOG_FILE = obs.ROOT / "data" / "logs" / "graph_selftest.jsonl"
    router.ESCALATION_FILE = obs.ROOT / "data" / "escalations_selftest.jsonl"
    obs.LOG_FILE.unlink(missing_ok=True)

    same = 0
    print(f"{'#':>2}  {'Graph':8} {'Pipeline':8} Same  Question")
    for i, (q, _expected) in enumerate(SCENARIOS, start=1):
        g, p = run_graph(q), pipe.run_pipeline(q)
        same += g.decision == p.decision
        print(f"{i:>2}  {g.decision.value:8} {p.decision.value:8} {'yes ' if g.decision == p.decision else 'NO  '}  {q[:55]}")
    print(f"\nGraph and plain pipeline agree on {same} of {len(SCENARIOS)} scenarios")

    try:
        print("\nGraph drawing (paste into https://mermaid.live to see it):\n")
        print(get_graph().get_graph().draw_mermaid())
    except Exception as e:
        print("\n(Drawing not available:", type(e).__name__, ")")
