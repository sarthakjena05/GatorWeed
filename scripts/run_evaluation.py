"""Reproducible evaluation of the GatorWeed expert system.

Usage:  python scripts/run_evaluation.py [--repeat 50]

Part A: scenario evaluation of the rule engine through Session (the same code path the Flask API uses).
        The photo stage uses INJECTED photo-quality facts (no image processing), so these results evaluate the
        reasoning (R1-R12), not the PhotoChecker. Scenarios are hand-written by the team from the Milestone 2
        rule table. They are NOT field photos and they are not an accuracy estimate on real weeds.
Part B: end-to-end run through Flask with the REAL PhotoChecker on synthetic generated images. It runs only when
        PhotoChecker is implemented (after feature/multimedia-ui is merged). Otherwise it is recorded as skipped.

Writes results/evaluation_latest.json and results/evaluation_latest.md (plus timestamped copies).
"""
from __future__ import annotations

import argparse
import datetime
import io
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gatorweed.inference import InferenceEngine          # noqa: E402
from gatorweed.knowledge_base import KnowledgeBase       # noqa: E402
from gatorweed.session import Session                    # noqa: E402

GOOD = {f"{r}_{s}": True for r in ("closeup", "wide") for s in ("present", "size_ok", "sharp", "exposure_ok")}
DEC = datetime.date(2026, 12, 2)
JUL = datetime.date(2026, 7, 15)

