"""Unit tests for the REAL PhotoChecker (Pillow + OpenCV). No test doubles.

Images are generated in code (tests/frontend/images.py). These tests check photo QUALITY only.
"""
import datetime

import numpy as np
import pytest
from PIL import Image

from gatorweed.photo_checker import Photo, PhotoChecker, PhotoQualityResult
from tests.frontend.images import blurred, encode, flat, textured

FACT_SUFFIXES = {"_present", "_size_ok", "_sharp", "_exposure_ok", "_date"}


@pytest.fixture
def checker():
    return PhotoChecker()


def run(checker, data: bytes, role="closeup", name="photo.jpg") -> PhotoQualityResult:
    return checker.check(Photo(role, name, data))


# ---------------------------------------------------------------- good photo
def test_good_photo_passes_every_check(checker):
    res = run(checker, encode(textured()))
    assert res.is_valid, res.messages
    assert res.checks == {"format": True, "size": True, "sharpness": True, "brightness": True}
    assert res.messages == []
    assert set(res.metrics) == {"width", "height", "short_side", "laplacian_variance", "mean_brightness"}
    assert (res.metrics["width"], res.metrics["height"], res.metrics["short_side"]) == (1000, 800, 800)


@pytest.mark.parametrize("fmt, ext", [("JPEG", "jpg"), ("PNG", "png"), ("WEBP", "webp")])
def test_all_contract_formats_are_accepted(checker, fmt, ext):
    res = run(checker, encode(textured(), fmt=fmt), name=f"p.{ext}")
    assert res.checks["format"] and res.is_valid


# ---------------------------------------------------------------- size (R1)
@pytest.mark.parametrize("size, ok", [((640, 640), True), ((1000, 640), True), ((639, 1000), False),
                                      ((400, 300), False)])
def test_size_boundary_is_640_on_the_short_side(checker, size, ok):
    res = run(checker, encode(textured(size=size)))
    assert res.checks["size"] is ok
    assert res.metrics["short_side"] == min(size)
    assert any("too small" in m for m in res.messages) is (not ok)


# ---------------------------------------------------------------- blur (R1)
def test_heavy_blur_fails_sharpness(checker):
    res = run(checker, encode(blurred(textured(), 8)))
    assert not res.checks["sharpness"]
    assert res.metrics["laplacian_variance"] < PhotoChecker.MIN_LAPLACIAN_VARIANCE
    assert any("blurry" in m for m in res.messages)


def test_flat_image_has_no_edges_and_fails_sharpness(checker):
    res = run(checker, encode(flat()))
    assert res.metrics["laplacian_variance"] == pytest.approx(0, abs=1)
    assert not res.checks["sharpness"]


def test_more_blur_means_lower_laplacian_variance(checker):
    variances = [run(checker, encode(blurred(textured(), r))).metrics["laplacian_variance"] for r in (0, 1, 3, 8)]
    assert variances == sorted(variances, reverse=True)


def test_blur_metric_does_not_depend_on_resolution(checker):
    """The image is scaled to a 640 px short side first, so a sharp photo stays sharp at any resolution."""
    small = run(checker, encode(textured(size=(800, 640)))).metrics["laplacian_variance"]
    large = run(checker, encode(textured(size=(4000, 3200)))).metrics["laplacian_variance"]
    assert small >= PhotoChecker.MIN_LAPLACIAN_VARIANCE and large >= PhotoChecker.MIN_LAPLACIAN_VARIANCE


# ---------------------------------------------------------------- brightness (R3)
@pytest.mark.parametrize("value, ok, word", [(20, False, "dark"), (40, True, None), (128, True, None),
                                             (220, True, None), (240, False, "washed out")])
def test_brightness_window_is_40_to_220(checker, value, ok, word):
    _, metrics = checker.check_brightness(flat(value=value))
    assert metrics["mean_brightness"] == pytest.approx(value, abs=0.5)
    assert checker.check_brightness(flat(value=value))[0] is ok
    if word:  # full check on a detailed photo; grayscale texture so the mean grey equals the level
        noise = np.random.default_rng(0).normal(value, 10, (800, 1000)).clip(0, 255).astype(np.uint8)
        res = run(checker, encode(Image.fromarray(noise)))
        assert not res.checks["brightness"] and any(word in m for m in res.messages)


