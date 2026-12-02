"""Explanation: the "Why?" trace of an evaluation (M2 module M4)."""
from __future__ import annotations


class Explanation:
    def __init__(self) -> None:
        self.fired_rules: list[dict] = []
        self.steps: list[str] = []
        self.decision_rule: str | None = None
        self.decision: dict = {}
        self.summary: str = ""

    def record(self, record: dict) -> None:
        """Record a fired rule (the dict returned by Rule.fire) and a plain-language step."""
        self.fired_rules.append(record)
        ev = ", ".join(f"{k} = {v}" for k, v in record.get("evidence", {}).items())
        if "conclusion" in record:
            self.steps.append(
                f"{record['rule_id']} fired ({ev}): supports {record['conclusion']} with CF {record['cf']}; "
                f"combined CF {record['cf_before']:.2f} -> {record['cf_after']:.2f}."
            )
        else:
            self.steps.append(f"{record['rule_id']} fired ({ev}): {record['action']}")

    def note(self, text: str) -> None:
        self.steps.append(text)

    def as_text(self) -> str:
        return "\n".join([self.summary, *self.steps]).strip()

    def to_dict(self, facts: list[dict], unknown_traits: list[str]) -> dict:
        return {
            "summary": self.summary,
            "steps": list(self.steps),
            "fired_rules": list(self.fired_rules),
            "decision_rule": self.decision_rule,
            "facts": facts,
            "unknown_traits": unknown_traits,
            "decision": dict(self.decision),
        }
