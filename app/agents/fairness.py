"""fairness.py - Agent 5: bias check, explanation check and a confidence score. No LLM call."""
import re

from app.agents.compliance import split_body
from app.state import SessionState

BIAS_PATTERNS = [
    r"\b(too old|too young|at your age|for your age)\b",
    r"\b(women|men|girls|boys) (are|tend|usually|always)\b",
    r"\bpeople like you\b",
    r"\byour (gender|race|religion|nationality)\b",
]
FULL_CONFIDENCE_AT = 0.45   # a retrieval score at or above this counts as full confidence
LOW_CONFIDENCE = 0.5        # below this the router sends the case to a human


def confidence_from(state: SessionState) -> float:
    if not state.evidence:
        return 0.0
    return round(min(1.0, state.evidence[0].score / FULL_CONFIDENCE_AT), 2)


def run_fairness(state: SessionState) -> SessionState:
    flags = []
    body = split_body(state.draft or "")
    for pattern in BIAS_PATTERNS:
        if re.search(pattern, body, flags=re.IGNORECASE):
            flags.append("fairness: age, gender or group-based wording")
            break
    if not state.evidence or "Sources:" not in (state.draft or ""):
        flags.append("fairness: answer has no explanation or evidence")
    state.confidence = confidence_from(state)
    state.compliance_flags = list(state.compliance_flags) + flags
    state.log("fairness", f"confidence={state.confidence}" + (f"; flags: {'; '.join(flags)}" if flags else "; no flags")
              + " (no LLM call)")
    return state