# ---------------------------------------------------------------- bad data never raises
@pytest.mark.parametrize("data", [b"", b"definitely not a jpeg", b"\xff\xd8\xff\xe0" + b"\x00" * 50])
def test_corrupt_data_gives_format_false_without_raising(checker, data):
    res = run(checker, data)
    assert not res.is_valid
    assert res.checks == {"format": False, "size": False, "sharpness": False, "brightness": False}
    assert res.metrics == {} and res.date_taken is None and res.messages


def test_truncated_jpeg_is_rejected(checker):
    data = encode(textured())
    assert not run(checker, data[: len(data) // 2]).checks["format"]


def test_gif_renamed_to_jpg_is_rejected(checker):
    import io
    buf = io.BytesIO()
    textured().save(buf, "GIF")
    assert not run(checker, buf.getvalue(), name="sneaky.jpg").checks["format"]


def test_grayscale_and_transparent_images_are_handled(checker):
    gray = textured().convert("L")
    rgba = textured().convert("RGBA")
    assert run(checker, encode(gray)).is_valid
    assert run(checker, encode(rgba, fmt="PNG"), name="a.png").is_valid


# ---------------------------------------------------------------- EXIF date (season)
def test_date_taken_prefers_datetime_original():
    data = encode(textured(), date_original="2026:07:15 10:00:00", date_modified="2026:11:01 09:00:00")
    assert Photo("closeup", "p.jpg", data).date_taken() == datetime.date(2026, 7, 15)


def test_date_taken_falls_back_to_datetime():
    data = encode(textured(), date_modified="2026:11:28 09:00:00")
    assert Photo("closeup", "p.jpg", data).date_taken() == datetime.date(2026, 11, 28)


@pytest.mark.parametrize("data", [None, "garbage", "0000:00:00 00:00:00"])
def test_missing_or_bad_date_gives_none(data):
    raw = encode(textured(), date_original=data) if data else encode(textured())
    assert Photo("closeup", "p.jpg", raw).date_taken() is None
    assert Photo("closeup", "p.jpg", b"not an image").date_taken() is None


def test_check_reports_iso_date(checker):
    res = run(checker, encode(textured(), date_original="2026:06:01 08:30:00"))
    assert res.date_taken == "2026-06-01"


# ---------------------------------------------------------------- orientation
def test_exif_rotation_is_applied_before_measuring(checker):
    """A phone portrait photo is stored landscape with orientation 6 (rotate 90 degrees)."""
    data = encode(textured(size=(1000, 700)), orientation=6)
    img = Photo("closeup", "p.jpg", data).load()
    assert img.size == (700, 1000)
    assert run(checker, data).metrics["short_side"] == 700


# ---------------------------------------------------------------- facts for R1-R3
@pytest.mark.parametrize("role", ["closeup", "wide"])
def test_to_facts_has_exactly_the_contract_keys(checker, role):
    facts = checker.to_facts(run(checker, encode(textured(), date_original="2026:07:04 12:00:00"), role=role))
    assert set(facts) == {role + s for s in FACT_SUFFIXES}
    assert facts == {f"{role}_present": True, f"{role}_size_ok": True, f"{role}_sharp": True,
                     f"{role}_exposure_ok": True, f"{role}_date": "2026-07-04"}


def test_to_facts_reflect_each_failure(checker):
    facts = checker.to_facts(run(checker, encode(blurred(textured(size=(400, 300), level=20, spread=5), 6))))
    assert facts["closeup_present"] is True
    assert facts["closeup_size_ok"] is False and facts["closeup_sharp"] is False
    assert facts["closeup_exposure_ok"] is False


def test_to_facts_all_false_when_format_fails(checker):
    facts = checker.to_facts(run(checker, b"junk", role="wide"))
    assert facts == {"wide_present": True, "wide_size_ok": False, "wide_sharp": False,
                     "wide_exposure_ok": False, "wide_date": None}


def test_result_to_dict_is_json_friendly(checker):
    import json
    d = run(checker, encode(textured())).to_dict()
    assert json.loads(json.dumps(d)) == d
    assert set(d) == {"role", "is_valid", "checks", "metrics", "date_taken", "messages"}


def test_check_does_not_identify_species(checker):
    """Quality only: the result must not contain any weed or trait information."""
    text = str(run(checker, encode(textured())).to_dict()).lower()
    for word in ("dollarweed", "betony", "chamberbitter", "crabgrass", "leaf_type"):
        assert word not in text
