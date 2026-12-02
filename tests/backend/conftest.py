import datetime
import io

import pytest

from app import create_app
from gatorweed.inference import InferenceEngine
from gatorweed.knowledge_base import KnowledgeBase
from gatorweed.session import Session

from .fakes import FakePhotoChecker

DEC = datetime.date(2026, 12, 2)          # demo date: season = "other"
GOOD_PHOTO_FACTS = {f"{r}_{s}": True for r in ("closeup", "wide") for s in ("present", "size_ok", "sharp", "exposure_ok")}

# Checklist answers that should lead to each weed (the follow-up answers are given in `followups`)
SPECIES_CASES = {
    "crabgrass": ({"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes", "growth_habit": "low_spreading_clump"}, {}),
    "dollarweed": ({"leaf_type": "round", "leaf_edge": "scalloped", "growth_habit": "creeping"}, {"leaf_stalk_attachment": "center"}),
    "florida_betony": ({"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed"}, {}),
    "chamberbitter": ({"leaf_type": "small_leaflets_two_rows", "growth_habit": "upright"}, {"seed_capsules_under_branch": "yes"}),
}


@pytest.fixture(scope="session")
def kb():
    return KnowledgeBase().load()


@pytest.fixture(scope="session")
def engine(kb):
    return InferenceEngine(kb)


@pytest.fixture
def make_session(kb, engine):
    def _make(photos_ok=True, today=DEC):
        s = Session(kb, engine, today=lambda: today)
        if photos_ok:
            s.photo_facts = dict(GOOD_PHOTO_FACTS)
        return s
    return _make


@pytest.fixture
def fake_checker():
    return FakePhotoChecker()


@pytest.fixture
def client(fake_checker):
    app = create_app(photo_checker=fake_checker, today=lambda: DEC, secret_key="test")
    app.config["TESTING"] = True
    return app.test_client()


def jpg(name):
    return (io.BytesIO(b"fake-bytes"), name, "image/jpeg")


def upload(client, closeup="leaf.jpg", wide="patch.jpg", **form):
    data = dict(form)
    if closeup:
        data["closeup"] = jpg(closeup)
    if wide:
        data["wide"] = jpg(wide)
    return client.post("/api/photos/validate", data=data, content_type="multipart/form-data")
