"""demo_limits.py - protects your credit when the app is shared with someone."""
import hmac
import json
import os
from datetime import date
from pathlib import Path

from app.config import settings

ROOT = Path(__file__).resolve().parent.parent
USAGE_FILE = ROOT / "data" / "demo_usage.json"


def limits_enabled() -> bool:
    """Limits switch on only when DEMO_ACCESS_CODE is set (shared or deployed use)."""
    return bool(os.environ.get("DEMO_ACCESS_CODE"))


def code_ok(code: str) -> bool:
    expected = os.environ.get("DEMO_ACCESS_CODE", "")
    if not expected:
        return True                               # local use: no code needed
    return hmac.compare_digest(code or "", expected)


def allow_and_count(visitor_id: str):
    """Returns (allowed, message). Counts the question when allowed."""
    if not limits_enabled():
        return True, ""
    data = {}
    if USAGE_FILE.exists():
        data = json.loads(USAGE_FILE.read_text())
    today = str(date.today())
    day = data.get(today, {"total": 0, "visitors": {}})
    if day["total"] >= settings.demo_questions_per_day:
        return False, "Demo limit reached for today."
    if day["visitors"].get(visitor_id, 0) >= settings.demo_questions_per_visitor:
        return False, f"Demo limit reached ({settings.demo_questions_per_visitor} questions per visitor)."
    day["total"] += 1
    day["visitors"][visitor_id] = day["visitors"].get(visitor_id, 0) + 1
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    USAGE_FILE.write_text(json.dumps({today: day}))
    return True, ""
