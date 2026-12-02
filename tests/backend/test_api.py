"""Flask API integration tests. PhotoChecker is MOCKED with FakePhotoChecker (see fakes.py).

These test the HTTP layer, sessions and the engine together, but not real image processing.
Real image processing is covered by tests marked `e2e`."""
import pytest

from app import create_app

from .conftest import SPECIES_CASES, jpg, upload
from .fakes import UnimplementedPhotoChecker


def identify(client, traits):
    return client.post("/api/identify", json={"traits": traits})


# ---- read-only endpoints ---------------------------------------------------------------------
def test_index(client):
    assert client.get("/").status_code == 200


def test_traits_endpoint(client):
    traits = client.get("/api/traits").get_json()["traits"]
    ids = [t["id"] for t in traits]
    assert len(ids) == 12 and "leaf_stalk_attachment" in ids and "wide_photo_shows_whole_patch" in ids
    for t in traits:
        assert {"id", "entry", "question", "allowed_values", "used_by"} <= set(t)
        assert (t["allowed_values"][-1]["value"] == "unknown") == t["allow_unknown"]


def test_weeds_endpoint(client):
    weeds = client.get("/api/weeds").get_json()["weeds"]
    assert [w["id"] for w in weeds] == ["dollarweed", "florida_betony", "chamberbitter", "crabgrass"]
    assert client.get("/api/weeds/crabgrass").get_json()["scientific_name"] == "Digitaria spp."
    assert client.get("/api/weeds/crabgrass").get_json()["rules"] == ["R4", "R5"]
    r = client.get("/api/weeds/kudzu")
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "not_found"


# ---- photo validation (mocked checker) -----------------------------------------------------
def test_validate_good_photos(client, fake_checker):
    body = upload(client).get_json()
    assert body["photos_valid"] is True and body["photo_requests"] == []
    assert body["photos"]["closeup"]["present"] and body["photos"]["wide"]["present"]
    assert body["season"] == {"value": "other", "source": "system_clock", "date": "2026-12-02"}
    assert fake_checker.calls == ["leaf.jpg", "patch.jpg"]


@pytest.mark.parametrize("closeup, wide, form, rules", [
    ("blurry.jpg", "patch.jpg", {}, ["R1"]),
    ("small.jpg", "patch.jpg", {}, ["R1"]),
    (None, "patch.jpg", {}, ["R1"]),
    ("leaf.jpg", None, {}, ["R2"]),
    ("leaf.jpg", "patch.jpg", {"wide_photo_shows_whole_patch": "no"}, ["R2"]),
    ("leaf.jpg", "dark.jpg", {}, ["R3"]),
    ("dark_blurry.jpg", "patch.jpg", {}, ["R1", "R3"]),
])
def test_validate_photo_rules(client, closeup, wide, form, rules):
    body = upload(client, closeup=closeup, wide=wide, **form).get_json()
    assert body["photos_valid"] is False
    assert [p["rule_id"] for p in body["photo_requests"]] == rules


def test_season_from_photo_date(client):
    body = upload(client, closeup="summer_leaf.jpg").get_json()
    assert body["season"]["value"] == "summer" and body["season"]["source"] == "photo_date"


def test_photo_errors(client):
    r = client.post("/api/photos/validate", data={"closeup": (jpg("x.gif")[0], "x.gif", "image/gif")},
                    content_type="multipart/form-data")
    assert r.status_code == 415 and r.get_json()["error"]["code"] == "unsupported_media_type"
    r = upload(client, extra="1")
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "invalid_photo_field"
    r = upload(client, wide_photo_shows_whole_patch="maybe")
    assert r.status_code == 400


def test_file_too_large(client):
    big = (__import__("io").BytesIO(b"0" * (11 * 1024 * 1024)), "big.jpg", "image/jpeg")
    r = client.post("/api/photos/validate", data={"closeup": big}, content_type="multipart/form-data")
    assert r.status_code == 413 and r.get_json()["error"]["code"] == "file_too_large"