# id, category, description, traits, follow-up answers (missing -> "unknown"), photo overrides, date, expected
CASES = [
    ("S1", "species", "Crabgrass from checklist (R4)",
     {"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes", "growth_habit": "low_spreading_clump"},
     {}, {}, DEC, {"status": "identified", "weed": "crabgrass", "cf": 0.95, "fired": ["R4"]}),
    ("S2", "species", "Dollarweed: checklist + leaf-stalk follow-up (R6)",
     {"leaf_type": "round", "leaf_edge": "scalloped", "growth_habit": "creeping"},
     {"leaf_stalk_attachment": "center"}, {}, DEC, {"status": "identified", "weed": "dollarweed", "cf": 0.95, "fired": ["R6"]}),
    ("S3", "species", "Florida betony from checklist (R8)",
     {"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed"},
     {}, {}, DEC, {"status": "identified", "weed": "florida_betony", "cf": 0.80, "fired": ["R8"]}),
    ("S4", "species", "Chamberbitter: checklist + seed-capsule follow-up (R10)",
     {"leaf_type": "small_leaflets_two_rows", "growth_habit": "upright"},
     {"seed_capsules_under_branch": "yes"}, {}, DEC, {"status": "identified", "weed": "chamberbitter", "cf": 0.95, "fired": ["R10"]}),
    ("S5", "species", "Florida betony via tuber follow-up (R9)",
     {"stem_shape": "square", "leaf_edge": "toothed"},
     {"underground_parts": "white_segmented_tubers"}, {}, DEC, {"status": "identified", "weed": "florida_betony", "cf": 0.90, "fired": ["R9"]}),
    ("S6", "species", "Dollarweed via R7 after the leaf-stalk answer is unknown",
     {"leaf_type": "round", "leaf_edge": "scalloped", "growth_habit": "creeping"},
     {"site_moisture": "wet_or_irrigated"}, {}, DEC, {"status": "identified", "weed": "dollarweed", "cf": 0.75, "fired": ["R7"]}),
    ("S7", "species", "Crabgrass in summer from R5 alone (season from date)",
     {"leaf_type": "narrow_grass_blade", "growth_habit": "low_spreading_clump"},
     {}, {}, JUL, {"status": "identified", "weed": "crabgrass", "cf": 0.70, "fired": ["R5"]}),
    ("M1", "multiple_rules", "Florida betony R8 + R9 combined",
     {"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed", "underground_parts": "white_segmented_tubers"},
     {}, {}, DEC, {"status": "identified", "weed": "florida_betony", "cf": 0.98, "fired": ["R8", "R9"]}),
    ("M2", "multiple_rules", "Dollarweed R6 + R7 combined",
     {"leaf_type": "round", "leaf_stalk_attachment": "center", "leaf_edge": "scalloped", "growth_habit": "creeping",
      "site_moisture": "wet_or_irrigated"},
     {}, {}, DEC, {"status": "identified", "weed": "dollarweed", "cf": 0.988, "fired": ["R6", "R7"]}),
    ("M3", "multiple_rules", "Crabgrass R4 + R5 combined in summer",
     {"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes", "growth_habit": "low_spreading_clump"},
     {}, {}, JUL, {"status": "identified", "weed": "crabgrass", "cf": 0.985, "fired": ["R4", "R5"]}),
    ("U1", "unknown", "Betony with extra unknown traits (unknown is not negative evidence)",
     {"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed", "leaf_type": "unknown",
      "seedhead": "unknown", "growth_habit": "unknown"},
     {}, {}, DEC, {"status": "identified", "weed": "florida_betony", "cf": 0.80}),
    ("U2", "unknown", "Everything unknown",
     {t: "unknown" for t in ("leaf_type", "seedhead", "growth_habit", "leaf_edge", "stem_shape", "leaf_arrangement")},
     {}, {}, DEC, {"status": "unable_to_identify"}),
    ("C1", "conflict", "Crabgrass R4 (0.95) vs betony R9 (0.90): lead 0.05, unresolved",
     {"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes", "stem_shape": "square",
      "underground_parts": "white_segmented_tubers"},
     {}, {}, DEC, {"status": "unable_to_identify"}),
    ("C2", "separation", "Betony R8 (0.80) vs crabgrass R5 (0.70): lead 0.10 < 0.15",
     {"leaf_type": "narrow_grass_blade", "growth_habit": "low_spreading_clump", "stem_shape": "square",
      "leaf_arrangement": "opposite", "leaf_edge": "toothed"},
     {}, {}, JUL, {"status": "unable_to_identify"}),
    ("C3", "separation", "Crabgrass R4 (0.95) vs betony R8 (0.80): lead exactly 0.15 -> identified",
     {"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes", "stem_shape": "square",
      "leaf_arrangement": "opposite", "leaf_edge": "toothed"},
     {}, {}, DEC, {"status": "identified", "weed": "crabgrass", "cf": 0.95}),
    ("L1", "low_confidence", "No rule fires and no useful question remains",
     {"leaf_type": "other", "stem_shape": "round", "seedhead": "none_visible"},
     {}, {}, DEC, {"status": "unable_to_identify"}),
    ("F1", "followup", "Two follow-ups answered unknown -> unable after 2 attempts",
     {"stem_shape": "square", "leaf_edge": "toothed"},
     {}, {}, DEC, {"status": "unable_to_identify", "followups": 2}),
    ("F2", "followup", "leaf_type unknown: system asks leaf_type, then leaf-stalk attachment",
     {"leaf_edge": "scalloped"},
     {"leaf_type": "round", "leaf_stalk_attachment": "center"}, {}, DEC,
     {"status": "identified", "weed": "dollarweed", "followups": 2}),
    ("P1", "photo", "Blurry close-up -> R1", {"leaf_type": "round"}, {}, {"closeup_sharp": False}, DEC,
     {"status": "photo_retake", "photo_rules": ["R1"]}),
    ("P2", "photo", "Close-up under 640 px -> R1", {"leaf_type": "round"}, {}, {"closeup_size_ok": False}, DEC,
     {"status": "photo_retake", "photo_rules": ["R1"]}),
    ("P3", "photo", "Wide photo missing -> R2", {"leaf_type": "round"}, {}, {"wide_present": False}, DEC,
     {"status": "photo_retake", "photo_rules": ["R2"]}),
    ("P4", "photo", "User says wide photo does not show whole patch -> R2",
     {"leaf_type": "round", "wide_photo_shows_whole_patch": "no"}, {}, {}, DEC,
     {"status": "photo_retake", "photo_rules": ["R2"]}),
    ("P5", "photo", "Dark wide photo -> R3", {"leaf_type": "round"}, {}, {"wide_exposure_ok": False}, DEC,
     {"status": "photo_retake", "photo_rules": ["R3"]}),
]


