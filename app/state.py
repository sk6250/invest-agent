"""state.py - the session memory that travels through all agents."""
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Risk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Decision(str, Enum):
    PASS = "PASS"
    ESCALATE = "ESCALATE"


class Intent(BaseModel):
    """Written by agent 1 (Intent)."""
    category: str
    risk: Risk = Risk.LOW
    needs_human: bool = False


class Evidence(BaseModel):
    """One retrieved chunk, written by agent 2 (RAG)."""
    source: str
    text: str
    score: float = Field(ge=0, le=1)


class StepLog(BaseModel):
    """One line in the audit trail."""
    agent: str
    note: str
    tokens: int = 0


class SessionState(BaseModel):
    """The patient file. One object per customer question."""
    question: str
    intent: Optional[Intent] = None
    evidence: list[Evidence] = []
    draft: Optional[str] = None
    compliance_flags: list[str] = []
    retries: int = 0
    confidence: float = Field(default=0.0, ge=0, le=1)
    decision: Optional[Decision] = None
    reason: Optional[str] = None
    final_answer: Optional[str] = None
    trace: list[StepLog] = []

    def log(self, agent: str, note: str, tokens: int = 0) -> None:
        self.trace.append(StepLog(agent=agent, note=note, tokens=tokens))


if __name__ == "__main__":
    s = SessionState(question="What is a stocks and shares ISA?")
    s.intent = Intent(category="general_info", risk=Risk.LOW)
    s.log("intent", "classified as general_info, low risk")
    print(s.model_dump_json(indent=2))

    print("\n--- Validation test (this should fail on purpose) ---")
    try:
        Evidence(source="test", text="x", score=1.7)
    except Exception as e:
        print("Rejected bad data:", type(e).__name__)
