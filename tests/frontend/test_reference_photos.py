"""PhotoChecker on REAL photographs (the licensed reference photos in static/images/).

Each photo is checked as-is, then after a controlled degradation. These are the cases the checker must get
right; known limitations (over-exposure that keeps the MEAN under 220) are measured in
tests/frontend/photo_checker_report.py and documented there, not asserted here.
"""
import glob
import io
from pathlib import Path

import pytest
from PIL import Image, ImageEnhance, ImageFilter

from gatorweed.photo_checker import Photo, PhotoChecker

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = sorted(glob.glob(str(ROOT / "static" / "images" / "*" / "*.jpg")))

pytestmark = pytest.mark.skipif(not REFERENCE, reason="no reference photos in static/images/")


def jpeg(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def check(img: Image.Image):
    return PhotoChecker().check(Photo("closeup", "ref.jpg", jpeg(img)))


@pytest.fixture(params=REFERENCE, ids=lambda p: "/".join(Path(p).parts[-2:]))
def photo(request):
    return Image.open(request.param).convert("RGB")


def test_every_reference_photo_has_a_contract_path():
    weeds = {"dollarweed", "florida_betony", "chamberbitter", "crabgrass"}
    found = {(Path(p).parent.name, Path(p).name) for p in REFERENCE}
    assert found == {(w, f) for w in weeds for f in ("closeup.jpg", "wide.jpg")}


def test_real_photo_passes(photo):
    res = check(photo)
    assert res.is_valid, (res.metrics, res.messages)


def test_real_photo_blurred_fails_sharpness(photo):
    res = check(photo.filter(ImageFilter.GaussianBlur(6)))
    assert not res.checks["sharpness"], res.metrics


def test_real_photo_darkened_fails_brightness(photo):
    res = check(ImageEnhance.Brightness(photo).enhance(0.2))
    assert not res.checks["brightness"] and "too dark" in " ".join(res.messages), res.metrics


def test_real_photo_downscaled_fails_size(photo):
    res = check(photo.resize((photo.width // 3, photo.height // 3)))
    assert not res.checks["size"], res.metrics
