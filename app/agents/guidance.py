"""guidance.py - Agent 3: draft a short answer using ONLY the retrieved evidence."""
from pathlib import Path

from app.llm import ask
from app.state import SessionState

ROOT = Path(__file__).resolve().parent.parent.parent
PROMPT_VERSION = "guidance_v1"
PROMPT_FILE = ROOT / "app" / "prompts" / f"{PROMPT_VERSION}.txt"


def run_guidance(state: SessionState, feedback=None) -> SessionState:
    """Writes state.draft. 'feedback' carries Compliance's complaints on a retry."""
    system = PROMPT_FILE.read_text(encoding="utf-8")
    evidence_text = "\n".join(f"[{i}] {e.source}: {e.text}" for i, e in enumerate(state.evidence, start=1))
    user = f"QUESTION: {state.question}\nEVIDENCE:\n{evidence_text}"
    if feedback:
        user += "\nFIX THESE PROBLEMS: " + "; ".join(feedback)

    result = ask("guidance", system, user, prompt_version=PROMPT_VERSION)
    body = result.text.strip()
    sources = ", ".join(dict.fromkeys(e.source for e in state.evidence))   # unique, in order
    state.draft = f"{body}\n\nSources: {sources}"
    state.log("guidance", f"drafted {len(body.split())} words (attempt {state.retries + 1})",
              result.input_tokens + result.output_tokens)
    return state
