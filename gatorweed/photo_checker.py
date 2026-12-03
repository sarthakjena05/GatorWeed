"""Photo-quality validation (M2 module M2). Owned by Rushil (feature/multimedia-ui).

The interface (class names, fields, method signatures and the to_facts() keys) is fixed by
docs/api_contract.md section 4. Checks judge image QUALITY only: they never identify the species.

How each check works (thresholds are implementation defaults, see docs/milestone2_spec.md section 7):
  size        short side of the image >= MIN_SHORT_SIDE pixels (M2 rule R1: "under 640 pixels")
  sharpness   variance of the Laplacian of the grayscale image, after scaling the short side to 640 px.
              The Laplacian responds to edges, so a blurry photo (few sharp edges) has a low variance.
  brightness  mean grayscale level (0 = black, 255 = white) must be inside [MIN, MAX]
  format      the bytes decode as a JPEG, PNG or WebP image
"""
from __future__ import annotations

import datetime
import io
from dataclasses import asdict, dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps

# EXIF tag numbers (from the EXIF 2.3 standard)
EXIF_IFD_POINTER = 0x8769       # sub-directory that holds the camera tags
TAG_DATETIME_ORIGINAL = 0x9003  # when the photo was taken
TAG_DATETIME = 0x0132           # when the file was last changed (fallback)

# Pillow format names we accept. iPhone JPEGs sometimes decode as "MPO" (multi-picture JPEG).
ACCEPTED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}

# The blur metric is computed at a fixed resolution so the threshold means the same thing for every photo.
BLUR_WORKING_SHORT_SIDE = 640


@dataclass(frozen=True)
class Photo:
    role: str  # "closeup" | "wide"
    filename: str
    data: bytes

    def load(self) -> Image.Image:
        """Decode the bytes into an RGB Pillow image, upright according to its EXIF orientation.

        Raises an exception (from Pillow) if the data is not a decodable image."""
        img = Image.open(io.BytesIO(self.data))
        fmt = img.format
        img.load()                               # force a full decode now, so truncated files fail here
        if fmt not in ACCEPTED_FORMATS:
            raise ValueError(f"Unsupported image format: {fmt}")
        img = ImageOps.exif_transpose(img)       # phones store portrait photos rotated + an orientation tag
        return img.convert("RGB")

    def date_taken(self) -> datetime.date | None:
        """Date from EXIF DateTimeOriginal, else EXIF DateTime, else None. Never raises."""
        try:
            exif = Image.open(io.BytesIO(self.data)).getexif()
            candidates = [exif.get_ifd(EXIF_IFD_POINTER).get(TAG_DATETIME_ORIGINAL), exif.get(TAG_DATETIME)]
        except Exception:
            return None
        for raw in candidates:
            if not raw:
                continue
            try:
                # EXIF stores "YYYY:MM:DD HH:MM:SS"
                return datetime.datetime.strptime(str(raw).strip()[:10], "%Y:%m:%d").date()
            except ValueError:
                continue
        return None


@dataclass
class PhotoQualityResult:
    role: str
    is_valid: bool
    checks: dict[str, bool] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    date_taken: str | None = None
    messages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class PhotoChecker:
    """Checks size, sharpness (Laplacian variance) and brightness. check() must never raise on bad input."""

    MIN_SHORT_SIDE = 640
    MIN_LAPLACIAN_VARIANCE = 100.0
    MIN_MEAN_BRIGHTNESS = 40.0
    MAX_MEAN_BRIGHTNESS = 220.0

    # ------------------------------------------------------------------ individual checks
    def check_size(self, image: Image.Image) -> tuple[bool, dict]:
        width, height = image.size
        short_side = min(width, height)
        return short_side >= self.MIN_SHORT_SIDE, {"width": width, "height": height, "short_side": short_side}

    def check_blur(self, image: Image.Image) -> tuple[bool, dict]:
        gray = np.asarray(image.convert("L"))
        scale = BLUR_WORKING_SHORT_SIDE / min(gray.shape)
        if scale != 1:
            new_size = (max(1, round(gray.shape[1] * scale)), max(1, round(gray.shape[0] * scale)))
            # INTER_AREA is the standard choice for shrinking; INTER_LINEAR for enlarging small images
            gray = cv2.resize(gray, new_size, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        return variance >= self.MIN_LAPLACIAN_VARIANCE, {"laplacian_variance": round(variance, 1)}

    def check_brightness(self, image: Image.Image) -> tuple[bool, dict]:
        mean = float(np.asarray(image.convert("L")).mean())
        ok = self.MIN_MEAN_BRIGHTNESS <= mean <= self.MAX_MEAN_BRIGHTNESS
        return ok, {"mean_brightness": round(mean, 1)}

    # ------------------------------------------------------------------ whole photo
    def check(self, photo: Photo) -> PhotoQualityResult:
        """Run every check on one photo. Never raises: undecodable data gives format=False."""
        try:
            image = photo.load()
        except Exception:
            return PhotoQualityResult(
                role=photo.role, is_valid=False,
                checks={"format": False, "size": False, "sharpness": False, "brightness": False},
                metrics={}, date_taken=None,
                messages=["The file could not be read as a JPEG, PNG or WebP image."])

        size_ok, size_m = self.check_size(image)
        sharp_ok, blur_m = self.check_blur(image)
        bright_ok, bright_m = self.check_brightness(image)
        date = photo.date_taken()

        messages = []
        if not size_ok:
            messages.append(f"The photo is too small ({size_m['short_side']} px on its short side; "
                            f"at least {self.MIN_SHORT_SIDE} px is needed).")
        if not sharp_ok:
            messages.append("The photo looks blurry. Hold the phone steady and tap the leaf to focus.")
        if not bright_ok:
            if bright_m["mean_brightness"] < self.MIN_MEAN_BRIGHTNESS:
                messages.append("The photo is too dark.")
            else:
                messages.append("The photo is washed out (too bright).")

        checks = {"format": True, "size": size_ok, "sharpness": sharp_ok, "brightness": bright_ok}
        return PhotoQualityResult(role=photo.role, is_valid=all(checks.values()), checks=checks,
                                  metrics={**size_m, **blur_m, **bright_m},
                                  date_taken=date.isoformat() if date else None, messages=messages)

    def to_facts(self, result: PhotoQualityResult) -> dict[str, object]:
        """Turn a result into the facts rules R1-R3 test (keys fixed by api_contract.md section 4)."""
        r, ok = result.role, result.checks.get("format", False)
        return {f"{r}_present": True,
                f"{r}_size_ok": ok and bool(result.checks.get("size")),
                f"{r}_sharp": ok and bool(result.checks.get("sharpness")),
                f"{r}_exposure_ok": ok and bool(result.checks.get("brightness")),
                f"{r}_date": result.date_taken}
