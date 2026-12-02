"""Rule representation (M2 module M4). Rules are loaded from data/rules.json by KnowledgeBase."""
from __future__ import annotations

from dataclasses import dataclass, field

from .facts import WorkingMemory


@dataclass(frozen=True)
class Rule:
    id: str
    stage: str                      # "photo" (R1-R3), "identify" (R4-R10), "decision" (R11-R12)
    description: str
    conditions: tuple = field(default_factory=tuple)   # ({"fact": ..., "equals": ...}, ...)
    match: str = "all"              # "all" = AND, "any" = OR
    conclusion: str | None = None   # weed id for identify rules
    cf: float | None = None
    action: str | None = None       # message for photo / decision rules
    target: str | None = None       # photo rules: "closeup" | "wide" | "both"
    outcome: str | None = None      # decision rules: "identified" | "inconclusive"

    @classmethod
    def from_dict(cls, d: dict) -> "Rule":
        return cls(
            id=d["id"], stage=d["stage"], description=d["description"],
            conditions=tuple(d.get("conditions", [])), match=d.get("match", "all"),
            conclusion=d.get("conclusion"), cf=d.get("cf"), action=d.get("action"),
            target=d.get("target"), outcome=d.get("outcome"),
        )

    def _condition_met(self, cond: dict, wm: WorkingMemory) -> bool:
        fact = wm.get(cond["fact"])
        return fact is not None and fact.matches(cond)

    def is_satisfied(self, wm: WorkingMemory) -> bool:
        if not self.conditions:
            return False
        results = [self._condition_met(c, wm) for c in self.conditions]
        return all(results) if self.match == "all" else any(results)

    def evidence(self, wm: WorkingMemory) -> dict:
        """The facts that satisfied this rule's conditions."""
        return {c["fact"]: wm.get(c["fact"]).value for c in self.conditions if self._condition_met(c, wm)}

    def missing(self, wm: WorkingMemory) -> list[str]:
        """Conditions with no known value yet (unknown or never answered)."""
        return [c["fact"] for c in self.conditions if wm.get(c["fact"]) is None]

    def is_blocked(self, wm: WorkingMemory) -> bool:
        """An AND rule is blocked when a known fact contradicts one of its conditions."""
        return any(wm.get(c["fact"]) is not None and not self._condition_met(c, wm) for c in self.conditions)

    def fire(self, wm: WorkingMemory, combine) -> dict:
        """Fire once: mark the rule as fired and, for identify rules, combine its CF into the weed's conclusion.

        `combine` is InferenceEngine.combine_cf. Returns a record for the Explanation."""
        wm.fired.add(self.id)
        record = {"rule_id": self.id, "description": self.description, "evidence": self.evidence(wm)}
        if self.stage == "identify":
            before = wm.conclusions.get(self.conclusion, 0.0)
            after = combine(before, self.cf)
            wm.conclusions[self.conclusion] = after
            record.update(conclusion=self.conclusion, cf=self.cf, cf_before=round(before, 3), cf_after=round(after, 3))
        else:
            record.update(action=self.action, target=self.target)
        return record

    def explain(self) -> str:
        joiner = " AND " if self.match == "all" else " OR "
        conds = joiner.join(f"{c['fact']} = {c['equals']}" for c in self.conditions)
        then = f"weed = {self.conclusion} (CF {self.cf})" if self.stage == "identify" else (self.action or "")
        return f"{self.id}: IF {conds} THEN {then}"
