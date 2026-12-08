"""pipeline.py - runs the five stages in order. Plain Python first; LangGraph wraps this later."""
from app.agents.compliance import run_compliance
from app.agents.fairness import run_fairness
from app.agents.guidance import run_guidance
from app.agents.intent import run_intent
from app.knowledge import run_knowledge as run_rag
from app.config import settings
from app.guardrails import check_input
from app.router import decide, queue_for_human, ESCALATE_MESSAGE
from app.state import Decision, SessionState

CLARIFY_MESSAGE = ("Could you tell me a little more about what you would like to know? "
                   "For example, a topic such as ISAs, pensions, risk or costs.")


def blocked_state(guard) -> SessionState:
    """Result for input the guardrails refused. The raw text is never stored."""
    state = SessionState(question="[blocked input]")
    state.log("guardrails", "blocked: " + "; ".join(guard.reasons))
    state.decision = Decision.ESCALATE
    state.reason = "blocked by input guardrail: " + "; ".join(guard.reasons)
    state.final_answer = ESCALATE_MESSAGE if "possible prompt injection" in guard.reasons \
        else "Sorry, I could not process that. Please rephrase your question."
    if "empty question" not in guard.reasons:
        queue_for_human(state)
    return state


def clarify_state(state: SessionState) -> SessionState:
    """Result for a question too vague to answer: ask the customer for more."""
    state.draft = CLARIFY_MESSAGE
    state.decision, state.reason = Decision.PASS, "clarification requested"
    state.final_answer = CLARIFY_MESSAGE
    state.log("router", "PASS: clarification requested")
    return state


def run_pipeline(question: str) -> SessionState:
    # 0. Guardrails (rules only)
    guard = check_input(question)
    if not guard.allowed:
        return blocked_state(guard)

    state = SessionState(question=guard.clean_text)
    if guard.reasons:
        state.log("guardrails", "; ".join(guard.reasons))

    # 1. Intent
    run_intent(state)
    if state.intent.needs_human:                 # risky: skip everything else, go to a human
        return decide(state)
    if state.intent.category == "unclear":       # too vague: ask the customer to clarify
        return clarify_state(state)

    # 2. RAG
    run_rag(state)
    if not state.evidence:
        return decide(state)

    # 3 + 4. Guidance with the capped Compliance retry loop
    feedback = None
    while True:
        run_guidance(state, feedback)
        flags = run_compliance(state)
        if not flags or state.retries >= settings.max_compliance_retries:
            break
        state.retries += 1
        feedback = flags

    # 5. Fairness (only worth running if Compliance is clean)
    if not state.compliance_flags:
        run_fairness(state)

    return decide(state)


if __name__ == "__main__":
    q = "What is a stocks and shares ISA?"
    s = run_pipeline(q)
    print("Question :", q)
    print("Decision :", s.decision.value, "|", s.reason)
    print("Answer   :\n" + (s.final_answer or ""))
    print("\nTrace:")
    for t in s.trace:
        print(f"  {t.agent:11} {t.note}")
