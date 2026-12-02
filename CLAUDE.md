# GatorWeed: Claude Code project instructions

GatorWeed is a multimedia expert system for identifying four Gainesville lawn weeds
(Dollarweed, Florida betony, Chamberbitter, Crabgrass). UF CIS4930, Fall 2026. Two developers each work
in their own Claude Code session and share this repository on GitHub.

## Authoritative sources (read before changing behaviour)
1. `docs/api_contract.md`: endpoints, JSON shapes, trait IDs, the `PhotoChecker` interface. **Binding.**
2. `docs/milestone2_spec.md`: sanitized Milestone 2 spec (12 rules, CFs, traits, flow, implementation decisions).
   If it disagrees with the code, the spec wins. The original PDF is gitignored (it contains a signed consent form): never commit it.
3. `docs/architecture.md`: class responsibilities.

## Hard constraints
- Stack: Python 3.12, Flask, HTML, CSS, vanilla JavaScript, Pillow, OpenCV, JSON, pytest. Nothing else.
- **No** ML classifiers, external AI APIs, React or other JS frameworks, databases, authentication or paid services.
- Rules decide the species, using traits the user selects. Image processing checks **photo quality only**.
- Forward chaining. Positive CFs combine as `CF = CF1 + CF2 * (1 - CF1)`. A rule fires at most once per session state.
- `unknown` traits fire no rules and never count as negative evidence.
- Photo rules R1–R3 run first. Botanical rules R4–R10 fire from user-selected traits. R12: identified if top CF >= 0.60 **and**
  lead >= 0.15. R11: otherwise ask a follow-up; `unable_to_identify` after 2 follow-up rounds.
- Rules and CFs are provisional team weights (M2). Never call them expert-validated.
- Rules and weed profiles live in `data/*.json`, not hard-coded in Python.
- Keep it simple enough that both students can explain every line in the demo.
- Never fabricate test results, accuracy or timings. Report only numbers produced by running the code.

## Branch ownership (do not edit the other person's files without asking them first)
| Owner | Branch | Files |
|-------|--------|-------|
| Sarthak (backend) | `feature/expert-engine` | `app.py`, `gatorweed/{facts,rules,inference,knowledge_base,explanation,session}.py`, `data/`, `tests/backend/`, `scripts/` |
| Rushil (frontend/multimedia) | `feature/multimedia-ui` | `templates/`, `static/`, `gatorweed/photo_checker.py`, `tests/frontend/`, media attribution |
| Shared (PR to `main`, both approve) | `main` | `docs/api_contract.md`, `CLAUDE.md`, `README.md`, `CONTRIBUTING.md`, `requirements.txt` |

## Git workflow
- Never commit directly to `main` after the initial scaffold; use PRs. Never force-push. Never rewrite shared history.
- `git pull --rebase origin main` into your feature branch regularly.
- Commit messages: imperative mood, e.g. `Add CF combination to InferenceEngine`.
- Never commit secrets, signed consent forms or private contact details.

## Commands
```bash
python -m pip install -r requirements.txt
python app.py                              # http://127.0.0.1:5000
python -m pytest -q                        # all tests
python -m pytest tests/backend -q          # backend only
python -m pytest tests/frontend -q         # photo checker / frontend only
python -m pytest -m "not e2e" -q           # skip end-to-end tests that need the real PhotoChecker
python scripts/run_evaluation.py           # writes results/evaluation_*.json and .md
```

## Testing conventions
- Backend tests use `FakePhotoChecker` (test double). Mark tests that use the real `PhotoChecker` with `@pytest.mark.e2e`.
- Test images go in `tests/frontend/fixtures/`. Generate them in code where possible.
