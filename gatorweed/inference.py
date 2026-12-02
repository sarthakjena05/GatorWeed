"""InferenceEngine (M2 module M4): forward chaining over R1-R10, CF combination, R11/R12 decision, follow-up choice."""
from __future__ import annotations

from dataclasses import dataclass, field

from .explanation import Explanation
from .facts import Fact, WorkingMemory
from .knowledge_base import KnowledgeBase


@dataclass
class Evaluation:
    """Everything one run of the engine produced."""

    wm: WorkingMemory
    explanation: Explanation
    photo_requests: list = field(default_factory=list)
    candidates: list = field(default_factory=list)      # [(weed_id, cf)] sorted, highest first
    conclusive: bool = False
    top_cf: float = 0.0
    lead: float = 0.0

    @property
    def photos_ok(self) -> bool:
        return not self.photo_requests


class InferenceEngine:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self.threshold = float(kb.settings["cf_threshold"])
        self.min_lead = float(kb.settings["min_lead"])

    @staticmethod
    def combine_cf(cf1: float, cf2: float) -> float:
        """Combine two positive certainty factors: CF = CF1 + CF2 * (1 - CF1)."""
        return cf1 + cf2 * (1 - cf1)

    # ------------------------------------------------------------------ run
    def run(self, facts: list[Fact], photo_only: bool = False) -> Evaluation:
        """Fresh working memory every call, so re-running never fires a rule twice or inflates a CF."""
        wm = WorkingMemory()
        for f in facts:
            wm.add(f)
        ev = Evaluation(wm=wm, explanation=Explanation())

        # Stage 1: photo checks R1-R3
        for rule in self.kb.rules_for("photo"):
            if rule.is_satisfied(wm):
                rec = rule.fire(wm, self.combine_cf)
                ev.explanation.record(rec)
                ev.photo_requests.append({"rule_id": rule.id, "target": rule.target, "message": rule.action})
        if ev.photo_requests:
            ev.explanation.summary = "A photo needs to be retaken before the weed can be identified."
            return ev
        ev.explanation.note("R1-R3: both photos passed the quality checks.")
        if photo_only:
            return ev

        # Stage 2: forward chaining over the identification rules R4-R10
        self._forward_chain(wm, ev.explanation)

        # Stage 3: decision R11 / R12
        ev.candidates, ev.top_cf, ev.lead, ev.conclusive = self.best_match(wm)
        self._record_decision(ev)
        return ev

    def _forward_chain(self, wm: WorkingMemory, explanation: Explanation) -> None:
        rules = self.kb.rules_for("identify")
        changed = True
        while changed:                              # repeat until no new rule can fire
            changed = False
            for rule in rules:
                if rule.id in wm.fired:             # a rule fires at most once
                    continue
                if rule.is_satisfied(wm):
                    explanation.record(rule.fire(wm, self.combine_cf))
                    changed = True
        if not wm.fired - {r.id for r in self.kb.rules_for("photo")}:
            explanation.note("No identification rule (R4-R10) had all of its conditions met.")

    def best_match(self, wm: WorkingMemory):
        order = list(self.kb.profiles)
        cands = sorted(((w, wm.conclusions.get(w, 0.0)) for w in order), key=lambda x: -x[1])
        top = cands[0][1]
        lead = top - cands[1][1]
        conclusive = round(top, 6) >= self.threshold and round(lead, 6) >= self.min_lead
        return cands, top, lead, conclusive

    def _record_decision(self, ev: Evaluation) -> None:
        ex, top_id = ev.explanation, ev.candidates[0][0]
        name = self.kb.get_profile(top_id).common_name
        if ev.conclusive:
            ex.decision_rule = "R12"
            reason = (f"Highest CF {ev.top_cf:.2f} >= {self.threshold:.2f} and lead {ev.lead:.2f} >= {self.min_lead:.2f}.")
            ex.summary = f"{name} identified with certainty {ev.top_cf:.2f} (R12)."
        else:
            ex.decision_rule = "R11"
            if round(ev.top_cf, 6) < self.threshold:
                reason = f"Highest CF {ev.top_cf:.2f} is below {self.threshold:.2f}."
            else:
                runner = self.kb.get_profile(ev.candidates[1][0]).common_name
                reason = (f"{name} ({ev.top_cf:.2f}) leads {runner} ({ev.candidates[1][1]:.2f}) by only "
                          f"{ev.lead:.2f}, less than {self.min_lead:.2f}.")
            ex.summary = "The evidence is not yet conclusive (R11)."
        ex.note(f"{ex.decision_rule}: {reason}")
        ex.decision = {"threshold": self.threshold, "min_lead": self.min_lead,
                       "top_certainty": round(ev.top_cf, 3), "lead": round(ev.lead, 3), "reason": reason}

    # ------------------------------------------------------------ follow-up
    def _ask_when_ok(self, trait_id: str, wm: WorkingMemory) -> bool:
        cond = self.kb.traits[trait_id].get("ask_when") or {}
        return all(wm.has(k, v) for k, v in cond.items())

    def next_question(self, ev: Evaluation, asked: set[str], remaining: int) -> dict | None:
        """Pick the unanswered trait that best separates the top candidates (R11).

        Consider identify rules that have not fired and are not contradicted by a known fact, and that could still
        be completed with the follow-up rounds left. Prefer rules for the current top-two candidates (CF > 0), then
        the fewest missing conditions, then the higher CF. Ask that rule's first askable missing trait."""
        wm = ev.wm
        top_two = {w for w, cf in ev.candidates[:2] if cf > 0}
        options = []
        for idx, rule in enumerate(self.kb.rules_for("identify")):
            if rule.id in wm.fired or rule.is_blocked(wm):
                continue
            missing = rule.missing(wm)
            if not missing or len(missing) > remaining or any(t in asked for t in missing):
                continue
            askable = [t for t in missing if self._ask_when_ok(t, wm)]
            if not askable:
                continue
            key = (0 if rule.conclusion in top_two else 1, len(missing), -rule.cf, idx)
            options.append((key, rule, askable[0]))
        if not options:
            return None
        _, rule, trait_id = min(options, key=lambda o: o[0])
        schema = self.kb.trait_schema(trait_id)
        return {
            "trait": trait_id, "target_rule": rule.id, "target_weed": rule.conclusion,
            "reason": f"Answering this could complete rule {rule.id} ({rule.conclusion}).",
            "question": schema["question"], "help": schema.get("help", ""),
            "allowed_values": schema["allowed_values"],
        }
