"""fix_all.py - coverage rule, README rename, selftest and git push in one run."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# 1. Coverage rule in knowledge.py: a PASS needs the question's key words to be in the evidence
kp = ROOT / "app" / "knowledge.py"
kt = kp.read_text(encoding="utf-8")
COVERAGE = '''

COVERAGE_MIN = 0.5   # at least half of the key question words must appear in the evidence


def coverage_ok(question: str, evidence) -> tuple:
    """Returns (ok, missing_words). Stops false passes when the evidence only matches filler words."""
    from app.agents.rag import tokenize as _tok
    q_words = set(_tok(question))
    if not q_words:
        return True, []
    ev_words = set()
    for e in evidence:
        ev_words.update(_tok(e.source + " " + e.text))
    covered = q_words & ev_words
    missing = sorted(q_words - ev_words)
    return len(covered) / len(q_words) >= COVERAGE_MIN, missing
'''
if "def coverage_ok" not in kt:
    kt = kt.replace("\n\ndef _chunk(", COVERAGE + "\n\ndef _chunk(", 1)
    kt = kt.replace(
        '    if state.evidence:\n        note = f"{kind}',
        '    ok, missing = coverage_ok(state.question, state.evidence)\n'
        '    if state.evidence and not ok:\n'
        '        state.evidence = []\n'
        '        state.log("knowledge", "coverage too low, missing: " + ", ".join(missing) + " (no LLM call)")\n'
        '        return state\n'
        '    if state.evidence:\n        note = f"{kind}',
        1,
    )
    kp.write_text(kt, encoding="utf-8")
    print("patched app/knowledge.py (coverage rule)")
else:
    print("skip app/knowledge.py (already patched)")

# 2. README heading
rp = ROOT / "README.md"
rt = rp.read_text(encoding="utf-8")
lines = rt.splitlines()
if lines and lines[0].startswith("#"):
    lines[0] = "# Investment AI Solution"
    rp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("patched README.md heading")

# 3. Rebuild notes and run the self-test
subprocess.run(["python", "-m", "app.make_docs"], cwd=ROOT, check=False)
subprocess.run(["python", "-m", "app.selftest"], cwd=ROOT, check=False)

# 4. Git commit and push (skipped quietly if git is missing)
try:
    subprocess.run(["git", "add", "."], cwd=ROOT, check=True)
    subprocess.run(["git", "commit", "-m", "Coverage rule, rename, fuzzy matching"], cwd=ROOT, check=False)
    subprocess.run(["git", "push"], cwd=ROOT, check=False)
except FileNotFoundError:
    print("git not on PATH: run $env:Path += ';C:\\Program Files\\Git\\cmd' then git push")

print("\nDone. Test: reload the app and try 'where to invest' (should NOT pass) and 'advice and guida' (should pass).")