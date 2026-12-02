"""Session (M2 module M5): one user's photos, traits, follow-ups and results. Kept in memory, no database."""
from __future__ import annotations

import datetime
import secrets
import threading

from .facts import UNKNOWN, Fact
from .inference import InferenceEngine
from .knowledge_base import KnowledgeBase, TraitError

ROLES = ("closeup", "wide")
WHOLE_PATCH = "wide_photo_shows_whole_patch"
UNABLE_MESSAGE = ("Unable to identify from the available evidence. Please contact your local UF/IFAS Extension "
                  "office (https://ifas.ufl.edu) for help.")


def parse_photo_date(value) -> datetime.date | None:
    """Accept ISO dates ("2026-07-15"), raw EXIF dates ("2026:07:15 10:00:00") or date objects. Otherwise None."""
    if isinstance(value, datetime.date):
        return value
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.date.fromisoformat(value[:10].replace(":", "-"))
    except ValueError:
        return None


class Session:
    def __init__(self, kb: KnowledgeBase, engine: InferenceEngine, today=datetime.date.today):
        self.kb, self.engine, self.today = kb, engine, today
        self.photo_facts: dict[str, object] = {}
        self.photo_results: dict[str, dict] = {}
        self.whole_patch_answer: str | None = None
        self.traits: dict[str, str] = {}
        self.asked: set[str] = set()
        self.followups_used = 0
        self.pending_followup: dict | None = None
        self.finished = False
        self.last_response: dict | None = None

    # ------------------------------------------------------------ inputs
    def add_photos(self, results: dict[str, dict | None], facts: dict[str, dict], whole_patch: str | None = None) -> dict:
        """Store photo-check results and facts (from PhotoChecker.to_facts) for each role, then run R1-R3."""
        if whole_patch is not None:                  # validate before touching the stored state
            self.kb.validate_trait(WHOLE_PATCH, whole_patch)
            self.whole_patch_answer = whole_patch
        self.photo_results, self.photo_facts = {}, {}
        for role in ROLES:
            if results.get(role) is None:
                self.photo_results[role] = {"role": role, "present": False}
                self.photo_facts[f"{role}_present"] = False
            else:
                self.photo_results[role] = {"present": True, **results[role]}
                self.photo_facts.update(facts.get(role) or {})
                self.photo_facts[f"{role}_present"] = True   # it was uploaded, whatever the checker reported
        ev = self.engine.run(self.build_facts(), photo_only=True)
        return {"photos_valid": ev.photos_ok, "photo_requests": ev.photo_requests,
                "photos": self.photo_results, "season": self.season()}

    def add_traits(self, traits: dict) -> dict:
        """Replace the submitted traits (new identification), reset the follow-ups, and evaluate."""
        self.traits = self.kb.validate_traits(traits)
        self.asked, self.followups_used, self.pending_followup, self.finished = set(), 0, None, False
        return self.step()

    def answer_followup(self, trait: object, value: object) -> dict:
        if self.pending_followup is None:
            raise TraitError("no_active_identification", "There is no follow-up question waiting for an answer.")
        if trait != self.pending_followup["trait"]:
            raise TraitError("unexpected_followup_trait",
                             f"Expected an answer for {self.pending_followup['trait']!r}, got {trait!r}.",
                             {"expected": self.pending_followup["trait"], "got": trait})
        self.kb.validate_trait(trait, value)
        self.traits[trait] = value
        self.asked.add(trait)
        self.followups_used += 1
        return self.step()

    # ------------------------------------------------------------ facts
    def season(self) -> dict:
        """Season from the close-up's photo date, else the wide photo's, else the system clock (M2 section 1.3)."""
        for role in ROLES:
            date = parse_photo_date(self.photo_facts.get(f"{role}_date"))
            if date is not None:
                source = "photo_date"
                break
        else:
            date, source = self.today(), "system_clock"
        value = "summer" if date.month in self.kb.settings["summer_months"] else "other"
        return {"value": value, "source": source, "date": date.isoformat()}

    def build_facts(self) -> list[Fact]:
        facts = []
        for name, value in self.photo_facts.items():
            if name.endswith(("_present", "_size_ok", "_sharp", "_exposure_ok")):
                facts.append(Fact(name, value, source="photo_checker"))
        for role in ROLES:                           # no photos uploaded at all -> R1 and R2 fire
            if f"{role}_present" not in self.photo_facts:
                facts.append(Fact(f"{role}_present", False, source="system"))
        traits = dict(self.traits)
        if traits.get(WHOLE_PATCH) is None and self.whole_patch_answer is not None:
            traits[WHOLE_PATCH] = self.whole_patch_answer
        if traits.get("season") in (None, ""):      # automatic season unless the user corrected it
            s = self.season()
            facts.append(Fact("season", s["value"], source=s["source"]))
            traits.pop("season", None)
        for name, value in traits.items():
            facts.append(Fact(name, value, source="user"))
        return facts

    # ------------------------------------------------------------ evaluation
    def step(self) -> dict:
        """Run the engine on the current facts and turn the result into an Identification response."""
        facts = self.build_facts()
        ev = self.engine.run(facts)
        ex = ev.explanation
        status, result, followup, reference = None, None, None, None
        self.pending_followup = None

        if not ev.photos_ok:
            status = "photo_retake"
        elif ev.conclusive:
            status, self.finished = "identified", True
            weed_id, cf = ev.candidates[0]
            prof = self.kb.get_profile(weed_id)
            result = {"weed_id": weed_id, "common_name": prof.common_name,
                      "scientific_name": prof.scientific_name, "certainty": round(cf, 3)}
            reference = prof.to_dict()
        else:
            max_f = int(self.kb.settings["max_followups"])
            remaining = max_f - self.followups_used
            q = self.engine.next_question(ev, self.asked, remaining) if remaining > 0 else None
            if q is not None:
                status, followup = "needs_followup", q
                self.pending_followup = q
                ex.note(f"R11: asking about {q['trait']} ({q['reason']}) "
                        f"Follow-up {self.followups_used + 1} of {max_f}.")
            else:
                status, self.finished = "unable_to_identify", True
                why = (f"{self.followups_used} follow-up rounds used" if remaining <= 0
                       else "no remaining question could complete an identification rule")
                ex.note(f"R11: still inconclusive ({why}). {UNABLE_MESSAGE}")
                ex.summary = UNABLE_MESSAGE

        if status == "needs_followup":
            ex.summary = f"{ex.summary} GatorWeed needs one more answer."

        names = self.kb.profiles
        response = {
            "status": status,
            "attempt": self.followups_used + 1,
            "followups_used": self.followups_used,
            "max_followups": int(self.kb.settings["max_followups"]),
            "result": result,
            "photo_requests": ev.photo_requests,
            "candidates": [{"weed_id": w, "common_name": names[w].common_name, "certainty": round(cf, 3)}
                           for w, cf in ev.candidates] if ev.candidates else [],
            "followup": followup,
            "explanation": ex.to_dict(
                facts=[f.to_dict() for f in facts if f.value != UNKNOWN],
                unknown_traits=self.unknown_traits(),
            ),
            "reference": reference,
        }
        self.last_response = response
        return response

    def unknown_traits(self) -> list[str]:
        return [t for t in self.kb.traits if t != WHOLE_PATCH and self.traits.get(t, UNKNOWN) == UNKNOWN
                and not (t == "season" and t not in self.traits)]

    def result(self) -> dict | None:
        return self.last_response


class SessionStore:
    """In-memory map: session id -> Session. Thread-safe enough for the Flask development server."""

    MAX_SESSIONS = 500                     # oldest sessions are dropped beyond this (memory bound)

    def __init__(self, kb: KnowledgeBase, engine: InferenceEngine, today=datetime.date.today):
        self.kb, self.engine, self.today = kb, engine, today
        self._sessions: dict[str, Session] = {}   # insertion-ordered: oldest first
        self._lock = threading.Lock()

    def get(self, sid: str | None) -> tuple[str, Session]:
        with self._lock:
            if not sid or sid not in self._sessions:
                sid = secrets.token_urlsafe(16)
                self._sessions[sid] = Session(self.kb, self.engine, self.today)
                while len(self._sessions) > self.MAX_SESSIONS:
                    self._sessions.pop(next(iter(self._sessions)))
            else:
                self._sessions[sid] = self._sessions.pop(sid)   # mark as most recently used
            return sid, self._sessions[sid]

    def reset(self, sid: str | None) -> None:
        with self._lock:
            self._sessions.pop(sid, None)

    def __len__(self) -> int:
        return len(self._sessions)
