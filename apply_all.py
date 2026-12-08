r'''apply_all.py - applies every upgrade in one run. Writes files, edits code, prints a report.
Run from the invest-agent folder: python apply_all.py'''
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def write(rel, text):
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print("wrote  ", rel)


def edit(rel, old, new, count=1):
    path = ROOT / rel
    if not path.exists():
        print("skip   ", rel, "(file not found)")
        return
    text = path.read_text(encoding="utf-8")
    found = text.count(old)
    if found != count:
        print("CHECK  ", rel, f"(expected {count} match, found {found}; edit by hand)")
        return
    path.write_text(text.replace(old, new), encoding="utf-8")
    print("edited ", rel)


# 1. Official sources list (verify each link yourself)
write("data/official_sources.json", r'''[
  {"title": "ISAs (GOV.UK)", "url": "https://www.gov.uk/individual-savings-accounts",
   "summary": "Official guidance on individual savings accounts, including how they work and the current rules, which are set by government and can change."},
  {"title": "Pensions and retirement (MoneyHelper)", "url": "https://www.moneyhelper.org.uk/en/pensions-and-retirement",
   "summary": "Free impartial guidance on pensions, options at retirement and where to get help choosing."},
  {"title": "Investing basics (MoneyHelper)", "url": "https://www.moneyhelper.org.uk/en/everyday-money/investing",
   "summary": "Free impartial guidance on the basics of investing and the risks involved."},
  {"title": "ScamSmart (FCA)", "url": "https://www.fca.org.uk/scamsmart",
   "summary": "FCA guidance on recognising investment scams, including promises of guaranteed returns and pressure to act quickly."}
]
''')

# 2. Knowledge step: notes in chunks, then official pages, then escalate
write("app/knowledge.py", r'''"""knowledge.py - the evidence step.
Order: (1) chunks from your reviewed notes, (2) curated official pages, (3) nothing -> escalate."""
import json
import os
import re
from pathlib import Path

from app.agents.rag import BM25Index, MIN_SCORE, load_docs, tokenize
from app.state import Evidence, SessionState

ROOT = Path(__file__).resolve().parent.parent
OFFICIAL_FILE = ROOT / "data" / "official_sources.json"
CHUNK_SENTENCES = 2
TOP_NOTES = 3
TOP_OFFICIAL = 2
ESCALATION_EMAIL = os.environ.get("ESCALATION_EMAIL", "")   # set in your terminal, never in code

_INDEXES = {}


def _chunk(body: str) -> list:
    sentences = re.split(r"(?<=[.!?])\s+", body.strip())
    return [" ".join(sentences[i:i + CHUNK_SENTENCES]) for i in range(0, len(sentences), CHUNK_SENTENCES)]


def _note_index() -> BM25Index:
    if "notes" not in _INDEXES:
        docs = []
        for note in load_docs():
            for piece in _chunk(note["body"]):
                docs.append({"title": note["title"], "body": piece,
                             "tokens": tokenize(note["title"] + " " + piece)})
        _INDEXES["notes"] = BM25Index(docs)
    return _INDEXES["notes"]


def _official_index():
    if "official" not in _INDEXES:
        if not OFFICIAL_FILE.exists():
            _INDEXES["official"] = None
        else:
            entries = json.loads(OFFICIAL_FILE.read_text(encoding="utf-8"))
            docs = [{"title": e["title"], "body": e["summary"], "url": e["url"],
                     "tokens": tokenize(e["title"] + " " + e["summary"])} for e in entries]
            _INDEXES["official"] = BM25Index(docs) if docs else None
    return _INDEXES["official"]


def retrieve(question: str):
    """Returns (hits, source_kind): 'notes', 'official' or 'none'."""
    hits = [(s, d) for s, d in _note_index().search(question, top_k=TOP_NOTES) if s >= MIN_SCORE]
    if hits:
        return hits, "notes"
    official = _official_index()
    if official:
        hits = [(s, d) for s, d in official.search(question, top_k=TOP_OFFICIAL) if s >= MIN_SCORE]
        if hits:
            return hits, "official"
    return [], "none"


def run_knowledge(state: SessionState) -> SessionState:
    hits, kind = retrieve(state.question)
    if kind == "official":
        state.evidence = [Evidence(source=f"{d['title']} ({d['url']})", text=d["body"], score=round(s, 3))
                          for s, d in hits]
    else:
        state.evidence = [Evidence(source=d["title"], text=d["body"], score=round(s, 3)) for s, d in hits]

    evidence_words = set()
    for e in state.evidence:
        evidence_words.update(tokenize(e.source + " " + e.text))
    uncovered = sorted(w for w in set(tokenize(state.question)) if w not in evidence_words)

    if state.evidence:
        note = f"{kind}: {len(state.evidence)} source(s), best score {state.evidence[0].score:.2f}"
        if uncovered:
            note += f"; not covered by sources: {', '.join(uncovered)}"
        state.log("knowledge", note + " (no LLM call)")
    else:
        state.log("knowledge", "no notes or official sources matched: escalate (no LLM call)")
    return state


def escalation_draft(state: SessionState) -> dict:
    """A draft for a human reviewer. Nothing is sent by this function."""
    return {
        "to": ESCALATION_EMAIL or "(set ESCALATION_EMAIL)",
        "subject": f"[Investment AI Solution] Escalation: {state.reason}",
        "body": (f"Question (already masked): {state.question}\n"
                 f"Reason: {state.reason}\n"
                 f"Flags: {', '.join(state.compliance_flags) or 'none'}\n\n"
                 "Trace:\n" + "\n".join(f"  {t.agent}: {t.note}" for t in state.trace)),
    }
''')

