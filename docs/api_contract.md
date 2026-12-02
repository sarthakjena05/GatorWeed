# GatorWeed API Contract (v0.2)

This contract is the boundary between the **backend/expert system** (Sarthak, `feature/expert-engine`)
and the **frontend/multimedia** workstream (Rushil, `feature/multimedia-ui`). It implements the Milestone 2
design summarised in `docs/milestone2_spec.md`.

**Change rule:** do not change anything here in a feature branch alone. Changes go through a small PR to `main`
that touches only this file (plus `data/traits.json` if trait IDs change), approved by both developers.

### Changes from v0.1 (breaking): verified against the Milestone 2 report
- The questionnaire now has the **12 traits** defined in M2 §1.3, with new IDs (§3.2). Each trait now has
  `entry` (`checklist` / `followup` / `auto`), `used_by`, `ask_when` and `allow_unknown`.
- Photo validation is now carried out by **rules R1–R3** (M2 §1.2). `photos_valid` comes from those rules, not from
  `PhotoQualityResult.is_valid`. The validate response adds `photo_requests` and `season`.
- The `409 photos_required` error has been removed. `/api/identify` returns `status: "photo_retake"` when R1–R3 fire
  (including when no photo was uploaded).
- `PhotoChecker` and `Photo` now have the methods named in M2 §3.2. Facts come from `PhotoChecker.to_facts()`.
- The `follow-up` limit is two follow-up rounds (R11 "after two inconclusive attempts").

---

## 1. Conventions
- Base URL: `http://127.0.0.1:5000`. JSON bodies use `application/json`. Photo upload uses `multipart/form-data`.
- All identifiers are lowercase `snake_case`. Weed ids: `dollarweed`, `florida_betony`, `chamberbitter`, `crabgrass`.
- Certainty factors (CF) are floats in `[0, 1]`, rounded to 3 decimals in responses.
- Traits with `allow_unknown: true` accept `"unknown"`. Unknown leaves rule conditions unmet. It **never** counts
  against a weed. An omitted trait is the same as `"unknown"`.

### Error format
```json
{ "error": { "code": "invalid_trait_value", "message": "Human-readable text", "details": { "trait": "stem_shape" } } }
```
| HTTP | `code` | When |
|------|--------|------|
| 400 | `invalid_json` | Body missing, not JSON, or `traits` not an object |
| 400 | `unknown_trait` | Trait id not in `/api/traits` |
| 400 | `invalid_trait_value` | Value not allowed for that trait |
| 400 | `invalid_photo_field` | Unexpected multipart field, or bad `wide_photo_shows_whole_patch` value |
| 404 | `not_found` | Unknown route or weed id |
| 405 | `method_not_allowed` | Wrong HTTP method |
| 409 | `no_active_identification` | `/api/followup` with no pending follow-up question |
| 409 | `unexpected_followup_trait` | `/api/followup` answers a trait other than the one asked |
| 413 | `file_too_large` | Request over 10 MB in total |
| 415 | `unsupported_media_type` | Photo is not JPEG, PNG or WebP (by file extension or content type) |
| 503 | `photo_checker_unavailable` | `PhotoChecker` is not implemented yet (only before the multimedia branch is merged) |
| 500 | `internal_error` | Unexpected failure |

---

## 2. Session behaviour
- The Flask signed cookie `session` holds only a random `session_id`. State lives in memory in
  `gatorweed.session.SessionStore`. There is no database, and a server restart clears all sessions.
- Per-session state: photo facts, season, submitted traits, follow-up answers, follow-up count, pending question,
  last response.
- `POST /api/photos/validate` replaces the stored photo facts.
- `POST /api/identify` replaces the stored traits and resets the follow-up count to 0.
- `POST /api/followup` adds one trait answer, increments the follow-up count, and re-runs the rules.
- `POST /api/reset` clears everything.

---

## 3. Endpoints

### 3.1 `GET /`
Serves `templates/index.html`.

### 3.2 `GET /api/traits`
Serves `data/traits.json`. The server appends `{"value": "unknown", "label": <unknown_label or "Unknown">}` to
`allowed_values` for every trait with `allow_unknown: true`.

```json
{ "traits": [ { "id": "leaf_type", "entry": "checklist", "used_by": ["R4","R5","R6","R7","R10"], "ask_when": null,
                "question": "...", "help": "...", "allow_unknown": true,
                "allowed_values": [ {"value": "narrow_grass_blade", "label": "Narrow grass blade"}, "...",
                                    {"value": "unknown", "label": "Unknown"} ] } ] }
```

