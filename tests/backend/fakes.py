"""Test double for gatorweed.photo_checker.PhotoChecker (MOCK: not the real image processing).

The filename controls the result, so backend tests do not depend on Rushil's OpenCV code:
  "blurry" -> sharpness fails, "small" -> size fails, "dark" -> brightness fails, "summer" -> EXIF date in July.
"""
from gatorweed.photo_checker import PhotoQualityResult


class FakePhotoChecker:
    def __init__(self):
        self.calls = []

    def check(self, photo):
        self.calls.append(photo.filename)
        name = photo.filename.lower()
        checks = {"format": True, "size": "small" not in name, "sharpness": "blurry" not in name,
                  "brightness": "dark" not in name}
        date = "2026-07-15" if "summer" in name else None
        return PhotoQualityResult(role=photo.role, is_valid=all(checks.values()), checks=checks,
                                  metrics={"fake": 1.0}, date_taken=date,
                                  messages=[] if all(checks.values()) else ["fake failure"])

    def to_facts(self, result):
        r = result.role
        return {f"{r}_present": True, f"{r}_size_ok": result.checks["size"], f"{r}_sharp": result.checks["sharpness"],
                f"{r}_exposure_ok": result.checks["brightness"], f"{r}_date": result.date_taken}


class UnimplementedPhotoChecker:
    def check(self, photo):
        raise NotImplementedError

    def to_facts(self, result):
        raise NotImplementedError
