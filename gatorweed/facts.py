"""Fact and WorkingMemory (M2 module M4: shared expert-system core)."""
from __future__ import annotations

from dataclasses import dataclass, field

UNKNOWN = "unknown"


@dataclass(frozen=True)
class Fact:
    """One piece of evidence, e.g. leaf_type = round (source "user") or closeup_sharp = False (source "photo_checker")."""

    name: str
    value: object
    cf: float = 1.0
    source: str = "user"

    def matches(self, condition: dict) -> bool:
        """True when this fact satisfies a rule condition such as {"fact": "leaf_type", "equals": "round"}."""
        return self.name == condition["fact"] and self.value == condition["equals"]

    def to_dict(self) -> dict:
        return {"name": self.name, "value": self.value, "source": self.source}


@dataclass
class WorkingMemory:
    """The current facts, the weed conclusions with their combined CFs, and the rules already fired."""

    facts: dict[str, Fact] = field(default_factory=dict)
    conclusions: dict[str, float] = field(default_factory=dict)
    fired: set[str] = field(default_factory=set)

    def add(self, fact: Fact) -> None:
        """Add a fact. Unknown values are never stored, so they can neither satisfy nor contradict a rule."""
        if fact.value == UNKNOWN or fact.value is None:
            return
        self.facts[fact.name] = fact

    def get(self, name: str) -> Fact | None:
        return self.facts.get(name)

    def has(self, name: str, value: object = None) -> bool:
        fact = self.facts.get(name)
        if fact is None:
            return False
        return value is None or fact.value == value
