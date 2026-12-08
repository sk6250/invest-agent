"""knowledge.py - the evidence step.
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

    ok, missing = coverage_ok(state.question, state.evidence)
    if state.evidence and not ok:
        state.evidence = []
        state.log("knowledge", "coverage too low, missing: " + ", ".join(missing) + " (no LLM call)")
        return state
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
