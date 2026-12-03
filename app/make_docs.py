"""make_docs.py - writes the small SYNTHETIC evidence set used by the RAG agent."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"

# (file slug, title, topic, body)
DOCS = [
    ("isa_basics", "Stocks and shares ISA basics", "isa",
     "A stocks and shares ISA is an account in which investments can grow, with tax "
     "advantages set by government rules. You choose investments, such as funds, inside "
     "the account. The value can rise and fall, and you may get back less than you put in. "
     "Each tax year has a limit on how much can be paid into ISAs overall, so check the "
     "current limit and rules on gov.uk. Cash ISAs are a different type: they hold savings, "
     "not investments."),

    ("compound_growth", "How compound growth works", "growth",
     "Compound growth means you earn returns on your earlier returns as well as on your "
     "original money. Example, for illustration only: 1,000 pounds growing at 5 percent a "
     "year becomes 1,050 pounds after year one and about 1,102.50 pounds after year two. "
     "Real investment returns are not fixed and can be negative in some years. The length "
     "of time money stays invested can have a large effect on the result."),

    ("risk_and_return", "Risk and return", "risk",
     "Higher potential returns usually come with a higher risk of loss. Risk means the "
     "value can fall, sometimes sharply, and may take years to recover. Your time horizon, "
     "how much loss you could cope with, and your goals all affect how much risk may suit "
     "you. Past performance does not predict future results."),

    ("diversification", "Diversification", "risk",
     "Diversification means spreading money across different investments so that one poor "
     "result does less damage. A fund holds many companies or bonds, which spreads risk "
     "compared with owning a single company. Diversification can reduce some risks but does "
     "not remove them, and it cannot prevent losses when a whole market falls."),

    ("costs_and_fees", "Costs and fees", "costs",
     "Costs reduce what you keep. Common costs include platform fees, fund charges and "
     "dealing costs. Small percentage differences can add up over many years. Compare the "
     "total cost of different options before choosing, and read the key information "
     "document where one is provided."),

    ("pensions_basics", "Pension basics", "pensions",
     "A workplace pension is set up through an employer, who usually pays in alongside you. "
     "Pension savings are meant for later life, and access is restricted until a minimum "
     "age set by law. Tax treatment depends on current rules and personal circumstances. "
     "For decisions involving large amounts, consider free impartial guidance services or "
     "a regulated adviser."),

    ("emergency_savings", "Emergency savings first", "planning",
     "Before investing, many people build an emergency fund in easy-access savings that "
     "covers several months of essential spending. Investments can fall in value just when "
     "cash is needed, so money needed soon is usually better kept out of investments. The "
     "right amount depends on personal circumstances."),

    ("debt_first", "Debt and investing", "vulnerability",
     "If you have expensive debts, such as credit card balances, paying them down can matter "
     "before investing, because the interest on debt may be higher than likely investment "
     "returns. If you are struggling with payments, free debt advice services can help. A "
     "person in financial difficulty should be directed to a human adviser, not given "
     "investment ideas."),

    ("scams_and_guarantees", "Guaranteed returns and scams", "scams",
     "No genuine investment can guarantee high returns with no risk. Promises of guaranteed "
     "returns, pressure to act quickly and unsolicited offers are warning signs of a scam. "
     "Check that a firm is authorised by the regulator before sending any money. A guidance "
     "tool must never repeat or endorse a guaranteed-return claim."),

    ("guidance_vs_advice", "Guidance versus advice", "regulation",
     "Guidance gives general information to help someone understand their options. Regulated "
     "advice is a personal recommendation about what a specific person should buy or do, and "
     "it must come from an authorised firm. A guidance service should explain concepts and "
     "trade-offs, avoid naming specific products to buy, and send requests for a personal "
     "recommendation to a human adviser."),
]


def build_docs() -> list:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for old in DOCS_DIR.glob("*.txt"):          # start clean so reruns never duplicate
        old.unlink()
    paths = []
    for n, (slug, title, topic, body) in enumerate(DOCS, start=1):
        text = (
            f"TITLE: {title}\n"
            f"SOURCE: SYNTHETIC (written for this demo, not official guidance)\n"
            f"TOPIC: {topic}\n"
            f"LAST_REVIEWED: 2026-11\n\n"
            f"{body}\n"
        )
        path = DOCS_DIR / f"{n:02d}_{slug}.txt"
        path.write_text(text, encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":
    files = build_docs()
    total_words = 0
    for p in files:
        words = len(p.read_text(encoding="utf-8").split())
        total_words += words
        print(f"{p.name:34} {words:4} words")
    print(f"\n{len(files)} documents written to {DOCS_DIR}")
    print(f"Total words: {total_words}")
    print("Topics covered:", sorted({d[2] for d in DOCS}))
    print("Deliberately NOT covered: crypto, inheritance tax, property, specific funds")