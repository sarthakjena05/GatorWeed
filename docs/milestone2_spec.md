# GatorWeed: Milestone 2 technical specification (sanitized)

This is the technical content of the team's Milestone 2 submission, transcribed for development use. It omits the
domain-expert contact table, the signed consent form (Appendix A) and all signatures. The original PDF is
kept outside version control (see `.gitignore`).

> **Expert review status (from M2):** one UF/IFAS domain expert has agreed to give brief email feedback on the
> draft rules, and a second is a prospective expert. M2 states that the trait descriptions are drafts based on
> published UF/IFAS extension material. All CFs and the 0.60 / 0.15 thresholds are **provisional rule weights
> chosen by the team**, to be reviewed with the experts and tuned during testing. Do not describe the rules as
> expert-validated unless that feedback has actually been received.

## 1. Domain scope: the four target weeds (M2 §1.1)

| Weed | Type / season | Key visible traits (close-up) | Growth habit (wide photo) |
|------|---------------|-------------------------------|---------------------------|
| Dollarweed (*Hydrocotyle* spp.) | Perennial broadleaf; warm season, favours wet or over-irrigated lawns | Round, glossy, coin-like leaf with scalloped edge; leaf stalk attaches at the centre of the leaf (umbrella-like) | Low, creeping stems that root at nodes; dense patches in moist areas |
| Florida betony (*Stachys floridana*) | Perennial broadleaf; active fall to spring (cool season) | Square stem; opposite leaves with toothed edges; white segmented tubers when pulled | Upright to spreading shoots coming up through turf in patches |
| Chamberbitter (*Phyllanthus urinaria*) | Summer annual broadleaf | Small oblong leaflets in two neat rows along a branch; tiny round seed capsules under the branch | Upright, branching plants standing above the turf |
| Crabgrass (*Digitaria* spp.) | Summer annual grass | Flat, light-green grass blades, often hairy; seedhead of several finger-like spikes from the stem tip | Low, spreading clumps; stems spread outward and root at nodes |

## 2. Rules (M2 §1.2): 12 rules

R1–R3 check the photos, R4–R10 identify the weed, and R11–R12 decide whether to answer or ask for more.
When two rules support the same weed, their CFs are combined as **CF = CF1 + CF2 × (1 − CF1)**.
**Lead** = highest CF − second-highest CF.

| # | IF (conditions) | THEN (conclusion / action) | CF |
|---|-----------------|----------------------------|----|
| R1 | Close-up photo is missing, blurry, or under 640 pixels on its short side (automatic check) | Request a new close-up: "Hold the phone 15–30 cm from one leaf and tap to focus." | — |
| R2 | Wide photo is missing, OR the user answers "No" to "Does the wide photo show the whole patch?" | Request a wide photo taken standing up, showing the whole patch | — |
| R3 | Either photo is too dark or washed out (automatic check) | Request a retake in even light (open shade, not midday sun) | — |
| R4 | Leaf type = narrow grass blade AND Seedhead = finger-like spikes | Weed = crabgrass | 0.95 |
| R5 | Leaf type = narrow grass blade AND Growth habit = low spreading clump AND Season = summer | Weed = crabgrass | 0.70 |
| R6 | Leaf type = round AND Leaf-stalk attachment = center of leaf AND Leaf edge = scalloped | Weed = dollarweed | 0.95 |
| R7 | Leaf type = round AND Growth habit = creeping AND Site moisture = wet or heavily irrigated | Weed = dollarweed | 0.75 |
| R8 | Stem shape = square AND Leaf arrangement = opposite AND Leaf edge = toothed | Weed = Florida betony | 0.80 |
| R9 | Stem shape = square AND Underground parts = white segmented tubers | Weed = Florida betony | 0.90 |
| R10 | Leaf type = small leaflets in two rows AND Growth habit = upright AND Seed capsules under branch = yes | Weed = chamberbitter | 0.95 |
| R11 | Highest CF < 0.60, OR lead over the second candidate < 0.15 | Ask the follow-up question or request the photo that best separates the top candidates, then re-run the rules. After two inconclusive attempts, show "Unable to identify from the available evidence" and refer the user to UF/IFAS Extension. | — |
| R12 | Highest CF ≥ 0.60 AND lead over the second candidate ≥ 0.15 | Report the match with its CF, reference images and the rules that fired | — |

