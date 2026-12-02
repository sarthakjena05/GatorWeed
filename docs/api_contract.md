# GatorWeed API Contract (v0.1)

This contract is the boundary between the **backend/expert system** (Sarthak, `feature/expert-engine`)
and the **frontend/multimedia** workstream (Rushil, `feature/multimedia-ui`).

**Change rule:** do not change anything here in your feature branch alone. Changes go through a small PR
to `main` that touches only this file (and `data/traits.json` if trait IDs change), approved by both developers.

> Status: the trait identifiers, the photo-quality thresholds, the confidence threshold (0.60), the minimum
> lead (0.15) and the "two inconclusive attempts" rule still need to be checked against the Milestone 2 report.
> Any correction is made through a contract PR as described above.

---

## 1. Conventions

- Base URL: `http://127.0.0.1:5000`
- JSON bodies use `Content-Type: application/json`. Photo upload uses `multipart/form-data`.
- All identifiers are lowercase `snake_case`.
- Certainty factors (CF) are floats in `[0.0, 1.0]`, rounded to 3 decimals in responses.
- Every trait accepts the value `"unknown"`. Unknown is **not** negative evidence: it fires no rule.

### Error format (all endpoints)

```json
{ "error": { "code": "invalid_trait_value", "message": "Human-readable text", "details": { "trait": "stem_shape" } } }
```

| HTTP | `code` | When |
|------|--------|------|
| 400 | `invalid_json` | Body missing or not valid JSON |
| 400 | `unknown_trait` | Trait id not in `/api/traits` |
| 400 | `invalid_trait_value` | Value not in the trait's `allowed_values` |
| 400 | `missing_photo` | `closeup` or `wide` file missing from upload |
| 404 | `not_found` | Unknown route or weed id |
| 409 | `photos_required` | `/api/identify` called before both photos are valid in this session |
| 409 | `no_active_identification` | `/api/followup` called before `/api/identify` |
| 409 | `identification_finished` | `/api/followup` after a final outcome (`identified` / `unable_to_identify`) |
| 413 | `file_too_large` | Any photo over 10 MB |
| 415 | `unsupported_media_type` | Photo not JPEG/PNG/WebP |
| 500 | `internal_error` | Unexpected failure |

---

## 2. Session behaviour

- Flask signed cookie `session` holds only a random `session_id`; state lives server-side in memory
  (`gatorweed.session.SessionStore`). No database. A server restart clears all sessions.
- The browser must send cookies (`fetch(url, {credentials: "same-origin"})`, which is the default for same origin).
- Per-session state: validated photo results, submitted traits, follow-up answers, attempt counter,
  last outcome.
- `POST /api/photos/validate` replaces the stored photo results.
- `POST /api/identify` replaces stored traits and **resets the attempt counter to 1**.
- `POST /api/followup` adds one trait answer and increments the attempt counter.
- `POST /api/reset` clears everything.

---

## 3. Endpoints

### 3.1 `GET /`
Returns `templates/index.html` (single-page app). Owned by frontend.

### 3.2 `GET /api/traits`
Returns the questionnaire schema (served from `data/traits.json`).

```json
{
  "traits": [
    {
      "id": "growth_form",
      "question": "Is the plant a grass or a broadleaf?",
      "help": "Grasses have long narrow blades with parallel veins.",
      "allowed_values": [
        { "value": "broadleaf", "label": "Broadleaf" },
        { "value": "grass", "label": "Grass-like blades" },
        { "value": "unknown", "label": "Not sure" }
      ]
    }
  ]
}
```

#### Trait identifiers and allowed values

| Trait id | Allowed values (besides `unknown`) |
|----------|------------------------------------|
| `growth_form` | `broadleaf`, `grass` |
| `leaf_shape` | `round_scalloped`, `oblong_toothed`, `small_oval_rows`, `narrow_blade` |
| `leaf_attachment` | `center`, `base`, `sheath` |
| `stem_shape` | `square`, `round` |
| `leaf_arrangement` | `opposite`, `alternate_two_rows`, `single_from_runner`, `alternate_blades` |
| `flowers_seeds` | `pink_tubular_flowers`, `seeds_under_branches`, `finger_seedheads`, `small_white_clusters`, `none_visible` |
| `underground` | `segmented_tubers`, `creeping_runners`, `fibrous_roots` |
| `growth_habit` | `low_creeping`, `upright`, `spreading_mat` |

The frontend must render traits from `/api/traits`, not hard-code them.

### 3.3 `POST /api/photos/validate`
`multipart/form-data` with two file fields: `closeup` and `wide`.

Response `200`:
```json
{
  "photos_valid": true,
  "photos": {
    "closeup": {
      "role": "closeup", "is_valid": true,
      "checks":  { "format": true, "resolution": true, "sharpness": true, "brightness": true },
      "metrics": { "width": 3024, "height": 4032, "laplacian_variance": 182.4, "mean_brightness": 121.7 },
      "messages": []
    },
    "wide": {
      "role": "wide", "is_valid": false,
      "checks":  { "format": true, "resolution": true, "sharpness": false, "brightness": true },
      "metrics": { "width": 1280, "height": 960, "laplacian_variance": 41.0, "mean_brightness": 98.2 },
      "messages": ["The wide photo looks blurry. Hold the camera steady and retake it."]
    }
  }
}
```
`photos_valid` is `true` only when both photos are valid. A photo that fails is **not** an error (still 200).
Photo checks judge image *quality only*; they never identify the species.