# 3. Per-user limit, always on
write("app/demo_limits.py", r'''"""demo_limits.py - always on. Each user: 5 questions per day. Whole app: 30 per day."""
import hmac
import json
import os
from datetime import date
from pathlib import Path

from app.config import settings

ROOT = Path(__file__).resolve().parent.parent
USAGE_FILE = ROOT / "data" / "demo_usage.json"


def limits_enabled() -> bool:
    return True


def code_ok(code: str) -> bool:
    """If DEMO_ACCESS_CODE is set in the terminal, it must match. If not set, no code is needed."""
    expected = os.environ.get("DEMO_ACCESS_CODE", "")
    if not expected:
        return True
    return hmac.compare_digest(code or "", expected)


def allow_and_count(user_id: str):
    today = str(date.today())
    data = json.loads(USAGE_FILE.read_text(encoding="utf-8")) if USAGE_FILE.exists() else {}
    day = data.get(today, {"total": 0, "users": {}})
    if day["total"] >= settings.demo_questions_per_day:
        return False, "The daily demo limit has been reached. Please try again tomorrow."
    used = day["users"].get(user_id, 0)
    if used >= settings.demo_questions_per_visitor:
        return False, f"You have used your {settings.demo_questions_per_visitor} questions for today."
    day["total"] += 1
    day["users"][user_id] = used + 1
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    USAGE_FILE.write_text(json.dumps({today: day}), encoding="utf-8")   # keeps only today
    return True, ""
''')

# 4. Budget guard: append a new check_budget (the last definition wins)
edit("app/observability.py", "\n\nif __name__", "\n\nif __name__", count=0) if False else None
obs = ROOT / "app" / "observability.py"
if obs.exists():
    text = obs.read_text(encoding="utf-8")
    addition = '''

# ---- BUDGET GUARD: stop real calls once estimated spend reaches the cap ----
BUDGET_CAP_USD = 4.0


def spent_usd() -> float:
    if not LOG_FILE.exists():
        return 0.0
    return sum(json.loads(line)["cost_usd"] for line in LOG_FILE.read_text().splitlines() if line)


def check_budget() -> None:
    if calls_today() >= settings.max_calls_per_day:
        raise BudgetExceeded(f"Daily limit of {settings.max_calls_per_day} real calls reached")
    if spent_usd() >= BUDGET_CAP_USD:
        raise BudgetExceeded(f"Estimated spend reached ${BUDGET_CAP_USD}. Real calls stopped.")
'''
    if "BUDGET GUARD" not in text:
        obs.write_text(text.rstrip() + "\n" + addition, encoding="utf-8")
        print("edited  app/observability.py (budget guard added)")
    else:
        print("skip    app/observability.py (already has budget guard)")

# 5. Wire the knowledge step into the pipeline and graph
for rel in ["app/pipeline.py", "app/graph.py"]:
    p = ROOT / rel
    if p.exists():
        t = p.read_text(encoding="utf-8")
        new = re.sub(r"from app\.agents\.rag import run_rag",
                     "from app.knowledge import run_knowledge as run_rag", t)
        if new != t:
            p.write_text(new, encoding="utf-8")
            print("edited ", rel, "(now uses knowledge step)")
        else:
            print("CHECK  ", rel, "(import line not found; edit by hand)")