## 3. How each trait is entered (M2 §1.3)

Each user-entered trait has an "Unknown" option. An unknown trait leaves that rule condition unmet. It never counts
against a weed, and R11 may ask about it later.

| Trait | Used by | Entered through | Options | Trait id / values in `data/traits.json` |
|-------|---------|-----------------|---------|------------------------------------------|
| Leaf type | R4–R7, R10 | Checklist (picture icons) | Narrow grass blade / Round / Small leaflets in two rows / Other / Unknown | `leaf_type`: `narrow_grass_blade`, `round`, `small_leaflets_two_rows`, `other` |
| Seedhead | R4 | Checklist | Finger-like spikes / Other / None visible / Unknown | `seedhead`: `finger_like_spikes`, `other`, `none_visible` |
| Growth habit | R5, R7, R10 | Checklist (from wide photo) | Low spreading clump / Creeping / Upright / Unknown | `growth_habit`: `low_spreading_clump`, `creeping`, `upright` |
| Leaf edge | R6, R8 | Checklist | Scalloped / Toothed / Smooth / Unknown | `leaf_edge`: `scalloped`, `toothed`, `smooth` |
| Stem shape | R8, R9 | Checklist | Square / Round / Unknown | `stem_shape`: `square`, `round` |
| Leaf arrangement | R8 | Checklist | Opposite / Alternate / Unknown | `leaf_arrangement`: `opposite`, `alternate` |
| Leaf-stalk attachment | R6 | Follow-up (when leaf type = round) | Center of leaf / Edge of leaf / Unknown | `leaf_stalk_attachment`: `center`, `edge` |
| Site moisture | R7 | Follow-up | Wet or heavily irrigated / Normal or dry / Unknown | `site_moisture`: `wet_or_irrigated`, `normal_or_dry` |
| Underground parts | R9 | Follow-up ("Pull one plant and look at the roots") | White segmented tubers / None / Unknown (not checked) | `underground_parts`: `white_segmented_tubers`, `none` |
| Seed capsules under branch | R10 | Follow-up (when leaf type = small leaflets) | Yes / No / Unknown | `seed_capsules_under_branch`: `yes`, `no` |
| Season | R5 | Automatic from photo date; user can correct | Summer / Other / Unknown | `season`: `summer`, `other` |
| Wide photo shows whole patch | R2 | Checklist question | Yes / No | `wide_photo_shows_whole_patch`: `yes`, `no` |
| Photo blur, size, brightness | R1, R3 | Automatic photo check | Pass / Fail | photo facts from `PhotoChecker.to_facts()` |

## 4. Inputs and outputs (M2 §2.1)

| Inputs | Outputs |
|--------|---------|
| Close-up photo of a leaf and stem | Weed name (common and scientific) with a confidence level |
| Wide photo showing growth habit in the turf | Reference images of the matched weed beside the user's photo |
| Trait checklist: user taps picture icons (leaf shape, stem shape, growth habit, seedhead) | "Why?" explanation: the rules that fired, in plain language |
| Date / season (from the photo or the system clock) and optional site info (wet/dry) | A photo request when evidence is weak, e.g. "photograph the underside of a branch" |

## 5. Execution flow (M2 §2.2, Figure 1)

1. The user uploads a close-up and a wide photo.
2. Photo checks (R1–R3: blur, light, size) run. **If a photo fails, the system requests a better photo with an illustrated tip and returns to step 1.**
3. The user fills in the trait checklist ("unknown" allowed).
4. Traits and season become facts in working memory.
5. Forward chaining runs R4–R10 and combines their CFs.
6. Decision: R11 or R12.
   - CF ≥ 0.60 and lead ≥ 0.15 → **R12**: show the match, its CF, reference images and the "why" explanation.
   - CF < 0.60 or lead < 0.15 → **R11**: ask a follow-up question or request a photo, then go back to step 3 with the new answers.
     If the result is still inconclusive after 2 tries, show "Unable to identify" and a UF/IFAS link.

Multimedia ↔ rules (M2 §2.3): photos become facts that the rules test (blur, brightness, date). Each trait icon maps
to one fact value (the "umbrella leaf" icon means `leaf stalk = center`). Rule actions display media: reference
images for a match, or an illustrated tip when a new photo is requested. Reference images are the team's own
Gainesville photos or UF/IFAS images used with permission.