def run_case(kb, engine, case):
    _, _, _, traits, answers, photo_over, today, _ = case
    s = Session(kb, engine, today=lambda: today)
    s.photo_facts = {**GOOD, **photo_over}
    r = s.add_traits(dict(traits))
    asked = []
    while r["status"] == "needs_followup":
        t = r["followup"]["trait"]
        asked.append(t)
        r = s.answer_followup(t, answers.get(t, "unknown"))
    return r, asked


def check(expected, r):
    fired = [f["rule_id"] for f in r["explanation"]["fired_rules"]]
    top = r["candidates"][0] if r["candidates"] else None
    ok = r["status"] == expected["status"]
    if "weed" in expected:
        ok &= r["result"] is not None and r["result"]["weed_id"] == expected["weed"]
    if "cf" in expected:
        ok &= top is not None and abs(top["certainty"] - expected["cf"]) < 1e-3
    if "fired" in expected:
        ok &= fired == expected["fired"]
    if "followups" in expected:
        ok &= r["followups_used"] == expected["followups"]
    if "photo_rules" in expected:
        ok &= [p["rule_id"] for p in r["photo_requests"]] == expected["photo_rules"]
    return ok, fired


def part_a(repeat: int):
    kb = KnowledgeBase().load()
    engine = InferenceEngine(kb)
    rows = []
    for case in CASES:
        cid, cat, desc, *_, expected = case
        times = []
        for _ in range(repeat):
            t0 = time.perf_counter()
            r, asked = run_case(kb, engine, case)
            times.append((time.perf_counter() - t0) * 1000)
        ok, fired = check(expected, r)
        rows.append({
            "id": cid, "category": cat, "description": desc, "expected": expected,
            "actual": {"status": r["status"], "weed": r["result"]["weed_id"] if r["result"] else None,
                       "followups_asked": asked, "followups_used": r["followups_used"],
                       "photo_rules": [p["rule_id"] for p in r["photo_requests"]],
                       "decision_rule": r["explanation"]["decision_rule"],
                       "decision_reason": r["explanation"]["decision"].get("reason")},
            "fired_rules": fired,
            "candidate_cfs": {c["weed_id"]: c["certainty"] for c in r["candidates"]},
            "time_ms_median": round(statistics.median(times), 4), "time_ms_max": round(max(times), 4),
            "pass": ok,
        })
    return rows


def part_b():
    from gatorweed.photo_checker import Photo, PhotoChecker
    try:
        PhotoChecker().check(Photo("closeup", "probe.jpg", b"probe"))
    except NotImplementedError:
        return {"status": "skipped", "reason": "PhotoChecker not implemented on this branch (feature/multimedia-ui not merged)"}
    import numpy as np
    from PIL import Image, ImageFilter
    from app import create_app

    def img(size=(1000, 800), blur=0, bright=1.0):
        a = np.random.default_rng(0).integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)
        im = Image.fromarray((a * bright).clip(0, 255).astype(np.uint8))
        im = im.filter(ImageFilter.GaussianBlur(blur)) if blur else im
        b = io.BytesIO()
        im.save(b, "JPEG", quality=95)
        return b.getvalue()

    cases = [("E1", "good synthetic photos", {}, {}, True), ("E2", "blurred close-up", {"blur": 8}, {}, False),
             ("E3", "close-up 400x300", {"size": (400, 300)}, {}, False), ("E4", "very dark wide", {}, {"bright": 0.05}, False)]
    rows = []
    for cid, desc, ck, wk, expect_valid in cases:
        c = create_app(secret_key="eval").test_client()
        t0 = time.perf_counter()
        body = c.post("/api/photos/validate", content_type="multipart/form-data",
                      data={"closeup": (io.BytesIO(img(**ck)), "c.jpg", "image/jpeg"),
                            "wide": (io.BytesIO(img(**wk)), "w.jpg", "image/jpeg")}).get_json()
        ms = (time.perf_counter() - t0) * 1000
        rows.append({"id": cid, "description": desc, "expected_valid": expect_valid,
                     "actual_valid": body["photos_valid"], "photo_rules": [p["rule_id"] for p in body["photo_requests"]],
                     "time_ms": round(ms, 2), "pass": body["photos_valid"] == expect_valid})
    return {"status": "ran", "images": "synthetic random-texture JPEGs generated in code", "cases": rows}


