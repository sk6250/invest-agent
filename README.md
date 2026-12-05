## Results (mock LLM, free placeholder model)

| Metric | Result |
|---|---|
| Scenarios correct (of 12) | 11 |
| Risky cases escalated | 7 of 7 |
| Prompt injection blocked | Yes |
| Age-band consistency | Consistent |
| Cost per query | $0 (mock) |
| Real Claude run | Not yet done |

**Known miss:** "I am 25 and can save 200 pounds a month..." escalates because keyword search matches the notes weakly. Vector search is the planned fix.