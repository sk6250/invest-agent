# Agentic AI for Investment Guidance Accessibility

A bounded multi-agent prototype that gives UK retail customers **evidence-grounded investment guidance** (not personal advice) and routes risky or regulated cases to a human.

> Prototype only. Synthetic knowledge base. Not financial advice. Never use real customer data.

## The problem
Many people cannot afford regulated advice, so they get no help (the "advice gap"). A plain chatbot is risky here: it can hallucinate, drift into regulated advice, and leave no audit trail.

## The solution
Question -> Guardrails -> Intent -> RAG -> Guidance -> Compliance (capped retry loop) -> Fairness -> **PASS** or **ESCALATE** to a human.

- Rules run before the LLM wherever possible (cheaper, faster, auditable).
- The answer is written only from retrieved evidence, and cites its sources.
- Anything uncertain, risky or unsupported goes to a human queue.
- Every call is logged (tokens, cost, latency) and capped by hard limits.

## Stack
Python, Pydantic, LangGraph, FastAPI, Streamlit, Claude (Anthropic API), BM25 retrieval, pytest, Docker.

## Run it
```
python -m app.make_docs        # build the synthetic knowledge base
python -m app.selftest         # 12 scenarios + retry-loop tests
pytest -q                      # unit tests
streamlit run ui/streamlit_app.py
uvicorn app.api:app --reload   # optional API
```
`app/config.py` has `use_mock_llm = True` by default (free). Set it to `False` and export `ANTHROPIC_API_KEY` to use real Claude.

## Results (fill in after your real run)
| Metric | Result |
|---|---|
| Scenarios correct (of 12) | |
| Risky cases escalated | |
| Average grounding | |
| Cost per query | |
| Latency P50 / P95 | |
| Single-prompt baseline correct | |

## Known limits
- BM25 matches words, not meaning (for example a vague "how do I start investing" can score low and escalate). Vector search is the planned upgrade.
- Small synthetic corpus, so many valid questions correctly return "no evidence".
- Baseline judge is a rough keyword check.

## Production mapping
Cloud Run (container), Vertex AI or a managed LLM, Vector Search, Secret Manager + IAM, Cloud Logging + BigQuery, CI/CD with prompt approvals.
