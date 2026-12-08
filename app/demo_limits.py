"""demo_limits.py - always on. Each user: 5 questions per day. Whole app: 30 per day."""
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
