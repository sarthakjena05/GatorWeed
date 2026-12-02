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
