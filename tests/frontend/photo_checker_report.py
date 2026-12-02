"""Measure the real PhotoChecker on the licensed reference photos and controlled degradations of them.

Run:  python tests/frontend/photo_checker_report.py
Writes results/photo_checker_latest.json and results/photo_checker_latest.md. Every number in those files is
produced by this script (nothing is typed in by hand).

Degradations (each applied to every reference photo):
  original      the photo as stored                         expected: pass
  blur_r3       Gaussian blur, radius 3 px                  expected: fail sharpness (R1)
  blur_r6       Gaussian blur, radius 6 px                  expected: fail sharpness (R1)
  dark_x0.2     brightness x 0.2                            expected: fail brightness (R3)
  bright_x3     brightness x 3 (highlights clip at 255)     expected: fail brightness (R3)
  small_1/3     resized to one third                        expected: fail size (R1)
"""
from __future__ import annotations

import datetime
import glob
import io
import json
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageEnhance, ImageFilter  # noqa: E402

from gatorweed.photo_checker import Photo, PhotoChecker  # noqa: E402

REPEATS = 5

VARIANTS = {
    "original": (lambda im: im, None),
    "blur_r3": (lambda im: im.filter(ImageFilter.GaussianBlur(3)), "sharpness"),
    "blur_r6": (lambda im: im.filter(ImageFilter.GaussianBlur(6)), "sharpness"),
    "dark_x0.2": (lambda im: ImageEnhance.Brightness(im).enhance(0.2), "brightness"),
    "bright_x3": (lambda im: ImageEnhance.Brightness(im).enhance(3.0), "brightness"),
    "small_1/3": (lambda im: im.resize((im.width // 3, im.height // 3)), "size"),
}


def jpeg(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def main() -> None:
    checker = PhotoChecker()
    rows = []
    for path in sorted(glob.glob(str(ROOT / "static" / "images" / "*" / "*.jpg"))):
        name = "/".join(Path(path).parts[-2:])
        base = Image.open(path).convert("RGB")
        for variant, (fn, must_fail) in VARIANTS.items():
            data = jpeg(fn(base))
            times = []
            for _ in range(REPEATS):
                t0 = time.perf_counter()
                res = checker.check(Photo("closeup", "x.jpg", data))
                times.append((time.perf_counter() - t0) * 1000)
            expected_valid = must_fail is None
            correct = res.is_valid if expected_valid else not res.checks[must_fail]
            rows.append({"photo": name, "variant": variant, "expected": "pass" if expected_valid else f"fail {must_fail}",
                         "is_valid": res.is_valid, "checks": res.checks, "metrics": res.metrics,
                         "correct": correct, "median_ms": round(statistics.median(times), 1)})

    summary = {}
    for v in VARIANTS:
        sub = [r for r in rows if r["variant"] == v]
        summary[v] = {"correct": sum(r["correct"] for r in sub), "total": len(sub)}
    all_ms = [r["median_ms"] for r in rows]
    meta = {"generated": datetime.datetime.now().isoformat(timespec="seconds"), "python": platform.python_version(),
            "platform": platform.platform(), "repeats": REPEATS,
            "thresholds": {"min_short_side": checker.MIN_SHORT_SIDE, "min_laplacian_variance": checker.MIN_LAPLACIAN_VARIANCE,
                           "brightness": [checker.MIN_MEAN_BRIGHTNESS, checker.MAX_MEAN_BRIGHTNESS]},
            "timing_ms": {"median": statistics.median(all_ms), "max": max(all_ms)}}

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / "photo_checker_latest.json").write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows}, indent=1))

    lines = [f"# PhotoChecker on real photos ({meta['generated']})", "",
             f"Python {meta['python']}, {meta['platform']}. {len({r['photo'] for r in rows})} licensed reference photos "
             f"(`static/images/`, see `static/images/ATTRIBUTION.md`), each checked as-is and after 5 controlled "
             f"degradations. Times are the median of {REPEATS} runs of `PhotoChecker.check()` per image, including JPEG decoding.", "",
             f"Thresholds: short side >= {checker.MIN_SHORT_SIDE} px, Laplacian variance >= {checker.MIN_LAPLACIAN_VARIANCE}, "
             f"mean brightness in [{checker.MIN_MEAN_BRIGHTNESS}, {checker.MAX_MEAN_BRIGHTNESS}].", "",
             "## Summary", "", "| Variant | Expected | Correct |", "|---------|----------|---------|"]
    for v, (_, must_fail) in VARIANTS.items():
        s = summary[v]
        lines.append(f"| {v} | {'pass' if must_fail is None else 'fail ' + must_fail} | {s['correct']}/{s['total']} |")
    total_ok = sum(s["correct"] for s in summary.values())
    lines += ["", f"**{total_ok}/{len(rows)} correct overall.** Check time: median {meta['timing_ms']['median']:.1f} ms, "
              f"max {meta['timing_ms']['max']:.1f} ms per photo.", "",
              "## Every case", "",
              "| Photo | Variant | Expected | Result | Short side | Laplacian var. | Mean brightness | ms | Correct |",
              "|-------|---------|----------|--------|-----------|----------------|-----------------|----|---------|"]
    for r in rows:
        m = r["metrics"]
        lines.append(f"| {r['photo']} | {r['variant']} | {r['expected']} | {'valid' if r['is_valid'] else 'invalid'} | "
                     f"{m.get('short_side')} | {m.get('laplacian_variance')} | {m.get('mean_brightness')} | {r['median_ms']} | "
                     f"{'yes' if r['correct'] else '**no**'} |")
    misses = [r for r in rows if not r["correct"]]
    if misses:
        lines += ["", "## Misses", ""]
        for r in misses:
            lines.append(f"- {r['photo']} / {r['variant']}: mean brightness {r['metrics'].get('mean_brightness')} "
                         f"is inside the window, so the photo was accepted.")
        lines += ["", "The brightness check uses the **mean** grey level (M2 section 7). Brightening a photo 3x clips its "
                  "highlights to white, but if enough of the photo stays mid-grey the mean can remain at or below 220. "
                  "A possible improvement is to also fail photos where a large fraction of pixels is clipped (e.g. >= 250)."]
    (out / "photo_checker_latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:20]))


if __name__ == "__main__":
    main()
