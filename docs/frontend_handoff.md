# Frontend and multimedia handoff (for the report and demo)

Status as of 2 Dec 2026, branch `feature/multimedia-ui`. Companion to `docs/backend_handoff.md`.
Every number below was produced by running the code; regenerate it with the commands in section 5 before citing it.

## 1. What this branch adds

| M2 module | Files | What it does |
|-----------|-------|--------------|
| M1 User Interface | `templates/index.html`, `static/js/app.js`, `static/css/app.css` | Three-step flow (Photos → Traits → Result), weed guide, "How it works" page |
| M1 picture icons | `static/js/icons.js` | One hand-drawn SVG per trait value (29 icons, plus a shared Unknown icon), three animated retake-tip illustrations (R1, R2, R3), placeholder, favicon |
| M2 Image Quality | `gatorweed/photo_checker.py` | `Photo.load()`, `Photo.date_taken()`, `PhotoChecker.check_size/check_blur/check_brightness/check/to_facts()` |
| Media | `static/images/<weed>/{closeup,wide}.jpg`, `static/media/hints/*.jpg`, `static/images/ATTRIBUTION.md`, `static/images/credits.json` | 8 reference photos + 2 follow-up hint photos, all openly licensed (CC0 / CC BY / CC BY-SA), credited on screen |
| Tests | `tests/frontend/` | 69 tests of the real PhotoChecker (generated images and real photos), plus `photo_checker_report.py` |

Stack (unchanged, per `CLAUDE.md`): HTML, CSS, vanilla JavaScript; Python with Pillow, OpenCV and NumPy. No frameworks, no ML,
no external APIs. Read-aloud uses the browser's built-in Web Speech API (`speechSynthesis`), so nothing leaves the device.

## 2. How the multimedia is integrated with the rules (rubric: "text, image, video, audio and rules")

Media → facts (input direction):
- **Photos → photo facts.** `PhotoChecker` turns each upload into `closeup_size_ok`, `closeup_sharp`, `closeup_exposure_ok`, ... which
  rules R1–R3 test. It also reads the EXIF date, which the backend turns into the `season` fact used by R5.
- **Picture icons → trait facts.** Each icon is one radio button whose value is one fact value (e.g. the umbrella icon =
  `leaf_stalk_attachment = center`). Every trait has an "Unknown" icon, which sends `unknown` (never negative evidence).

Rules → media (output direction):
- **R1 / R2 / R3 fire →** an illustrated, animated tip for that rule (phone 15–30 cm from the leaf; stand up to frame the patch;
  open shade instead of midday sun), plus a red/green check list with gauges for size, sharpness and brightness.
- **R11 fires →** the follow-up question with picture icons, and for three traits a real "what to look for" photo
  (umbrella-like leaf stalk, Florida betony's segmented tuber, chamberbitter's seed capsules).
- **R12 fires →** the user's two photos side by side with the matched weed's reference photos, the weed profile, a CF bar for every
  weed (with the 0.60 threshold drawn), and a **Why?** panel built from the engine's `explanation` (fired rules with their evidence
  icons and CF before → after, the decision numbers, every fact grouped by source, and the traits left Unknown).
- **Audio:** "Read aloud" buttons on retake tips, follow-up questions and results.
- **Animation (in place of video):** the retake tips are animated SVG (focus brackets pulse, tap indicator, moving framing lines,
  dimming sun). They respect the OS "reduce motion" setting. There is no video file in the app; the demo video is separate.

## 3. Screens (`docs/screenshots/`, captured from the running app with Microsoft Edge via Playwright)

