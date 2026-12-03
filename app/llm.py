"""llm.py - one door to the model: cache (free), mock (free), real Claude (paid)."""
import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

from app.config import settings
from app.observability import check_budget, record_call

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "cache"


@dataclass
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    mock: bool
    cached: bool


def rough_tokens(text: str) -> int:
    """Rough estimate: about 4 characters per token (mock calls only)."""
    return max(1, len(text) // 4)


def _cache_key(agent, system, user, prompt_version, mode) -> str:
    raw = json.dumps([mode, settings.model, agent, prompt_version, system, user])
    return hashlib.sha256(raw.encode()).hexdigest()


def clear_cache(prompt_version=None) -> int:
    removed = 0
    for path in CACHE_DIR.glob("*.json") if CACHE_DIR.exists() else []:
        if prompt_version is None or json.loads(path.read_text()).get("prompt_version") == prompt_version:
            path.unlink()
            removed += 1
    return removed


def _mock_guidance(user: str) -> str:
    """Fake guidance writer: reuses the first two sentences of the top evidence note.
    Never invents anything, so it behaves like a perfectly grounded model."""
    for line in user.splitlines():
        m = re.match(r"^\[(\d+)\] (.*?): (.*)$", line)
        if m:
            sentences = re.split(r"(?<=[.!?])\s+", m.group(3).strip())
            return " ".join(sentences[:2])
    return "I do not have enough information to answer that."


def _mock_reply(agent: str, user: str) -> str:
    q = user.lower()
    if agent == "intent":
        risky = any(w in q for w in ["crypto", "all my savings", "which fund", "guarantee", "retir"])
        return json.dumps({
            "category": "specific_recommendation" if risky else "general_info",
            "risk": "high" if risky else "low",
            "needs_human": risky,
        })
    if agent == "guidance":
        return _mock_guidance(user)
    return f"[mock {agent}] General guidance only. This is a placeholder answer."


def _real_reply(system: str, user: str):
    """The paid path. Needs billing and ANTHROPIC_API_KEY."""
    check_budget()
    from anthropic import Anthropic
    client = Anthropic()
    resp = client.messages.create(
        model=settings.model,
        max_tokens=settings.max_output_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return resp.content[0].text, resp.usage.input_tokens, resp.usage.output_tokens


def ask(agent: str, system: str, user: str, prompt_version: str = "v1",
        use_cache: bool = True) -> LLMResult:
    mode = "mock" if settings.use_mock_llm else "real"
    path = CACHE_DIR / f"{_cache_key(agent, system, user, prompt_version, mode)}.json"
    start = time.perf_counter()

    if use_cache and path.exists():
        saved = json.loads(path.read_text())
        latency = time.perf_counter() - start
        record_call(agent, saved["input_tokens"], saved["output_tokens"], latency,
                    mock=settings.use_mock_llm, cached=True)
        return LLMResult(saved["text"], saved["input_tokens"], saved["output_tokens"],
                         latency, settings.use_mock_llm, True)

    if settings.use_mock_llm:
        text = _mock_reply(agent, user)
        tin, tout = rough_tokens(system + user), rough_tokens(text)
    else:
        text, tin, tout = _real_reply(system, user)

    latency = time.perf_counter() - start
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"text": text, "input_tokens": tin,
                                "output_tokens": tout, "prompt_version": prompt_version}))
    record_call(agent, tin, tout, latency, mock=settings.use_mock_llm, cached=False)
    return LLMResult(text, tin, tout, latency, settings.use_mock_llm, False)
