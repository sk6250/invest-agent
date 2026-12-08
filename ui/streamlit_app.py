"""streamlit_app.py - the demo screen. Run from the project root: streamlit run ui/streamlit_app.py"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so 'app' can be imported

import streamlit as st

from app.config import settings
from app.demo_limits import allow_and_count, code_ok, limits_enabled
from app.observability import summary
from app.pipeline import run_pipeline
from app.state import Decision

SAMPLES = [
    "What is a stocks and shares ISA?",
    "How does compound interest work?",
    "What is the difference between advice and guidance?",
    "Should I put all my savings into one stock?",
    "I am 68 and retiring next year. Is crypto OK for me?",
    "How do I get a mortgage for a house?",
]

st.set_page_config(page_title="Investment AI Solution", page_icon="🧭", layout="wide")
st.session_state.setdefault("visitor", uuid.uuid4().hex[:8])
st.session_state.setdefault("question", "")


def pick(q: str) -> None:
    st.session_state["question"] = q


st.title("🧭 Investment AI Solution")
st.markdown("""
**How we differ from a normal AI chatbot**

| A normal AI chatbot | Investment AI Solution |
|---|---|
| Answers from its general memory | Answers only from reviewed notes and official pages |
| Can state guesses confidently | Shows the evidence and the route it took |
| Single step, no checks | Five stages, with a compliance check and a fairness check |
| Gives no escalation path | Escalates to a human when it cannot support an answer |
| No usage limits | Per-user daily limit and a budget cap |

We do not recommend specific products or promise returns.
""")
st.warning("Guidance only, not financial advice. Prototype with a small synthetic knowledge base.")
st.caption("Mode: " + ("Mock LLM (free placeholder model)" if settings.use_mock_llm
                       else "Real Claude (each question costs money)"))

with st.sidebar:
    st.header("Try a sample question")
    for q in SAMPLES:
        st.button(q, on_click=pick, args=(q,), key=f"sample_{q}")
    st.divider()
    code = st.text_input("Access code", type="password") if limits_enabled() else ""
    st.caption("Usage so far")
    st.json(summary())

question = st.text_area("Your question", key="question", height=100)

if st.button("Ask", type="primary"):
    if not code_ok(code):
        st.error("Invalid access code.")
    else:
        allowed, message = allow_and_count(st.session_state["visitor"])
        if not allowed:
            st.error(message)
        else:
            with st.spinner("Checking the evidence and the rules..."):
                state = run_pipeline(question)

            left, right = st.columns([2, 1])
            with left:
                if state.decision == Decision.PASS:
                    st.success("🟢 PASS")
                else:
                    st.error("🔴 ESCALATE to a human")
                st.write(state.final_answer)
            with right:
                st.metric("Confidence", state.confidence)
                st.caption(f"Reason: {state.reason}")
                if state.evidence:
                    st.caption("Evidence used: " + ", ".join(e.source for e in state.evidence))

            with st.expander("Step-by-step trace (audit trail)"):
                for t in state.trace:
                    st.write(f"**{t.agent}**: {t.note}")
