# Architecture

```
Browser (templates/index.html + static/js, vanilla JS)
   |  JSON / multipart over HTTP (docs/api_contract.md)
Flask app.py  ──>  Session (session.py, in-memory store keyed by cookie id)
   |                   |
   |            PhotoChecker (photo_checker.py: Pillow + OpenCV quality checks) ──> Photo facts
   v
InferenceEngine (inference.py, forward chaining + CF combination)
   ├─ WorkingMemory / Fact   (facts.py)
   ├─ Rule                   (rules.py, loaded from data/rules.json)
   ├─ KnowledgeBase / WeedProfile (knowledge_base.py, data/weeds.json, data/traits.json)
   └─ Explanation            (explanation.py)
```

| Class | Module | Responsibility |
|-------|--------|----------------|
| `Fact` | facts.py | name, value, certainty and source of a single piece of evidence |
| `WorkingMemory` | facts.py | the current facts, plus the set of rules already fired (stops CF inflation) |
| `Rule` | rules.py | conditions → conclusion with a CF; `matches(wm)` |
| `KnowledgeBase` | knowledge_base.py | loads rules, traits and weed profiles from JSON |
| `WeedProfile` | knowledge_base.py | reference data for one species |
| `InferenceEngine` | inference.py | forward chaining, CF combination, threshold/lead decision, follow-up selection |
| `Explanation` | explanation.py | structured trace of fired rules, evidence and the reason for the decision |
| `Photo`, `PhotoChecker` | photo_checker.py | quality validation of the close-up and wide photos |
| `Session` | session.py | per-user state: photos, traits, attempts, last outcome |

## Request flow (implemented on feature/expert-engine)
1. `POST /api/photos/validate`: `PhotoChecker.check()` and `to_facts()` for each photo, then `Session.add_photos()`, which runs
   the photo stage only (R1–R3) and derives the season (photo EXIF date, else the server date).
2. `POST /api/identify`: `Session.add_traits()` validates the traits against `data/traits.json`, then `Session.step()`.
3. `Session.step()` builds the facts (photo facts, season, user traits; unknown values are dropped) and calls
   `InferenceEngine.run()`, which uses a fresh `WorkingMemory` each time:
   R1–R3 → forward chaining over R4–R10 (each rule fires at most once, CFs combined) → `best_match()` → R11 or R12.
4. On R11, `InferenceEngine.next_question()` picks the unanswered trait that could complete a rule for the top
   candidates. After 2 follow-up rounds, or when no useful question remains, the result is `unable_to_identify`.
5. `POST /api/followup`: `Session.answer_followup()` → `step()` again.
