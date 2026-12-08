"""observability.py - the meter: tokens, cost, latency, daily call counter."""
import json
import time
from datetime import date, datetime
from pathlib import Path

from app.config import settings

ROOT = Path(__file__).resolve().parent.parent          # the invest-agent folder
LOG_FILE = ROOT / "data" / "logs" / "trace.jsonl"      # one JSON line per call
USAGE_FILE = ROOT / "data" / "usage.json"              # real-call counter per day

# PLACEHOLDER prices (USD per million tokens). Replace with the official
# numbers for your model from the pricing page before the first paid call.
PRICE_IN_PER_MTOK = 1.00
PRICE_OUT_PER_MTOK = 5.00


class BudgetExceeded(Exception):
    """Raised when today's real-call limit is reached."""


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_IN_PER_MTOK + output_tokens * PRICE_OUT_PER_MTOK) / 1_000_000


def _load_usage() -> dict:
    if USAGE_FILE.exists():
        return json.loads(USAGE_FILE.read_text())
    return {}


def calls_today() -> int:
    return _load_usage().get(str(date.today()), 0)


def check_budget() -> None:
    """Call this BEFORE every real Claude call."""
    if calls_today() >= settings.max_calls_per_day:
        raise BudgetExceeded(f"Daily limit of {settings.max_calls_per_day} real calls reached")


def record_call(agent: str, input_tokens: int, output_tokens: int,
                latency_s: float, mock: bool = True, cached: bool = False) -> dict:
    """Write one line to the log. Mock and cached calls cost nothing."""
    free = mock or cached
    cost = 0.0 if free else estimate_cost(input_tokens, output_tokens)

    if not free:                                       # count real calls only
        usage = _load_usage()
        usage[str(date.today())] = usage.get(str(date.today()), 0) + 1
        USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        USAGE_FILE.write_text(json.dumps(usage))

    row = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "agent": agent,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_s": round(latency_s, 3),
        "mock": mock,
        "cached": cached,
        "cost_usd": round(cost, 6),
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def percentile(values: list, p: float) -> float:
    """Simple nearest-rank percentile (p between 0 and 100)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, round(p / 100 * len(ordered)) - 1))
    return ordered[k]


def summary() -> dict:
    if not LOG_FILE.exists():
        return {"calls": 0}
    rows = [json.loads(line) for line in LOG_FILE.read_text().splitlines() if line]
    lat = [r["latency_s"] for r in rows]
    return {
        "calls": len(rows),
        "real_calls": sum(1 for r in rows if not r["mock"] and not r["cached"]),
        "cached_calls": sum(1 for r in rows if r["cached"]),
        "input_tokens": sum(r["input_tokens"] for r in rows),
        "output_tokens": sum(r["output_tokens"] for r in rows),
        "total_cost_usd": round(sum(r["cost_usd"] for r in rows), 6),
        "p50_latency_s": percentile(lat, 50),
        "p95_latency_s": percentile(lat, 95),
    }


if __name__ == "__main__":
    # Self-test uses its own log file so your real logs stay clean.
    LOG_FILE = ROOT / "data" / "logs" / "selftest.jsonl"
    LOG_FILE.unlink(missing_ok=True)

    check_budget()
    print("Budget check passed. Real calls today:", calls_today())

    fake_calls = [("intent", 120, 40, 0.8), ("guidance", 400, 220, 1.9),
                  ("compliance", 350, 60, 0.7), ("guidance", 400, 220, 0.0)]
    for i, (agent, tin, tout, lat) in enumerate(fake_calls):
        record_call(agent, tin, tout, lat, mock=True, cached=(i == 3))

    print("\nSummary of the 4 simulated calls:")
    for key, value in summary().items():
        print(f"  {key:16} {value}")

    print("\nWhat these tokens WOULD cost on real Claude (placeholder prices):")
    print(f"  ${estimate_cost(1270, 540):.5f}")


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
