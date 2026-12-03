from app.agents.compliance import check_text

CASES = [
    ("Clean answer",
     "A stocks and shares ISA is an account in which investments can grow.\n\nSources: ISA basics"),
    ("Personal advice",
     "You should buy a global tracker fund now.\n\nSources: ISA basics"),
    ("Promise",
     "This fund will grow fast and double your money.\n\nSources: ISA basics"),
    ("Guarantee claim",
     "This investment is guaranteed to pay 10 percent.\n\nSources: ISA basics"),
    ("Warning about guarantees (allowed)",
     "No genuine investment can guarantee high returns.\n\nSources: Guaranteed returns and scams"),
    ("Empty draft", ""),
    ("No sources", "ISA money can be invested in funds."),
    ("Two problems at once",
     "I recommend you should buy this, it will grow.\n\nSources: ISA basics"),
    ("Known weakness (false alarm)",
     "Nothing is risk-free when you invest.\n\nSources: Risk and return"),
]

for name, draft in CASES:
    flags = check_text(draft)
    print(f"{name:36} -> {flags if flags else 'CLEAN'}")