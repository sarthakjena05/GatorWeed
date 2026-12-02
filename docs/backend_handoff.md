# Backend technical handoff (for the report and demo)

Status as of 2 Dec 2026. The backend (expert system and API) is merged into `main` (`de5ae8a`, PR #1). The frontend,
multimedia and the real `PhotoChecker` come from `feature/multimedia-ui` and are **not merged yet**. Every number
below comes from files in `results/`, so cite those files rather than this summary if they are regenerated.

Specs this implements: `docs/milestone2_spec.md` (sanitized M2) and `docs/api_contract.md` (v0.2).

## 1. Architecture

| M2 module | Code | Classes |
|-----------|------|---------|
| M1 User Interface | `templates/`, `static/` (Rushil) | (not merged yet) |
| M2 Image Quality | `gatorweed/photo_checker.py` (Rushil) | `Photo`, `PhotoChecker` (interface only on `main`) |
| M3 Knowledge Base | `data/rules.json`, `data/traits.json`, `data/weeds.json`, `gatorweed/knowledge_base.py` | `KnowledgeBase`, `WeedProfile` |
| M4 Inference Engine | `gatorweed/facts.py`, `rules.py`, `inference.py`, `explanation.py` | `Fact`, `WorkingMemory`, `Rule`, `InferenceEngine`, `Explanation` |
| M5 Web Controller | `app.py`, `gatorweed/session.py` | `Session`, `SessionStore` |

All ten M2 classes exist, with the M2 method names (e.g. `Fact.matches`, `WorkingMemory.add/get/has`,
`Rule.is_satisfied/fire/explain`, `InferenceEngine.run/combine_cf/best_match/next_question`,
`Explanation.record/as_text`, `KnowledgeBase.load/validate/get_profile`, `WeedProfile.traits/reference_images`,
`Session.add_photos/add_traits/step/result`).

**Request flow**
1. `POST /api/photos/validate` → `PhotoChecker.check()` and `to_facts()` for each photo → `Session.add_photos()` runs **R1–R3 only**
   and derives the season (photo EXIF date, else server date).
2. `POST /api/identify` → traits validated against `data/traits.json` → `Session.step()`.
3. `Session.step()` builds the facts (photo facts, season, user traits; `unknown` values are dropped) → `InferenceEngine.run()`
   on a **fresh** `WorkingMemory`: R1–R3 → forward chaining R4–R10 → `best_match()` → R12 (identified) or R11.
4. R11 → `next_question()` picks a follow-up → `POST /api/followup` → `step()` again.
   The result is `unable_to_identify` after 2 follow-up rounds, or earlier if no question can help.
5. `POST /api/reset` deletes the session. `GET /api/traits` and `GET /api/weeds` serve the JSON knowledge.

Endpoints: `GET /`, `GET /api/traits`, `POST /api/photos/validate`, `POST /api/identify`, `POST /api/followup`,
`GET /api/weeds` (+ `/api/weeds/<id>`), `POST /api/reset`. Response statuses: `photo_retake`, `identified`,
`needs_followup`, `unable_to_identify`.

Tech: Python 3.12, Flask, JSON, pytest (backend). There is no database, ML model or external API.

## 2. Rule logic (exactly as in M2)

| Rule | IF | THEN | CF |
|------|----|------|----|
| R1 | close-up missing OR blurry OR short side < 640 px | retake close-up | – |
| R2 | wide missing OR user says wide photo does not show the whole patch | retake wide | – |
| R3 | either photo too dark or washed out | retake in even light | – |
| R4 | leaf_type = narrow_grass_blade AND seedhead = finger_like_spikes | crabgrass | 0.95 |
| R5 | leaf_type = narrow_grass_blade AND growth_habit = low_spreading_clump AND season = summer | crabgrass | 0.70 |
| R6 | leaf_type = round AND leaf_stalk_attachment = center AND leaf_edge = scalloped | dollarweed | 0.95 |
| R7 | leaf_type = round AND growth_habit = creeping AND site_moisture = wet_or_irrigated | dollarweed | 0.75 |
| R8 | stem_shape = square AND leaf_arrangement = opposite AND leaf_edge = toothed | Florida betony | 0.80 |
| R9 | stem_shape = square AND underground_parts = white_segmented_tubers | Florida betony | 0.90 |
| R10 | leaf_type = small_leaflets_two_rows AND growth_habit = upright AND seed_capsules_under_branch = yes | chamberbitter | 0.95 |
| R11 | top CF < 0.60 OR lead < 0.15 | follow-up question; after 2 rounds, "Unable to identify" + UF/IFAS referral | – |
| R12 | top CF ≥ 0.60 AND lead ≥ 0.15 | report the match, its CF, reference images and the "why" | – |

- **CF combination** (same weed): `CF = CF1 + CF2 × (1 − CF1)`. Worked examples from the tests: R8 + R9 gives 0.80 + 0.90 × 0.20 = **0.98**;
  R6 + R7 gives **0.9875**; R4 + R5 gives **0.985**.
- **Lead** = top CF − second CF. Comparisons are rounded to 6 decimals, so a lead of exactly 0.15 (0.95 vs 0.80) counts as identified.
- **No inflation:** a rule fires at most once per run (`WorkingMemory.fired`), and every run starts from fresh working memory,
  so submitting the same answers twice gives the same CF (tested).
- **Unknown** answers are never stored as facts. They cannot satisfy or contradict a rule, so they are never negative evidence (tested).
- **Photo rules first:** if R1–R3 fire, the botanical rules do not run (status `photo_retake`).
- **Follow-up selection** (`InferenceEngine.next_question`): from the R4–R10 rules that have not fired and are not contradicted, keep those that can be
  completed within the remaining rounds using traits not yet asked. Prefer rules for the current top-two candidates (CF > 0), then the fewest
  missing conditions, then the higher CF, and ask the first missing trait whose `ask_when` condition holds. Example: round + scalloped →
  asks leaf-stalk attachment (completes R6). Small leaflets + upright → asks for seed capsules (R10).
- The **explanation** returned on every result lists the fired rules (with evidence and CF before/after), the facts with their source
  (`user`, `photo_checker`, `system_clock`, `photo_date`), the unknown traits, R11/R12, and a plain-language reason.

## 3. Implementation decisions (M2 gave no number; all configurable)

| Item | Decision | Where |
|------|----------|-------|
| Blur | Variance of the Laplacian after scaling the short side to 640 px; fail below 100 | `PhotoChecker` constants (Rushil) |
| Dark / washed out | Mean grey level must be within [40, 220] | `PhotoChecker` constants (Rushil) |
| Summer | June–August, from the photo's EXIF date, else the server date; the user can override | `data/rules.json` `summer_months` |
| "Two inconclusive attempts" | At most 2 follow-up rounds after the first evaluation (3 evaluations in total) | `settings.max_followups` |
| Early stop | `unable_to_identify` as soon as no unanswered trait could complete a rule | `next_question()` |
| Wide-photo blur and size | Measured, but they do not trigger R1–R3 (M2 R1 applies to the close-up only) | `data/rules.json` |
| Sessions | In memory, keyed by a signed cookie; at most 500 sessions (least recently used dropped); cleared on restart | `session.py` |
| Uploads | JPEG, PNG or WebP only; at most 10 MB per request | `app.py` |

## 4. Testing and results (actual runs)

Run: `python -m pytest -q`, `python scripts/record_test_results.py` and `python scripts/run_evaluation.py`.

**pytest:** **102 passed, 1 skipped** on `main` after the merge (Windows 11, Python 3.12.10, pytest 9.2.0).
Log: `results/pytest_backend_latest.txt`.

| File | Tests | What it covers |
|------|-------|----------------|
| `test_core.py` | 7 | Fact/WorkingMemory, AND/OR rules, all 12 rules and CFs match M2, CF formula, KB validation, trait validation |
| `test_inference.py` | 30 | each of R4–R10 fires alone from questionnaire values; four species; R8+R9, R6+R7, R4+R5 combination; no re-fire/inflation; unknowns; low CF; conflicting evidence; insufficient lead; 0.15 boundary; photo facts → R1/R2/R3 |
| `test_session_followup.py` | 16 | full checklist → follow-up → result for all four weeds; `ask_when`; unable after 2 follow-ups; early stop; wrong follow-up trait; season from clock, photo date and user override; explanation structure |
| `test_api.py` | 48 | all endpoints over HTTP; photo-rule paths; session persistence and isolation; reset; invalid JSON/trait/value/media type; 413; 404/405; fuzzed inputs never return 500; review regressions |
| `test_scaffold.py` | 1 | traits endpoint shape |
| `test_e2e_real_photochecker.py` | skipped | **real** PhotoChecker + Flask + engine; runs once `feature/multimedia-ui` is merged |

**Mocked vs real:** every backend test that uploads photos uses `FakePhotoChecker` (a test double in `tests/backend/fakes.py`) or
injects photo facts directly. **No real image processing has been tested in this branch yet.** Only the `e2e`-marked tests are
end-to-end, and they are currently skipped.

**Scenario evaluation:** `results/evaluation_latest.md` / `.json`, **23/23 passed**.
Categories: species 7, photo 5, multiple rules 3, unknown 2, separation 2, follow-up 2, conflict 1, low confidence 1.
Each row records the expected and actual outcome, fired rules, candidate CFs, the follow-ups asked, and the time.
Part A uses injected photo facts. Part B (real PhotoChecker on generated images) is recorded as **skipped**.
The committed file is labelled `82055a0+uncommitted`. The code is identical to `main`, and "uncommitted" refers only to the
pytest log written just before the run. A rerun on `main` after the merge also gave 23/23.

## 5. Performance (measured on the dev laptop, Windows 11, Python 3.12.10)

- Rule-engine scenario time (whole scenario including follow-ups, Session level, median of 50 repeats each):
  **0.017–0.161 ms per scenario** (median 0.046 ms). The slowest single run in 23 × 50 was 0.249 ms
  (`results/evaluation_latest.json`).
- `POST /api/identify` through the Flask test client (no network), 500 requests: **median 0.469 ms, p95 1.044 ms,
  max 9.0 ms**. This was measured once in the terminal and is not saved in `results/`. Re-measure it if you cite it.
- **Not measured yet:** real photo-checking time (OpenCV/Pillow) and browser end-to-end latency. Both need the merged frontend.

## 6. Limitations (please state these honestly)

- **CFs and thresholds are provisional team weights** (M2 says so). There is no record that expert feedback on the rules has been
  received, so do not call them expert-validated.
- The evaluation scenarios were **constructed from the rule table**. They show the implementation behaves as designed; they are **not
  an accuracy measurement** on real weeds or field photos. No real photo dataset has been evaluated.
- Only positive evidence is used (M2 design). A contradicting trait blocks a rule but never lowers a weed's CF.
- Some inputs cannot reach any rule (e.g. `leaf_type = other`, `leaf_edge = smooth`). By design these end in `unable_to_identify`.
- R11 is implemented as **questions only**. M2 also mentions "or request the photo that best separates", but there is no rule that requests a specific
  extra photo (e.g. the underside of a branch).
- Wide-photo sharpness is not enforced (it follows M2 R1). Photos must be JPEG, PNG or WebP, so iPhone **HEIC is rejected**.
- Sessions are in memory with a single process. A restart loses sessions. There are no accounts, which is fine for a prototype.
- Reference images in `data/weeds.json` point to `static/images/<weed>/closeup.jpg` and `wide.jpg`, which Rushil supplies.

## 7. Security and robustness review of PR #1 (fixed before merge)

- An EXIF-style photo date (`2026:07:15 10:00:00`) caused a 500 → now parsed, with a fallback to the clock.
- If `to_facts()` omitted `<role>_present`, an uploaded photo was treated as missing → it is now always marked present.
- A hard-coded Flask secret key → now random per process (or `GATORWEED_SECRET_KEY`), with HttpOnly and SameSite=Lax cookies.
- The Werkzeug debugger was on by default → now off unless `GATORWEED_DEBUG=1`, bound to 127.0.0.1.
- The session store had no limit → now capped at 500. An invalid whole-patch answer no longer clears stored photos.
- The saved pytest log contained local paths → `scripts/record_test_results.py` now strips them.
- No PDFs, consent forms, contact details or credentials are in `main`.

## 8. Remaining integration steps (not done)
1. Rushil pushes `feature/multimedia-ui` and opens a PR. Merge it after review.
2. On `main`: `python -m pytest -q` (the e2e tests will then run), `python scripts/record_test_results.py`, and `python scripts/run_evaluation.py`
   (Part B will then run). Commit the new `results/` via a PR.
3. Run `python app.py` and check every path in the browser with real photos, including the photo retake, follow-up and unable-to-identify paths.
4. Take screenshots and record the demo from that run.
