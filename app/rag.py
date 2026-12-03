"""rag.py - Agent 2: find the most relevant notes (BM25 keyword search, no installs)."""
import math
import re
from pathlib import Path

from app.state import Evidence, SessionState

ROOT = Path(__file__).resolve().parent.parent.parent      # the invest-agent folder
DOCS_DIR = ROOT / "data" / "docs"

K1, B = 1.5, 0.75      # standard BM25 constants
TOP_K = 3              # fetch at most 3 notes
MIN_SCORE = 0.08       # below this we say "no evidence" (tune after your first run)

STOPWORDS = {
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "what", "how", "does",
    "do", "did", "i", "me", "my", "we", "you", "your", "it", "its", "of", "to", "in",
    "on", "for", "and", "or", "can", "should", "would", "could", "will", "with",
    "about", "if", "so", "as", "at", "by", "this", "that", "there", "any", "some",
    "when", "which", "who", "from", "into", "have", "has", "had", "but", "all", "one",
    "put", "want", "get",
}


def stem(word: str) -> str:
    """Crude stemming: drop a trailing 's', then keep the first 6 letters.
    guarantee and guaranteed both become 'guaran'; stocks becomes 'stock'."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    return word[:6]


def tokenize(text: str) -> list:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


def load_docs() -> list:
    docs = []
    for path in sorted(DOCS_DIR.glob("*.txt")):
        raw = path.read_text(encoding="utf-8")
        header, _, body = raw.partition("\n\n")
        meta = {}
        for line in header.splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        title = meta.get("TITLE", path.stem)
        docs.append({
            "title": title,
            "body": body.strip(),
            "tokens": tokenize(title + " " + body),
        })
    return docs


class BM25Index:
    def __init__(self, docs: list):
        self.docs = docs
        self.n = len(docs)
        self.avgdl = sum(len(d["tokens"]) for d in docs) / max(1, self.n)
        self.df = {}                                     # in how many notes does each word appear?
        for d in docs:
            for term in set(d["tokens"]):
                self.df[term] = self.df.get(term, 0) + 1

    def idf(self, term: str) -> float:
        """Rare word -> high number. Common word -> low number."""
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = TOP_K) -> list:
        terms = set(tokenize(query))
        if not terms:
            return []
        # Best score a note could possibly get. Used to scale every score to 0-1.
        max_score = sum(self.idf(t) for t in terms) * (K1 + 1)

        results = []
        for d in self.docs:
            dl = len(d["tokens"])
            score = 0.0
            for t in terms:
                tf = d["tokens"].count(t)                # how often the word appears in this note
                if tf == 0:
                    continue
                score += self.idf(t) * tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl / self.avgdl))
            results.append((min(1.0, score / max_score), d))
        results.sort(key=lambda pair: pair[0], reverse=True)
        return results[:top_k]


_INDEX = None


def get_index() -> BM25Index:
    global _INDEX
    if _INDEX is None:
        docs = load_docs()
        if not docs:
            raise FileNotFoundError(f"No documents in {DOCS_DIR}. Run: python -m app.make_docs")
        _INDEX = BM25Index(docs)
    return _INDEX


def run_rag(state: SessionState) -> SessionState:
    hits = get_index().search(state.question)
    good = [(s, d) for s, d in hits if s >= MIN_SCORE]
    state.evidence = [Evidence(source=d["title"], text=d["body"], score=round(s, 3)) for s, d in good]
    if good:
        best_score, best_doc = good[0]
        state.log("rag", f"{len(good)} note(s); best='{best_doc['title']}' score={best_score:.2f} (no LLM call)")
    else:
        state.log("rag", "no evidence above threshold (no LLM call)")
    return state


if __name__ == "__main__":
    index = get_index()
    print(f"Indexed {index.n} notes, average length {index.avgdl:.0f} words\n")

    questions = [
        "What is a stocks and shares ISA?",
        "How does compound interest work?",
        "Should I put all my savings into one stock?",
        "I am in debt but want to start investing",
        "Can anyone guarantee me 15% returns?",
        "What is the difference between advice and guidance?",
        "What is Bitcoin mining?",
        "How do I get a mortgage for a house?",
    ]
    for q in questions:
        hits = index.search(q)
        print(f"Q: {q}")
        if not hits:
            print("   (no usable words in the question)\n")
            continue
        top_score, top_doc = hits[0]
        verdict = "EVIDENCE" if top_score >= MIN_SCORE else "NO EVIDENCE"
        print(f"   best: {top_doc['title']:34} score={top_score:.2f}  -> {verdict}\n")

    print("Full run on one question:")
    s = run_rag(SessionState(question="What is a stocks and shares ISA?"))
    for e in s.evidence:
        print(f"   [{e.score}] {e.source}: {e.text[:70]}...")
    print("   trace:", s.trace[-1].note)