| File | Shows |
|------|-------|
| `01_photo_step.png` | Empty photo step |
| `02_photo_rules_R1_R3_retake.png` | Blurred close-up + dark wide photo → R1 and R3 fire, metrics and illustrated tips |
| `03_photos_pass.png` | Real photos pass every check; season auto-filled |
| `04_icon_trait_checklist.png` | Picture-icon checklist with the user's photos alongside |
| `05_followup_R11_with_photo_hint.png` | R11 asks about the leaf stalk (to complete R6), with a hint photo |
| `06_identified_dollarweed_R12_why_panel.png` | Dollarweed identified (R6 → R12), comparison, CF bars, Why? panel |
| `07_followup_seed_capsules.png` | Chamberbitter path: R11 asks for seed capsules (to complete R10) |
| `08_identified_chamberbitter.png` | Chamberbitter identified (R10 → R12) |
| `09_unable_to_identify.png` | Everything Unknown → two follow-ups → unable, with UF/IFAS Extension referral |
| `10_weed_guide.png` | Weed guide with reference photos, credits and rules |
| `11_how_it_works.png` | Explanation of the decision process |
| `12_mobile_photo_checks.png` | Phone-sized layout (390 px wide) |

In screenshots 03–08 the "user" photos are the reference photos themselves, so the comparison shows identical images.
For the demo video, upload the team's own photos.

## 4. Photo-check details (implementation decisions from `docs/milestone2_spec.md` section 7)

- **Size:** short side ≥ 640 px (after applying the EXIF orientation, so portrait phone photos are measured correctly).
- **Sharpness:** grayscale, resized so the short side is 640 px, variance of `cv2.Laplacian` ≥ 100. Resizing first makes the
  threshold independent of camera resolution.
- **Brightness:** mean grey level in [40, 220].
- **Format:** must decode as JPEG, PNG or WebP (checked from the content, so a GIF renamed `.jpg` is rejected). `check()` never
  raises; unreadable data gives `format = False` and all facts False. HEIC is rejected in the browser with a message explaining how
  to switch the iPhone camera to JPEG.
- The wide photo's size and sharpness are measured and shown as "advice only" (they do not trigger R1–R3, as in the M2 design).

## 5. Testing and results (actual runs, Windows 11, Python 3.12.6)

```bash
python -m pytest -q                              # 176 passed (107 backend incl. 5 e2e, 69 frontend)
python -m pytest -m e2e -q                       # 5 passed: real PhotoChecker + Flask + engine (were skipped before this branch)
python tests/frontend/photo_checker_report.py    # writes results/photo_checker_latest.{md,json}
```

- **Generated images** (`tests/frontend/test_photo_checker.py`): size boundary at exactly 640 px, blur ordering, a flat image,
  resolution independence, the brightness window at 20/40/128/220/240, corrupt/truncated/empty data, GIF-renamed-as-JPEG,
  grayscale and RGBA input, EXIF DateTimeOriginal vs DateTime, EXIF rotation, and the exact `to_facts()` keys.
- **Real photographs** (`tests/frontend/test_reference_photos.py` + `photo_checker_report.py`): the 8 reference photos, each as-is
  and with 5 controlled degradations. Result: **43/48 correct**. All originals pass (8/8). Blur r=3 and r=6, darkening and
  downscaling are all caught (8/8 each). **Over-exposure ×3 is caught only 3/8 times.** Check time: median about 31 ms per photo
  (see the report file for the exact figures of the latest run).
- **Browser end-to-end:** every path (photo retake, follow-up, identified for two species, unable to identify, weed guide, mobile)
  was driven in Microsoft Edge with Playwright; the browser console showed no errors.

## 6. Limitations (please state these honestly)

- **Over-exposure:** the brightness rule uses the *mean* grey level, so a partly blown-out photo whose average stays ≤ 220 passes
  (5 of 8 over-exposed test photos). Improvement: also fail when a large share of pixels is clipped near white.
- **Macro photos:** close-ups with a strongly blurred background score low on the Laplacian metric even when the leaf is sharp
  (the crabgrass reference close-up measures about 101 against a threshold of 100). Improvement: measure sharpness on the
  sharpest region (e.g. the top tile of a grid) instead of the whole frame.
- **Reference photos** come from Wikimedia Commons (licensed, credited), not from the team's own Gainesville photos or UF/IFAS
  as M2 planned. They can be replaced at the same paths without code changes.
- The photo checks judge **quality only**; the species is decided by the rules from the traits the user selects.
- Read-aloud depends on the browser having a speech voice installed (all current desktop and mobile browsers do).