## 6. Architecture (M2 §3)

| # | Module | Responsibility | Language / tools | Repo location |
|---|--------|----------------|------------------|---------------|
| M1 | User Interface | Photo upload, icon trait checklist, result and "Why?" screens | HTML, CSS, JavaScript | `templates/`, `static/` |
| M2 | Image Quality | Read photos and their date; check blur, brightness and size | Python (Pillow, OpenCV) | `gatorweed/photo_checker.py` |
| M3 | Knowledge Base | Rules and weed profiles in JSON files that the experts can review | JSON + Python loader | `data/`, `gatorweed/knowledge_base.py` |
| M4 | Inference Engine | Working memory, forward chaining, CF combination, explanation | Python | `gatorweed/{facts,rules,inference,explanation}.py` |
| M5 | Web Controller | Connects the UI to M2–M4; session state; tests | Python (Flask, pytest) | `app.py`, `gatorweed/session.py`, `tests/` |

Classes (10 classes, about 30 methods):

| Class | Module | Key methods |
|-------|--------|-------------|
| Fact | M4 | `matches(condition)` |
| WorkingMemory | M4 | `add()`, `get()`, `has()` |
| Rule | M4 | `is_satisfied(wm)`, `fire(wm)`, `explain()` |
| InferenceEngine | M4 | `run()`, `combine_cf()`, `best_match()`, `next_question()` |
| Explanation | M4 | `record(rule)`, `as_text()` |
| KnowledgeBase | M3 | `load()`, `validate()`, `get_profile(weed)` |
| WeedProfile | M3 | `traits()`, `reference_images()` |
| Photo | M2 | `load()`, `date_taken()` |
| PhotoChecker | M2 | `check_blur()`, `check_brightness()`, `check_size()`, `to_facts()` |
| Session | M5 | `add_photos()`, `add_traits()`, `step()`, `result()` |

Shared core (built and tested first): Fact, WorkingMemory, Rule, InferenceEngine, Explanation. The image checker and
the trait checklist both produce `Fact` objects, and the result screen reads `Explanation`.

## 7. Implementation decisions (Milestone 3: not specified numerically in M2)

| Topic | M2 says | Implementation decision | Where it is configured |
|-------|---------|-------------------------|------------------------|
| Close-up size | Under 640 px on the short side fails | `MIN_SHORT_SIDE = 640` | `PhotoChecker` |
| Blur | "blurry" (no number) | Variance of the Laplacian on the grayscale image, with the image scaled so its short side is 640 px first; fail below `100.0` | `PhotoChecker.MIN_LAPLACIAN_VARIANCE` |
| Too dark / washed out | No number | Mean grayscale brightness (0–255) must be within `[40, 220]` | `PhotoChecker.MIN/MAX_MEAN_BRIGHTNESS` |
| Wide-photo blur and size | Not part of R1–R3 | Measured and shown in the UI, but they do not trigger R1–R3 (only presence, the whole-patch answer and exposure do) | `data/rules.json` |
| Season = summer | "Automatic from photo date" | Summer = June, July, August (meteorological). Taken from the close-up's EXIF date, else the wide photo's, else the server date. The user can override it | `data/rules.json` → `settings.summer_months` |
| "After two inconclusive attempts" | R11 | At most **2 follow-up rounds** after the initial evaluation. If the third evaluation is still inconclusive, the answer is `unable_to_identify`. It is also `unable_to_identify` early if no unanswered trait could still complete a rule | `settings.max_followups` |
| Which follow-up question | "the question that best separates the top candidates" | Consider R4–R10 rules that have not fired and are not contradicted by a known trait. Prefer rules for the current top-two candidates, then the fewest missing conditions, then the higher CF. Ask that rule's first unanswered trait whose `ask_when` condition holds. A trait is never asked twice | `InferenceEngine.next_question()` |
| Repeated firing | — | Each rule fires at most once per evaluation (`WorkingMemory.fired`), and every evaluation starts from fresh working memory, so re-running never inflates a CF | `InferenceEngine.run()` |
| Threshold boundaries | ≥ 0.60 and ≥ 0.15 | Compared after rounding to 6 decimals, so 0.75 − 0.60 counts as a lead of 0.15 | `settings.cf_threshold`, `settings.min_lead` |
