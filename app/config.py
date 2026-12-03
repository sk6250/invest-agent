"""config.py - the project's rulebook. Every limit lives here."""
from dataclasses import dataclass


@dataclass(frozen=True)  # frozen = settings can't be changed by accident
class Settings:
    # GOAL (from your slide's business goal)
    goal: str = (
        "Give bounded, evidence-grounded investment guidance to UK retail "
        "customers; escalate regulated or high-risk cases to a human."
    )

    # MODEL
    model: str = "claude-haiku-5-5"   # confirm exact name before first paid call
    use_mock_llm: bool = True         # True = free fake LLM, False = real Claude
    max_output_tokens: int = 300      # cost guard on every call

    # BUDGET GUARDS
    budget_usd: float = 5.0           # credit you buy
    spend_cap_usd: float = 4.0        # workspace limit in the Console
    max_calls_per_day: int = 150      # hard counter in code

    # AGENT LOOP LIMITS
    max_compliance_retries: int = 2   # reflection loop can never run forever

    # INPUT GUARD
    max_question_chars: int = 500

    # LIVE DEMO LIMITS
    demo_questions_per_visitor: int = 5
    demo_questions_per_day: int = 30


settings = Settings()


if __name__ == "__main__":
    for name, value in settings.__dict__.items():
        print(f"{name:28} {value}")