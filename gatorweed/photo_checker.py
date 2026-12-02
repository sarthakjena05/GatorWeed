"""Photo-quality validation. Owned by Rushil (feature/multimedia-ui).

The interface (class names, fields and method signatures) is fixed by docs/api_contract.md section 4.
Rushil implements the body of PhotoChecker.check(). Checks judge image QUALITY only, never the species.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Photo:
    role: str  # "closeup" | "wide"
    filename: str
    data: bytes


@dataclass
class PhotoQualityResult:
    role: str
    is_valid: bool
    checks: dict[str, bool] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class PhotoChecker:
    """Validates resolution, sharpness (Laplacian variance) and brightness. Must never raise on bad input."""

    def check(self, photo: Photo) -> PhotoQualityResult:  # pragma: no cover - implemented by Rushil
        raise NotImplementedError("PhotoChecker.check is implemented on feature/multimedia-ui")