def test_photo_checker_unavailable():
    c = create_app(photo_checker=UnimplementedPhotoChecker(), secret_key="t").test_client()
    r = upload(c)
    assert r.status_code == 503 and r.get_json()["error"]["code"] == "photo_checker_unavailable"


# ---- identification over HTTP ------------------------------------------------------------
@pytest.mark.parametrize("weed", sorted(SPECIES_CASES))
def test_full_flow_each_species(client, weed):
    checklist, followups = SPECIES_CASES[weed]
    assert upload(client).get_json()["photos_valid"]
    r = identify(client, {**checklist, "wide_photo_shows_whole_patch": "yes"}).get_json()
    while r["status"] == "needs_followup":
        t = r["followup"]["trait"]
        r = client.post("/api/followup", json={"trait": t, "value": followups[t]}).get_json()
    assert r["status"] == "identified" and r["result"]["weed_id"] == weed
    assert r["reference"]["images"]


def test_identify_before_photos_requests_photos(client):
    r = identify(client, {"leaf_type": "round"}).get_json()
    assert r["status"] == "photo_retake" and {p["rule_id"] for p in r["photo_requests"]} == {"R1", "R2"}


def test_identify_whole_patch_no_triggers_r2(client):
    upload(client)
    r = identify(client, {"leaf_type": "round", "wide_photo_shows_whole_patch": "no"}).get_json()
    assert r["status"] == "photo_retake" and [p["rule_id"] for p in r["photo_requests"]] == ["R2"]


def test_session_persists_and_is_isolated(client, fake_checker):
    upload(client)
    r = identify(client, {"leaf_type": "round", "leaf_edge": "scalloped"}).get_json()
    assert r["status"] == "needs_followup"
    other = create_app(photo_checker=fake_checker, secret_key="test").test_client()
    r2 = other.post("/api/followup", json={"trait": "leaf_stalk_attachment", "value": "center"})
    assert r2.status_code == 409                                  # a different browser has no pending question
    r = client.post("/api/followup", json={"trait": "leaf_stalk_attachment", "value": "center"}).get_json()
    assert r["status"] == "identified" and r["attempt"] == 2       # same browser: photos + traits remembered


