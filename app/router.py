"""router.py - final PASS / ESCALATE decision, customer message and escalation queue."""
import json
from datetime import datetime
from pathlib import Path

from app.agents.fairness import LOW_CONFIDENCE
from app.knowledge import escalation_draft
from app.state import Decision, SessionState

ROOT = Path(__file__).resolve().parent.parent
ESCALATION_FILE = ROOT / "data" / "escalations.jsonl"

DISCLAIMER = "This is general guidance, not personal financial advice."
ESCALATE_MESSAGE = ("Thank you for your question. It needs a closer look, so we have passed it "
                    "to a human colleague who can help you properly.")


def queue_for_human(state: SessionState) -> None:
    """Write one line per escalated case. This is the human-in-the-loop queue."""
    ESCALATION_FILE.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "question": state.question,                      # already masked by guardrails
        "reason": state.reason,
        "intent": state.intent.category if state.intent else None,
        "flags": state.compliance_flags,
        "trace": [f"{t.agent}: {t.note}" for t in state.trace],
        "draft_email": escalation_draft(state),
    }
    with ESCALATION_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def decide(state: SessionState) -> SessionState:
    if state.intent and state.intent.needs_human:
        reason = f"intent: {state.intent.category} (risk {state.intent.risk.value})"
    elif not state.evidence:
        reason = "no evidence in the knowledge base"
    elif state.compliance_flags:
        reason = "checks failed: " + "; ".join(state.compliance_flags)
    elif state.confidence < LOW_CONFIDENCE:
        reason = f"low confidence ({state.confidence})"
    else:
        reason = None

    if reason:
        state.decision, state.reason = Decision.ESCALATE, reason
        state.final_answer = ESCALATE_MESSAGE
        queue_for_human(state)
    else:
        state.decision, state.reason = Decision.PASS, "all checks passed"
        state.final_answer = f"{state.draft}\n\n{DISCLAIMER}"
    state.log("router", f"{state.decision.value}: {state.reason}")
    return state
