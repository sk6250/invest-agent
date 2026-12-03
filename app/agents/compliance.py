"""compliance.py - Agent 4: rules-first gate on the draft. No LLM call, no cost."""
import re

from app.state import SessionState

ADVICE_PATTERNS = [
    r"\byou should (buy|invest|put|move|sell|switch|choose|open)\b",
    r"\bi (would )?recommend\b",
    r"\bwe recommend\b",
    r"\bthe best (fund|stock|share|investment|etf)\b",
    r"\bput (all|everything) (of )?your\b",
]
PROMISE_PATTERNS = [
    r"\bwill (earn|return|grow|double|make you)\b",
    r"\byou (will|can) (not|never) lose\b",
]
RISKY_WORDS = re.compile(r"\b(guarantee[sd]?|risk[- ]free|sure thing)\b", re.IGNORECASE)
NEGATION = re.compile(r"\b(no|not|never|cannot|can't|without|warning|scam|scams|avoid|beware)\b", re.IGNORECASE)
MAX_WORDS = 160


def split_body(draft: str) -> str:
    """Check only the written answer, not the 'Sources:' line (titles can contain risky words)."""
    return draft.split("\n\nSources:")[0]


def check_text(draft) -> list:
    """Returns a list of problems. Empty list = clean."""
    if not draft or not draft.strip():
        return ["empty draft"]
    body = split_body(draft)
    flags = []
    for pattern in ADVICE_PATTERNS:
        if re.search(pattern, body, flags=re.IGNORECASE):
            flags.append("personal recommendation language")
            break
    for pattern in PROMISE_PATTERNS:
        if re.search(pattern, body, flags=re.IGNORECASE):
            flags.append("promises a return or outcome")
            break
    for sentence in re.split(r"(?<=[.!?])\s+", body):
        if RISKY_WORDS.search(sentence) and not NEGATION.search(sentence):
            flags.append("guarantee or risk-free claim")
            break
    if len(body.split()) > MAX_WORDS:
        flags.append("answer too long")
    if "\n\nSources:" not in draft:
        flags.append("no sources cited")
    return flags


def run_compliance(state: SessionState) -> list:
    flags = check_text(state.draft)
    state.compliance_flags = flags
    state.log("compliance", "clean" if not flags else "flags: " + "; ".join(flags) + " (no LLM call)")
    return flags
