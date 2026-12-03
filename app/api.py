"""api.py - FastAPI front door. Run with: uvicorn app.api:app --reload"""
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from app.config import settings
from app.demo_limits import allow_and_count, code_ok
from app.pipeline import run_pipeline

app = FastAPI(title="Investment Guidance Agent", version="0.1")


class AskRequest(BaseModel):
    question: str
    access_code: str = ""


class AskResponse(BaseModel):
    decision: str
    answer: str
    reason: str
    confidence: float
    mock_llm: bool
    trace: list[str]


@app.get("/health")
def health():
    return {"status": "ok", "mock_llm": settings.use_mock_llm}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, request: Request):
    if not code_ok(req.access_code):
        raise HTTPException(status_code=401, detail="Invalid access code")
    visitor = request.client.host if request.client else "unknown"
    allowed, message = allow_and_count(visitor)
    if not allowed:
        raise HTTPException(status_code=429, detail=message)

    state = run_pipeline(req.question)
    return AskResponse(
        decision=state.decision.value,
        answer=state.final_answer or "",
        reason=state.reason or "",
        confidence=state.confidence,
        mock_llm=settings.use_mock_llm,
        trace=[f"{t.agent}: {t.note}" for t in state.trace],
    )