### 3.4 `POST /api/identify`
Request:
```json
{ "traits": { "growth_form": "broadleaf", "leaf_shape": "round_scalloped", "stem_shape": "unknown" } }
```
Omitted traits are treated as `unknown`.

Response `200` (the **Identification response**, shared with `/api/followup`):
```json
{
  "status": "identified",
  "attempt": 1,
  "result": { "weed_id": "dollarweed", "common_name": "Dollarweed", "certainty": 0.928 },
  "candidates": [
    { "weed_id": "dollarweed", "common_name": "Dollarweed", "certainty": 0.928 },
    { "weed_id": "florida_betony", "common_name": "Florida betony", "certainty": 0.0 },
    { "weed_id": "chamberbitter", "common_name": "Chamberbitter", "certainty": 0.0 },
    { "weed_id": "crabgrass", "common_name": "Crabgrass", "certainty": 0.0 }
  ],
  "followup": null,
  "explanation": {
    "summary": "Dollarweed was identified with certainty 0.93 ...",
    "fired_rules": [
      { "rule_id": "R03", "description": "...", "conclusion": "dollarweed", "cf": 0.7,
        "evidence": { "leaf_shape": "round_scalloped" } }
    ],
    "facts": [ { "name": "leaf_shape", "value": "round_scalloped", "source": "user" } ],
    "unknown_traits": ["stem_shape"],
    "decision": { "threshold": 0.6, "min_lead": 0.15, "top_certainty": 0.928, "lead": 0.928,
                  "reason": "Top candidate meets the 0.60 threshold and leads the next candidate by at least 0.15." }
  }
}
```

`status` values:

| status | meaning | `result` | `followup` |
|--------|---------|----------|------------|
| `identified` | top CF ≥ threshold **and** lead ≥ min_lead | object | `null` |
| `needs_followup` | inconclusive and attempts remain | `null` | object (below) |
| `unable_to_identify` | inconclusive after the final attempt | `null` | `null` |

`followup` object:
```json
{ "trait": "stem_shape", "question": "Roll the stem between your fingers. Is it square or round?",
  "help": "...", "allowed_values": [ { "value": "square", "label": "Square" }, { "value": "round", "label": "Round" }, { "value": "unknown", "label": "Not sure" } ] }
```

### 3.5 `POST /api/followup`
Request:
```json
{ "trait": "stem_shape", "value": "square" }
```
Response `200`: the Identification response (3.4) with `attempt` incremented.

### 3.6 `GET /api/weeds` and `GET /api/weeds/<weed_id>`
Reference information from `data/weeds.json`.
```json
{
  "weeds": [
    {
      "id": "dollarweed", "common_name": "Dollarweed", "scientific_name": "Hydrocotyle spp.",
      "description": "...", "key_features": ["..."], "habitat": "...", "management": "...",
      "images": [ { "src": "/static/images/dollarweed/closeup.jpg", "alt": "...", "credit": "..." } ],
      "media":  [ { "type": "audio", "src": "/static/media/dollarweed.mp3", "credit": "..." } ]
    }
  ]
}
```
`GET /api/weeds/<weed_id>` returns a single weed object (not wrapped). Unknown id returns `404 not_found`.

Asset convention: images live in `static/images/<weed_id>/`, other media in `static/media/`.
Rushil supplies the files and `static/images/ATTRIBUTION.md`. Sarthak lists the paths in `data/weeds.json`.
A path that does not exist yet must not break the UI (show a placeholder).

### 3.7 `POST /api/reset`
No body. Response `200`: `{ "status": "reset" }`.

---

## 4. Python interface: `PhotoChecker` (`gatorweed/photo_checker.py`)

Owned by Rushil, consumed by the backend. Signatures are fixed by this contract.

```python
@dataclass(frozen=True)
class Photo:
    role: str            # "closeup" | "wide"
    filename: str
    data: bytes          # raw uploaded bytes

@dataclass
class PhotoQualityResult:
    role: str
    is_valid: bool
    checks: dict[str, bool]      # keys: "format", "resolution", "sharpness", "brightness"
    metrics: dict[str, float]    # keys: "width", "height", "laplacian_variance", "mean_brightness"
    messages: list[str]          # user-facing retake advice, empty when valid

    def to_dict(self) -> dict: ...

class PhotoChecker:
    def check(self, photo: Photo) -> PhotoQualityResult: ...
```

Rules for implementers:
- `check()` must **never raise** for bad image data; it returns `is_valid=False`, `checks["format"]=False`.
- Threshold values are class constants on `PhotoChecker` so the report can cite them.
- Pure function of the input bytes; no file system writes, no network.

The backend turns each result into working-memory facts `photo_closeup_valid` / `photo_wide_valid`
(`True`/`False`, source `"photo_checker"`), which the photo-validation rules consume.
Backend tests use a `FakePhotoChecker` test double until the real checker is merged.