| Trait id | entry | Values (besides `unknown`) | Used by |
|----------|-------|------------------------------|---------|
| `leaf_type` | checklist | `narrow_grass_blade`, `round`, `small_leaflets_two_rows`, `other` | R4–R7, R10 |
| `seedhead` | checklist | `finger_like_spikes`, `other`, `none_visible` | R4 |
| `growth_habit` | checklist | `low_spreading_clump`, `creeping`, `upright` | R5, R7, R10 |
| `leaf_edge` | checklist | `scalloped`, `toothed`, `smooth` | R6, R8 |
| `stem_shape` | checklist | `square`, `round` | R8, R9 |
| `leaf_arrangement` | checklist | `opposite`, `alternate` | R8 |
| `leaf_stalk_attachment` | followup (when `leaf_type=round`) | `center`, `edge` | R6 |
| `site_moisture` | followup | `wet_or_irrigated`, `normal_or_dry` | R7 |
| `underground_parts` | followup | `white_segmented_tubers`, `none` | R9 |
| `seed_capsules_under_branch` | followup (when `leaf_type=small_leaflets_two_rows`) | `yes`, `no` | R10 |
| `season` | auto (user may correct) | `summer`, `other` | R5 |
| `wide_photo_shows_whole_patch` | checklist | `yes`, `no` (no unknown) | R2 |

**Frontend guidance:**
- Show the `checklist` traits as the main form, and pre-fill `season` from the validate response (the user may change it).
- Show a `followup` trait when the backend asks for it. The frontend may also offer it in an "Advanced" section.
  `/api/identify` accepts **every** trait id.

### 3.3 `POST /api/photos/validate`
`multipart/form-data`:
- file fields `closeup` and `wide`, both optional. A missing photo makes R1 or R2 fire; it is not an HTTP error.
- an optional text field `wide_photo_shows_whole_patch` = `yes` | `no`.

Response `200`:
```json
{
  "photos_valid": false,
  "photo_requests": [
    { "rule_id": "R3", "target": "both", "message": "Retake in even light (open shade, not midday sun)." }
  ],
  "photos": {
    "closeup": { "role": "closeup", "present": true, "is_valid": true,
                 "checks":  { "format": true, "size": true, "sharpness": true, "brightness": true },
                 "metrics": { "width": 3024, "height": 4032, "short_side": 3024, "laplacian_variance": 182.4, "mean_brightness": 121.7 },
                 "date_taken": "2026-11-28", "messages": [] },
    "wide":    { "role": "wide", "present": true, "is_valid": false,
                 "checks":  { "format": true, "size": true, "sharpness": true, "brightness": false },
                 "metrics": { "width": 1280, "height": 960, "short_side": 960, "laplacian_variance": 95.0, "mean_brightness": 22.4 },
                 "date_taken": null, "messages": ["The photo is too dark."] }
  },
  "season": { "value": "other", "source": "photo_date", "date": "2026-11-28" }
}
```
- `photos_valid` is `true` when none of R1–R3 fires. A missing photo has `{"role": ..., "present": false}`.
- `season.source` is `photo_date` (EXIF date of the close-up, or else the wide photo) or `system_clock`.
- Photo checks judge image **quality only**. They never identify the species.

### 3.4 `POST /api/identify`
```json
{ "traits": { "leaf_type": "round", "leaf_edge": "scalloped", "growth_habit": "creeping",
              "wide_photo_shows_whole_patch": "yes", "season": "other" } }
```
Response `200` is the **Identification response**, which `/api/followup` also returns:
```json
{
  "status": "needs_followup",
  "attempt": 1,
  "followups_used": 0,
  "max_followups": 2,
  "result": null,
  "photo_requests": [],
  "candidates": [
    { "weed_id": "dollarweed", "common_name": "Dollarweed", "certainty": 0.0 },
    { "weed_id": "florida_betony", "common_name": "Florida betony", "certainty": 0.0 },
    { "weed_id": "chamberbitter", "common_name": "Chamberbitter", "certainty": 0.0 },
    { "weed_id": "crabgrass", "common_name": "Crabgrass", "certainty": 0.0 }
  ],
  "followup": {
    "trait": "leaf_stalk_attachment", "target_rule": "R6", "target_weed": "dollarweed",
    "reason": "Answering this could complete rule R6 (dollarweed).",
    "question": "Flip a leaf over. Where does the leaf stalk attach?", "help": "...",
    "allowed_values": [ {"value": "center", "label": "Center of leaf (umbrella-like)"}, {"value": "edge", "label": "Edge of leaf"}, {"value": "unknown", "label": "Unknown"} ]
  },
  "explanation": {
    "summary": "No candidate reached certainty 0.60, so GatorWeed is asking a follow-up question (R11).",
    "steps": ["R1–R3: photos passed.", "No identification rule fired.", "R11: highest CF 0.00 < 0.60."],
    "fired_rules": [
      { "rule_id": "R6", "description": "...", "conclusion": "dollarweed", "cf": 0.95,
        "evidence": { "leaf_type": "round", "leaf_stalk_attachment": "center", "leaf_edge": "scalloped" },
        "cf_before": 0.0, "cf_after": 0.95 }
    ],
    "decision_rule": "R11",
    "facts": [ { "name": "leaf_type", "value": "round", "source": "user" } ],
    "unknown_traits": ["seedhead", "stem_shape"],
    "decision": { "threshold": 0.6, "min_lead": 0.15, "top_certainty": 0.0, "lead": 0.0,
                  "reason": "Highest CF 0.00 is below 0.60." }
  },
  "reference": null
}
```