def test_reset_clears_session(client):
    upload(client)
    identify(client, {"leaf_type": "round", "leaf_edge": "scalloped"})
    assert client.post("/api/reset").get_json() == {"status": "reset"}
    r = client.post("/api/followup", json={"trait": "leaf_stalk_attachment", "value": "center"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "no_active_identification"
    assert identify(client, {"leaf_type": "round"}).get_json()["status"] == "photo_retake"   # photos cleared too


def test_repeated_identify_does_not_inflate(client):
    upload(client)
    t = {"stem_shape": "square", "underground_parts": "white_segmented_tubers"}
    a = identify(client, t).get_json()
    b = identify(client, t).get_json()
    assert a["result"]["certainty"] == b["result"]["certainty"] == 0.9


# ---- invalid inputs -------------------------------------------------------------------------
@pytest.mark.parametrize("kwargs, code", [
    ({"data": "not json", "content_type": "application/json"}, "invalid_json"),
    ({"json": {"leaf_type": "round"}}, "invalid_json"),
    ({"json": {"traits": ["round"]}}, "invalid_json"),
    ({"json": {"traits": {"petal_count": "5"}}}, "unknown_trait"),
    ({"json": {"traits": {"leaf_type": "triangular"}}}, "invalid_trait_value"),
    ({"json": {"traits": {"wide_photo_shows_whole_patch": "unknown"}}}, "invalid_trait_value"),
])
def test_identify_invalid_input(client, kwargs, code):
    r = client.post("/api/identify", **kwargs)
    assert r.status_code == 400 and r.get_json()["error"]["code"] == code


def test_followup_invalid_input(client):
    assert client.post("/api/followup", json={"trait": "leaf_edge"}).status_code == 400
    r = client.post("/api/followup", json={"trait": "leaf_edge", "value": "toothed"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "no_active_identification"
    upload(client)
    identify(client, {"leaf_type": "round", "leaf_edge": "scalloped"})
    r = client.post("/api/followup", json={"trait": "leaf_stalk_attachment", "value": "middle"})
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "invalid_trait_value"
    r = client.post("/api/followup", json={"trait": "stem_shape", "value": "square"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "unexpected_followup_trait"


def test_unknown_route_and_method(client):
    assert client.get("/api/nope").get_json()["error"]["code"] == "not_found"
    r = client.get("/api/identify")
    assert r.status_code == 405 and r.get_json()["error"]["code"] == "method_not_allowed"


# ---- regression tests from the PR #1 review ---------------------------------------------------
def _two_photos():
    return {"closeup": jpg("leaf.jpg"), "wide": jpg("patch.jpg")}


def test_exif_style_photo_date_does_not_crash():
    from .fakes import FakePhotoChecker

    class ExifDateChecker(FakePhotoChecker):
        def to_facts(self, result):
            facts = super().to_facts(result)
            facts[f"{result.role}_date"] = "2026:07:15 10:00:00"      # raw EXIF DateTimeOriginal format
            return facts

    c = create_app(photo_checker=ExifDateChecker(), secret_key="t").test_client()
    r = c.post("/api/photos/validate", data=_two_photos(), content_type="multipart/form-data")
    assert r.status_code == 200
    assert r.get_json()["season"] == {"value": "summer", "source": "photo_date", "date": "2026-07-15"}


def test_garbage_photo_date_falls_back_to_clock():
    from .fakes import FakePhotoChecker

    class BadDateChecker(FakePhotoChecker):
        def to_facts(self, result):
            return {**super().to_facts(result), f"{result.role}_date": "not a date"}

    c = create_app(photo_checker=BadDateChecker(), today=lambda: __import__("datetime").date(2026, 12, 2),
                   secret_key="t").test_client()
    body = c.post("/api/photos/validate", data=_two_photos(), content_type="multipart/form-data").get_json()
    assert body["season"]["source"] == "system_clock"


def test_uploaded_photo_counts_as_present_even_if_checker_omits_key():
    from .fakes import FakePhotoChecker

    class NoPresentKey(FakePhotoChecker):
        def to_facts(self, result):
            facts = super().to_facts(result)
            facts.pop(f"{result.role}_present")
            return facts

    c = create_app(photo_checker=NoPresentKey(), secret_key="t").test_client()
    body = c.post("/api/photos/validate", data=_two_photos(), content_type="multipart/form-data").get_json()
    assert body["photos_valid"] is True


def test_invalid_whole_patch_answer_keeps_previous_photos(client):
    upload(client)
    assert upload(client, wide_photo_shows_whole_patch="maybe").status_code == 400
    r = identify(client, {"stem_shape": "square", "underground_parts": "white_segmented_tubers"}).get_json()
    assert r["status"] == "identified"


@pytest.mark.parametrize("bad", [None, 1, 1.5, True, [], ["round"], {}, "", "ROUND", "round "])
def test_fuzzed_trait_values_never_500(client, bad):
    for r in (client.post("/api/identify", json={"traits": {"leaf_type": bad}}),
              client.post("/api/followup", json={"trait": bad, "value": bad}),
              client.post("/api/identify", json=bad)):
        assert r.status_code < 500


def test_secret_key_not_hardcoded_and_cookie_flags():
    a, b = create_app(), create_app()
    assert a.secret_key != b.secret_key and len(a.secret_key) >= 32
    assert a.config["SESSION_COOKIE_HTTPONLY"] and a.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_session_store_is_bounded(kb, engine):
    from gatorweed.session import SessionStore
    store = SessionStore(kb, engine)
    first, _ = store.get(None)
    for _ in range(SessionStore.MAX_SESSIONS + 10):
        store.get(None)
    assert len(store) == SessionStore.MAX_SESSIONS
    assert store.get(first)[0] != first                 # oldest session was evicted -> new id issued
