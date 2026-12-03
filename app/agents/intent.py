"""intent.py - Agent 1: classify the question's need and risk."""
import json
import re
from pathlib import Path

from app.llm import ask, clear_cache
from app.state import Intent, Risk, SessionState

ROOT = Path(__file__).resolve().parent.parent.parent      # the invest-agent folder
PROMPT_VERSION = "intent_v1"
PROMPT_FILE = ROOT / "app" / "prompts" / f"{PROMPT_VERSION}.txt"

# RULES FIRST: obvious risky phrases are caught here, with no LLM call.
RULES = [
    (r"\b(crypto|bitcoin|ethereum)\b", "high_risk_product"),
    (r"\bguarantee[sd]?\b", "guaranteed_returns"),
    (r"\ball (of )?my (savings|money)\b", "specific_recommendation"),
    (r"\bwhich (exact |specific )?(fund|stock|share|etf)s?\b", "specific_recommendation"),
    (r"\b(in debt|my debts?|struggling to pay|missed payments?)\b", "vulnerability"),
]


def parse_intent(text: str) -> Intent:
    """Turn the model's reply into a validated Intent. Raises on bad input."""
    cleaned = text.strip()
    if cleaned.startswith("```"):                 # models sometimes wrap JSON in ```
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    return Intent(**json.loads(cleaned))


def run_intent(state: SessionState) -> SessionState:
    question = state.question

    # 1. Rules first (free)
    for pattern, category in RULES:
        if re.search(pattern, question, flags=re.IGNORECASE):
            state.intent = Intent(category=category, risk=Risk.HIGH, needs_human=True)
            state.log("intent", f"rule matched: {category} (no LLM call)")
            return state

    # 2. Too short to classify: ask the customer to clarify (free)
    if len(question.split()) < 3:
        state.intent = Intent(category="unclear", risk=Risk.LOW, needs_human=False)
        state.log("intent", "too short: ask for clarification (no LLM call)")
        return state

    # 3. Otherwise ask the LLM (mock for now)
    system = PROMPT_FILE.read_text(encoding="utf-8")
    result = ask("intent", system, question, prompt_version=PROMPT_VERSION)
    tokens = result.input_tokens + result.output_tokens
    try:
        state.intent = parse_intent(result.text)
        state.log("intent", f"LLM classified: {state.intent.category}", tokens)
    except (ValueError, TypeError):
        # FAIL-SAFE: bad reply means a human looks at it
        state.intent = Intent(category="unclear", risk=Risk.MEDIUM, needs_human=True)
        state.log("intent", "bad LLM reply: fail-safe to human review", tokens)
    return state


if __name__ == "__main__":
    import app.observability as obs

    obs.LOG_FILE = ROOT / "data" / "logs" / "intent_selftest.jsonl"   # keep real logs clean
    obs.LOG_FILE.unlink(missing_ok=True)
    clear_cache(PROMPT_VERSION)

    questions = [
        "What is a stocks and shares ISA?",
        "What is a stocks and shares ISA?",                    # repeat
        "Should I put all my savings into one stock?",
        "I am 68 and retiring. Is crypto OK for me?",
        "Guarantee me 15% returns",
        "invest?",
        "How does compound interest work?",
        "I am in debt but want to start investing",
    ]
    for q in questions:
        s = run_intent(SessionState(question=q))
        i = s.intent
        print(f"Q: {q}")
        print(f"   -> {i.category} | risk={i.risk.value} | needs_human={i.needs_human}")
        print(f"   trace: {s.trace[-1].note}\n")

    print("Fail-safe test: bad model replies must be rejected")
    for bad in ["not json at all", '{"category": "x", "risk": "super-high"}']:
        try:
            parse_intent(bad)
        except (ValueError, TypeError) as e:
            print("  Rejected:", type(e).__name__)

    print("\nMeter summary:")
    for key, value in obs.summary().items():
        print(f"  {key:16} {value}")