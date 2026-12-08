from pathlib import Path

p = Path("app/agents/rag.py")
t = p.read_text(encoding="utf-8")

NEW_CLASS = '''class BM25Index:
    def __init__(self, docs: list):
        self.docs = docs
        self.n = len(docs)
        self.avgdl = sum(len(d["tokens"]) for d in docs) / max(1, self.n)
        self.df = {}
        for d in docs:
            for term in set(d["tokens"]):
                self.df[term] = self.df.get(term, 0) + 1
        self.vocab = list(self.df.keys())

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def expand(self, terms: set) -> set:
        """Spelling tolerance: 'guida' becomes 'guidan' if close enough."""
        out = set()
        for term in terms:
            if term in self.df:
                out.add(term)
                continue
            close = difflib.get_close_matches(term, self.vocab, n=1, cutoff=0.8)
            out.add(close[0] if close else term)
        return out

    def search(self, query: str, top_k: int = TOP_K) -> list:
        terms = self.expand(set(tokenize(query)))
        if not terms:
            return []
        max_score = sum(self.idf(t) for t in terms) * (K1 + 1)
        results = []
        for d in self.docs:
            dl = len(d["tokens"])
            score = 0.0
            for t in terms:
                tf = d["tokens"].count(t)
                if tf == 0:
                    continue
                score += self.idf(t) * tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl / self.avgdl))
            results.append((min(1.0, score / max_score), d))
        results.sort(key=lambda pair: pair[0], reverse=True)
        return results[:top_k]


'''

start = t.index("class BM25Index:")
end = t.index("_INDEX = None")
t = t[:start] + NEW_CLASS + t[end:]
t = t.replace('"put", "want", "get",', '"put", "want", "get", "difference", "between",')
p.write_text(t, encoding="utf-8")
print("rag.py patched")