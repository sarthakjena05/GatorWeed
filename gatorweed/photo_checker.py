"""Photo-quality validation (M2 module M2). Owned by Rushil (feature/multimedia-ui).

The interface (class names, fields, method signatures and the to_facts() keys) is fixed by
docs/api_contract.md section 4. Rushil implements the method bodies. Checks judge image QUALITY only:
they never identify the species.
"""
from __future__ import annotations

import datetime
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Photo:
    role: str  # "closeup" | "wide"
    filename: str
    data: bytes

    def load(self):  # -> PIL.Image.Image
        raise NotImplementedError("Photo.load is implemented on feature/multimedia-ui")

    def date_taken(self) -> datetime.date | None:
        raise NotImplementedError("Photo.date_taken is implemented on feature/multimedia-ui")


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

    def check_size(self, image) -> tuple[bool, dict]:
        raise NotImplementedError

    def check_blur(self, image) -> tuple[bool, dict]:
        raise NotImplementedError

    def check_brightness(self, image) -> tuple[bool, dict]:
        raise NotImplementedError

    def check(self, photo: Photo) -> PhotoQualityResult:
        raise NotImplementedError("PhotoChecker.check is implemented on feature/multimedia-ui")

    def to_facts(self, result: PhotoQualityResult) -> dict[str, object]:
        raise NotImplementedError
