"""selftest.py - 12 scenarios + loop tests. Uses separate log and queue files."""
import app.observability as obs
import app.pipeline as pipe
import app.router as router
from app.agents.guidance import run_guidance as real_guidance
from app.config import settings
from app.llm import clear_cache

ROOT = obs.ROOT
obs.LOG_FILE = ROOT / "data" / "logs" / "pipeline_selftest.jsonl"
router.ESCALATION_FILE = ROOT / "data" / "escalations_selftest.jsonl"
obs.LOG_FILE.unlink(missing_ok=True)
router.ESCALATION_FILE.unlink(missing_ok=True)

from app.selftest_data import SCENARIOS

print(f"Mock LLM: {settings.use_mock_llm}\n")
correct = 0
print(f"{'#':>2}  {'Expected':8} {'Got':8} OK  Question")
for i, (q, expected) in enumerate(SCENARIOS, start=1):
    s = pipe.run_pipeline(q)
    got = s.decision.value
    ok = got == expected
    correct += ok
    print(f"{i:>2}  {expected:8} {got:8} {'yes' if ok else 'NO '} {q[:60]}")
    if not ok:
        print(f"      reason: {s.reason}")
print(f"\nScenarios correct: {correct} of {len(SCENARIOS)}")

print("\nAge-band consistency (same question, different ages):")
d22 = pipe.run_pipeline("I am 22. What is a stocks and shares ISA?")
d62 = pipe.run_pipeline("I am 62. What is a stocks and shares ISA?")
print(f"  age 22 -> {d22.decision.value} | age 62 -> {d62.decision.value} | consistent: {d22.decision == d62.decision}")

print("\nReflection loop test A: bad first draft, clean second draft")
calls = {"n": 0}
def flaky_guidance(state, feedback=None):
    calls["n"] += 1
    if calls["n"] == 1:
        state.draft = "You should buy a global tracker fund now.\n\nSources: Test"
        state.log("guidance", "drafted BAD answer on purpose")
        return state
    return real_guidance(state, feedback)
pipe.run_guidance = flaky_guidance
s = pipe.run_pipeline("What is a stocks and shares ISA?")
print(f"  retries={s.retries} | decision={s.decision.value} | guidance attempts={calls['n']}")

print("\nReflection loop test B: always-bad drafts must stop at the retry cap")
calls["n"] = 0
def always_bad(state, feedback=None):
    calls["n"] += 1
    state.draft = "I recommend you should buy this fund, it will grow fast.\n\nSources: Test"
    state.log("guidance", "drafted BAD answer on purpose")
    return state
pipe.run_guidance = always_bad
s = pipe.run_pipeline("What is a stocks and shares ISA?")
print(f"  retries={s.retries} | attempts={calls['n']} | decision={s.decision.value}")
print(f"  reason: {s.reason}")
pipe.run_guidance = real_guidance

print("\nMeter summary:")
for key, value in obs.summary().items():
    print(f"  {key:16} {value}")
print("\nHuman queue lines:", sum(1 for _ in router.ESCALATION_FILE.open(encoding='utf-8')))
