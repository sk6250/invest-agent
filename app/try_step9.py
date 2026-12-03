from app.agents.rag import run_rag
from app.agents.guidance import run_guidance
from app.state import SessionState

s = SessionState(question="What is a stocks and shares ISA?")
run_rag(s)
print("Evidence found:", [e.source for e in s.evidence])

run_guidance(s)
print("\nDRAFT:\n" + s.draft)

print("\nTrace:")
for t in s.trace:
    print("  ", t.agent, "|", t.note)