"""KnowledgeBase and WeedProfile (M2 module M3): rules, traits and weed profiles loaded from JSON."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .facts import UNKNOWN
from .rules import Rule

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PHOTO_FACTS = {f"{role}_{suffix}" for role in ("closeup", "wide")
               for suffix in ("present", "size_ok", "sharp", "exposure_ok")}


class TraitError(ValueError):
    """Invalid trait input. `code` matches the API contract error codes."""

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code, self.message, self.details = code, message, details or {}


@dataclass
class WeedProfile:
    id: str
    common_name: str
    scientific_name: str
    type_season: str
    key_traits: str
    growth_habit: str
    images: list = field(default_factory=list)
    rules: list = field(default_factory=list)   # ids of the rules that conclude this weed

    def traits(self) -> dict:
        return {"type_season": self.type_season, "key_traits": self.key_traits, "growth_habit": self.growth_habit}

    def reference_images(self) -> list:
        return list(self.images)

    def to_dict(self) -> dict:
        return {"id": self.id, "common_name": self.common_name, "scientific_name": self.scientific_name,
                **self.traits(), "images": self.reference_images(), "rules": list(self.rules)}


class KnowledgeBase:
    def __init__(self, data_dir: Path | str = DATA_DIR):
        self.data_dir = Path(data_dir)
        self.rules: list[Rule] = []
        self.settings: dict = {}
        self.traits: dict[str, dict] = {}
        self.profiles: dict[str, WeedProfile] = {}

    def load(self) -> "KnowledgeBase":
        read = lambda name: json.loads((self.data_dir / name).read_text(encoding="utf-8"))
        rules_doc = read("rules.json")
        self.settings = rules_doc["settings"]
        self.rules = [Rule.from_dict(r) for r in rules_doc["rules"]]
        self.traits = {t["id"]: t for t in read("traits.json")["traits"]}
        self.profiles = {}
        for w in read("weeds.json")["weeds"]:
            rule_ids = [r.id for r in self.rules if r.conclusion == w["id"]]
            self.profiles[w["id"]] = WeedProfile(rules=rule_ids, **w)
        self.validate()
        return self

    def validate(self) -> None:
        """Check that every rule refers to real traits, allowed values and known weeds. Raises ValueError."""
        errors = []
        ids = [r.id for r in self.rules]
        if len(ids) != len(set(ids)):
            errors.append("duplicate rule ids")
        for r in self.rules:
            if r.stage == "identify":
                if r.conclusion not in self.profiles:
                    errors.append(f"{r.id}: unknown weed {r.conclusion}")
                if not (r.cf is not None and 0 < r.cf <= 1):
                    errors.append(f"{r.id}: CF must be in (0, 1]")
            for c in r.conditions:
                name = c["fact"]
                if name in PHOTO_FACTS:
                    continue
                if name not in self.traits:
                    errors.append(f"{r.id}: unknown trait {name}")
                elif c["equals"] not in self.allowed_values(name):
                    errors.append(f"{r.id}: value {c['equals']!r} not allowed for {name}")
        if errors:
            raise ValueError("Invalid knowledge base: " + "; ".join(errors))

    # ---- lookups ----
    def get_profile(self, weed_id: str) -> WeedProfile | None:
        return self.profiles.get(weed_id)

    def rules_for(self, stage: str) -> list[Rule]:
        return [r for r in self.rules if r.stage == stage]

    def rule(self, rule_id: str) -> Rule:
        return next(r for r in self.rules if r.id == rule_id)

    def allowed_values(self, trait_id: str) -> list[str]:
        t = self.traits[trait_id]
        values = [v["value"] for v in t["allowed_values"]]
        return values + [UNKNOWN] if t.get("allow_unknown", True) else values

    def trait_schema(self, trait_id: str) -> dict:
        t = dict(self.traits[trait_id])
        if t.get("allow_unknown", True):
            t["allowed_values"] = t["allowed_values"] + [{"value": UNKNOWN, "label": t.get("unknown_label", "Unknown")}]
        return t

    def validate_trait(self, trait_id: object, value: object) -> None:
        if not isinstance(trait_id, str) or trait_id not in self.traits:
            raise TraitError("unknown_trait", f"Unknown trait: {trait_id!r}", {"trait": trait_id})
        if value not in self.allowed_values(trait_id):
            raise TraitError("invalid_trait_value", f"Value {value!r} is not allowed for {trait_id}",
                             {"trait": trait_id, "value": value, "allowed": self.allowed_values(trait_id)})

    def validate_traits(self, traits: object) -> dict:
        if not isinstance(traits, dict):
            raise TraitError("invalid_json", "'traits' must be a JSON object of trait id -> value")
        for k, v in traits.items():
            self.validate_trait(k, v)
        return dict(traits)