| `status` | Meaning | `result` | `followup` |
|----------|---------|----------|------------|
| `photo_retake` | R1, R2 or R3 fired. See `photo_requests`; the botanical rules did not run | `null` | `null` |
| `identified` | R12: top CF ≥ 0.60 **and** lead ≥ 0.15 | `{weed_id, common_name, scientific_name, certainty}` | `null` |
| `needs_followup` | R11, with follow-up rounds left and a useful question available | `null` | object |
| `unable_to_identify` | R11 after two follow-up rounds, or no question left that could help. Message refers the user to UF/IFAS Extension | `null` | `null` |

When `status == "identified"`, `reference` is the matched weed's profile (same shape as §3.6), so the UI can show
reference images beside the user's photo.

### 3.5 `POST /api/followup`
```json
{ "trait": "leaf_stalk_attachment", "value": "center" }
```
Returns the Identification response, with `attempt` and `followups_used` incremented.

### 3.6 `GET /api/weeds`, `GET /api/weeds/<weed_id>`
```json
{ "weeds": [ { "id": "dollarweed", "common_name": "Dollarweed", "scientific_name": "Hydrocotyle spp.",
               "type_season": "...", "key_traits": "...", "growth_habit": "...",
               "images": [ { "src": "/static/images/dollarweed/closeup.jpg", "alt": "...", "credit": "" } ],
               "rules": ["R6", "R7"] } ] }
```
`/api/weeds/<id>` returns a single object. An unknown id returns `404 not_found`.
Images go in `static/images/<weed_id>/` with the file names `closeup.jpg` and `wide.jpg`. Rushil supplies the files and
`static/images/ATTRIBUTION.md`, and the UI shows a placeholder when a file is missing.

### 3.7 `POST /api/reset`
Response `200`: `{ "status": "reset" }`.

---

## 4. Python interface: `gatorweed/photo_checker.py` (owned by Rushil, consumed by backend)

The method names follow M2 §3.2.

```python
@dataclass(frozen=True)
class Photo:
    role: str            # "closeup" | "wide"
    filename: str
    data: bytes
    def load(self) -> "PIL.Image.Image": ...            # raises on undecodable data
    def date_taken(self) -> datetime.date | None: ...   # EXIF DateTimeOriginal/DateTime, else None

@dataclass
class PhotoQualityResult:
    role: str
    is_valid: bool
    checks: dict[str, bool]      # "format", "size", "sharpness", "brightness"
    metrics: dict[str, float]    # "width", "height", "short_side", "laplacian_variance", "mean_brightness"
    date_taken: str | None       # ISO date
    messages: list[str]
    def to_dict(self) -> dict: ...

class PhotoChecker:
    MIN_SHORT_SIDE = 640          # from M2 R1
    MIN_LAPLACIAN_VARIANCE = 100.0  # implementation default, see milestone2_spec.md §6
    MIN_MEAN_BRIGHTNESS = 40.0      # implementation default
    MAX_MEAN_BRIGHTNESS = 220.0     # implementation default
    def check_size(self, image) -> tuple[bool, dict]: ...
    def check_blur(self, image) -> tuple[bool, dict]: ...
    def check_brightness(self, image) -> tuple[bool, dict]: ...
    def check(self, photo: Photo) -> PhotoQualityResult: ...    # must never raise; bad data gives format=False
    def to_facts(self, result: PhotoQualityResult) -> dict[str, object]: ...
```

`to_facts(result)` must return exactly these keys, where `<role>` is `closeup` or `wide`:
```python
{ "<role>_present": True, "<role>_size_ok": bool, "<role>_sharp": bool, "<role>_exposure_ok": bool,
  "<role>_date": "YYYY-MM-DD" | None }
```
If the format check fails, all three `_ok` / `_sharp` facts are `False`. The backend adds `<role>_present: False`
when a photo was not uploaded, wraps each entry in a `Fact(source="photo_checker")`, and evaluates R1–R3.
Backend tests use a `FakePhotoChecker` test double until the real checker is merged.
