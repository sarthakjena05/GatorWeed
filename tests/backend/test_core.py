"""Unit tests: Fact, WorkingMemory, Rule, KnowledgeBase, CF combination (no Flask, no photos)."""
import json
import shutil

import pytest

from gatorweed.facts import Fact, WorkingMemory
from gatorweed.inference import InferenceEngine
from gatorweed.knowledge_base import KnowledgeBase, TraitError

M2_RULE_TABLE = {   # rule id -> (conclusion, CF) exactly as in Milestone 2 section 1.2
    "R4": ("crabgrass", 0.95), "R5": ("crabgrass", 0.70), "R6": ("dollarweed", 0.95), "R7": ("dollarweed", 0.75),
    "R8": ("florida_betony", 0.80), "R9": ("florida_betony", 0.90), "R10": ("chamberbitter", 0.95),
}


def test_fact_matches_condition():
    f = Fact("leaf_type", "round")
    assert f.matches({"fact": "leaf_type", "equals": "round"})
    assert not f.matches({"fact": "leaf_type", "equals": "narrow_grass_blade"})
    assert not f.matches({"fact": "leaf_edge", "equals": "round"})


def test_working_memory_ignores_unknown():
    wm = WorkingMemory()
    wm.add(Fact("leaf_type", "unknown"))
    wm.add(Fact("stem_shape", "square"))
    assert not wm.has("leaf_type") and wm.get("leaf_type") is None
    assert wm.has("stem_shape") and wm.has("stem_shape", "square") and not wm.has("stem_shape", "round")


def test_knowledge_base_has_all_twelve_rules_with_m2_cfs(kb):
    assert [r.id for r in kb.rules] == [f"R{i}" for i in range(1, 13)]
    assert [r.stage for r in kb.rules] == ["photo"] * 3 + ["identify"] * 7 + ["decision"] * 2
    for rid, (weed, cf) in M2_RULE_TABLE.items():
        r = kb.rule(rid)
        assert (r.conclusion, r.cf) == (weed, cf)
    assert kb.settings["cf_threshold"] == 0.60 and kb.settings["min_lead"] == 0.15
    assert set(kb.profiles) == {"dollarweed", "florida_betony", "chamberbitter", "crabgrass"}


def test_rule_and_or_semantics(kb):
    r6 = kb.rule("R6")
    wm = WorkingMemory()
    wm.add(Fact("leaf_type", "round"))
    wm.add(Fact("leaf_edge", "scalloped"))
    assert not r6.is_satisfied(wm) and r6.missing(wm) == ["leaf_stalk_attachment"] and not r6.is_blocked(wm)
    wm.add(Fact("leaf_stalk_attachment", "edge"))
    assert r6.is_blocked(wm) and not r6.is_satisfied(wm)
    r1 = kb.rule("R1")            # OR rule
    wm2 = WorkingMemory()
    wm2.add(Fact("closeup_present", True))
    wm2.add(Fact("closeup_sharp", False))
    assert r1.is_satisfied(wm2)
    assert "IF" in r6.explain() and "dollarweed" in r6.explain()


def test_combine_cf_formula():
    c = InferenceEngine.combine_cf
    assert c(0.0, 0.8) == pytest.approx(0.8)
    assert c(0.8, 0.9) == pytest.approx(0.98)
    assert c(0.95, 0.75) == pytest.approx(0.9875)
    assert c(c(0.5, 0.5), 0.5) == pytest.approx(0.875)
    assert c(0.3, 0.6) == pytest.approx(c(0.6, 0.3))       # order does not matter


def test_kb_validate_rejects_bad_rules(tmp_path, kb):
    for name in ("traits.json", "weeds.json", "rules.json"):
        shutil.copy(kb.data_dir / name, tmp_path / name)
    doc = json.loads((tmp_path / "rules.json").read_text(encoding="utf-8"))
    doc["rules"][3]["conditions"][0]["equals"] = "triangular"     # not an allowed leaf_type
    (tmp_path / "rules.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="not allowed"):
        KnowledgeBase(tmp_path).load()


def test_validate_traits(kb):
    kb.validate_traits({"leaf_type": "round", "stem_shape": "unknown"})
    with pytest.raises(TraitError) as e:
        kb.validate_trait("petal_count", "5")
    assert e.value.code == "unknown_trait"
    with pytest.raises(TraitError) as e:
        kb.validate_trait("leaf_type", "triangular")
    assert e.value.code == "invalid_trait_value"
    with pytest.raises(TraitError):                       # whole-patch question has no "unknown" (M2: Yes / No)
        kb.validate_trait("wide_photo_shows_whole_patch", "unknown")
