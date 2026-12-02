"""END-TO-END tests: real PhotoChecker (Pillow/OpenCV) + Flask + inference engine. No test doubles.

These tests are skipped until Rushil's PhotoChecker implementation is merged into this branch."""
import io

import numpy as np
import pytest
from PIL import Image, ImageFilter

from app import create_app
from gatorweed.photo_checker import Photo, PhotoChecker

pytestmark = pytest.mark.e2e


def _implemented() -> bool:
    try:
        PhotoChecker().check(Photo("closeup", "probe.jpg", b"not an image"))
        return True
    except NotImplementedError:
        return False


if not _implemented():
    pytest.skip("PhotoChecker not implemented on this branch yet (feature/multimedia-ui)", allow_module_level=True)


def image_bytes(size=(1000, 800), blur=0, brightness=1.0) -> bytes:
    rng = np.random.default_rng(0)
    arr = rng.integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)            # high-detail texture
    img = Image.fromarray((arr * brightness).clip(0, 255).astype(np.uint8))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=95)
    return buf.getvalue()


@pytest.fixture
def client():
    return create_app(secret_key="e2e").test_client()


def post(client, closeup: bytes, wide: bytes):
    return client.post("/api/photos/validate",
                       data={"closeup": (io.BytesIO(closeup), "c.jpg", "image/jpeg"),
                             "wide": (io.BytesIO(wide), "w.jpg", "image/jpeg")},
                       content_type="multipart/form-data").get_json()


def test_real_good_photos_then_identify(client):
    body = post(client, image_bytes(), image_bytes())
    assert body["photos_valid"], body
    r = client.post("/api/identify", json={"traits": {"stem_shape": "square", "leaf_arrangement": "opposite",
                                                       "leaf_edge": "toothed"}}).get_json()
    assert r["status"] == "identified" and r["result"]["weed_id"] == "florida_betony"


@pytest.mark.parametrize("closeup, wide, rule", [
    (dict(blur=8), {}, "R1"),
    (dict(size=(400, 300)), {}, "R1"),
    ({}, dict(brightness=0.05), "R3"),
])
def test_real_bad_photos_trigger_rules(client, closeup, wide, rule):
    body = post(client, image_bytes(**closeup), image_bytes(**wide))
    assert not body["photos_valid"]
    assert rule in [p["rule_id"] for p in body["photo_requests"]]


def test_real_corrupt_image_does_not_crash(client):
    body = post(client, b"definitely not a jpeg", image_bytes())
    assert not body["photos_valid"] and "R1" in [p["rule_id"] for p in body["photo_requests"]]