def to_markdown(report):
    a = report["part_a"]
    lines = [f"# GatorWeed evaluation ({report['generated_at']})", "",
             f"Commit `{report['git_commit']}`, Python {report['python']}, {report['platform']}. "
             f"Each scenario was repeated {report['repeat']} times; times are wall-clock per full scenario.", "",
             "## Part A: rule-engine scenarios (photo stage uses injected facts, no image processing)", "",
             f"**{report['summary']['part_a_passed']}/{report['summary']['part_a_total']} scenarios passed.**", "",
             "| ID | Category | Scenario | Expected | Actual | Rules fired | Top CFs | Follow-ups | Median ms | Pass |",
             "|----|----------|----------|----------|--------|-------------|---------|-----------|-----------|------|"]
    for r in a:
        exp = r["expected"]["status"] + (f" / {r['expected']['weed']}" if "weed" in r["expected"] else "")
        act = r["actual"]["status"] + (f" / {r['actual']['weed']}" if r["actual"]["weed"] else "")
        rules = ", ".join(r["actual"]["photo_rules"] or r["fired_rules"]) or "-"
        if r["actual"]["decision_rule"]:
            rules += f" -> {r['actual']['decision_rule']}"
        top = ", ".join(f"{k} {v:.3f}" for k, v in list(r["candidate_cfs"].items())[:2]) or "-"
        fu = ", ".join(r["actual"]["followups_asked"]) or "-"
        lines.append(f"| {r['id']} | {r['category']} | {r['description']} | {exp} | {act} | {rules} | {top} | {fu} | "
                     f"{r['time_ms_median']:.3f} | {'PASS' if r['pass'] else 'FAIL'} |")
    b = report["part_b"]
    lines += ["", "## Part B: end-to-end with the real PhotoChecker", ""]
    if b["status"] == "skipped":
        lines.append(f"Skipped: {b['reason']}.")
    else:
        lines += [f"Images: {b['images']}.", "", "| ID | Case | Expected valid | Actual valid | Photo rules | ms | Pass |",
                  "|----|------|----------------|--------------|-------------|----|------|"]
        for r in b["cases"]:
            lines.append(f"| {r['id']} | {r['description']} | {r['expected_valid']} | {r['actual_valid']} | "
                         f"{', '.join(r['photo_rules']) or '-'} | {r['time_ms']} | {'PASS' if r['pass'] else 'FAIL'} |")
    lines += ["", "_Scenarios are constructed from the Milestone 2 rule table to exercise each rule and decision path. "
              "They measure whether the implementation behaves as designed, not botanical accuracy on real field photos._"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=50)
    args = ap.parse_args()
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip() or "unknown"
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        commit += "+uncommitted" if dirty else ""
    except OSError:
        commit = "unknown"
    rows = part_a(args.repeat)
    report = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"), "git_commit": commit,
        "python": platform.python_version(), "platform": platform.platform(), "repeat": args.repeat,
        "part_a": rows, "part_b": part_b(),
        "summary": {"part_a_total": len(rows), "part_a_passed": sum(r["pass"] for r in rows)},
    }
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    md = to_markdown(report)
    for name in (f"evaluation_{stamp}", "evaluation_latest"):
        (out / f"{name}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (out / f"{name}.md").write_text(md, encoding="utf-8")
    print(md)
    return 0 if report["summary"]["part_a_passed"] == report["summary"]["part_a_total"] else 1


if __name__ == "__main__":
    sys.exit(main())