# 6. Escalation draft attached to the human queue
edit("app/router.py",
     "from app.state import Decision, SessionState",
     "from app.knowledge import escalation_draft\nfrom app.state import Decision, SessionState")
edit("app/router.py",
     '        "trace": [f"{t.agent}: {t.note}" for t in state.trace],',
     '        "trace": [f"{t.agent}: {t.note}" for t in state.trace],\n'
     '        "draft_email": escalation_draft(state),')

# 7. Bigger synthetic corpus: add 8 notes to make_docs.py
new_notes = '''    ("regular_saving", "Regular saving versus a lump sum", "planning",
     "Some people invest a fixed amount each month, which is called regular saving. Others invest "
     "a lump sum at once. Regular saving spreads the timing of purchases, so you buy at different "
     "prices over time. Neither approach guarantees a better result, and both carry risk of loss."),
    ("starting_small", "Starting to invest with small amounts", "planning",
     "Many providers let you start with modest regular amounts. Before starting, check your "
     "emergency savings and any expensive debts. Think about how long you can leave the money "
     "invested, and remember that short-term needs are better met with cash savings."),
    ("cash_vs_investment", "Cash ISAs versus stocks and shares ISAs", "isa",
     "A cash ISA holds savings and pays interest, and its value does not normally fall in cash "
     "terms. A stocks and shares ISA holds investments whose value can rise and fall. The right "
     "choice depends on your goals, time horizon and tolerance for loss."),
    ("fund_types", "Types of fund", "funds",
     "A fund pools money from many investors to buy a range of assets, such as shares or bonds. "
     "Funds differ in what they invest in, how they are managed and what they charge. Read the "
     "fund's key information document before deciding, and note that past performance does not "
     "predict future results."),
    ("index_funds", "Index tracking funds", "funds",
     "An index tracking fund aims to follow the performance of a market index rather than pick "
     "individual investments. Costs are often lower than actively managed funds, but the fund "
     "still falls when the market it tracks falls."),
    ("inflation", "Inflation and real returns", "growth",
     "Inflation is the general rise in prices over time. A return is only useful after inflation "
     "if it grows faster than prices. Cash savings can lose buying power when inflation is higher "
     "than the interest paid."),
    ("time_horizon", "Time horizon and investing", "risk",
     "Time horizon is how long you expect to keep money invested before you need it. A longer "
     "horizon gives investments more time to recover from falls, but it does not remove the risk "
     "of loss. Money needed within a few years is usually kept in cash."),
    ("rebalancing", "Rebalancing a portfolio", "risk",
     "Rebalancing means returning a mix of investments to its intended balance after markets "
     "move. It can keep risk closer to what you chose, but it may involve costs and tax, so "
     "check the details before acting."),
'''
edit("app/make_docs.py", "\n]\n\n\ndef build_docs() -> list:",
     "\n" + new_notes + "]\n\n\ndef build_docs() -> list:")

# 8. Rename to Investment AI Solution and add the homepage comparison
edit("ui/streamlit_app.py",
     'st.set_page_config(page_title="Investment Guidance Agent"',
     'st.set_page_config(page_title="Investment AI Solution"')
edit("ui/streamlit_app.py",
     'st.title("🧭 Investment Guidance Agent")',
     'st.title("🧭 Investment AI Solution")\n'
     'st.markdown("""\n'
     '**How we differ from a normal AI chatbot**\n\n'
     '| A normal AI chatbot | Investment AI Solution |\n'
     '|---|---|\n'
     '| Answers from its general memory | Answers only from reviewed notes and official pages |\n'
     '| Can state guesses confidently | Shows the evidence and the route it took |\n'
     '| Single step, no checks | Five stages, with a compliance check and a fairness check |\n'
     '| Gives no escalation path | Escalates to a human when it cannot support an answer |\n'
     '| No usage limits | Per-user daily limit and a budget cap |\n\n'
     'We do not recommend specific products or promise returns.\n'
     '"""))')
edit("README.md",
     "# Agentic AI for Investment Guidance Accessibility",
     "# Investment AI Solution")

print("\nDone. Next: python -m app.make_docs, then python -m app.selftest")