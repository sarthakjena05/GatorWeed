"""Generate test photos in code (no binary fixtures in the repo).

Every image is built from a fixed random seed, so the tests are deterministic.
"""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageFilter

EXIF_IFD_POINTER = 0x8769
TAG_DATETIME_ORIGINAL = 0x9003
TAG_DATETIME = 0x0132
TAG_ORIENTATION = 0x0112


def textured(size=(1000, 800), level=128, spread=60, seed=0) -> Image.Image:
    """A detailed, leaf-like texture: random grey/green noise around a mean level."""
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, spread, (size[1], size[0], 1))
    arr = np.concatenate([noise * 0.8 + level * 0.8, noise + level, noise * 0.6 + level * 0.6], axis=2)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def flat(size=(1000, 800), value=128) -> Image.Image:
    return Image.new("RGB", size, (value, value, value))


def encode(img: Image.Image, fmt="JPEG", date_original: str | None = None, date_modified: str | None = None,
           orientation: int | None = None) -> bytes:
    exif = Image.Exif()
    if date_modified:
        exif[TAG_DATETIME] = date_modified
    if orientation:
        exif[TAG_ORIENTATION] = orientation
    if date_original:
        exif.get_ifd(EXIF_IFD_POINTER)[TAG_DATETIME_ORIGINAL] = date_original
    buf = io.BytesIO()
    kwargs = {"quality": 95} if fmt == "JPEG" else {}
    if len(exif) or date_original:
        kwargs["exif"] = exif.tobytes()
    img.save(buf, fmt, **kwargs)
    return buf.getvalue()


def blurred(img: Image.Image, radius: float) -> Image.Image:
    return img.filter(ImageFilter.GaussianBlur(radius))
