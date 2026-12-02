"""Inference engine reasoning. Photo facts are supplied directly as Fact objects: no PhotoChecker involved."""
import pytest

from gatorweed.facts import Fact

from .conftest import GOOD_PHOTO_FACTS, SPECIES_CASES


def facts(traits, season="other"):
    fs = [Fact(k, v, source="photo_checker") for k, v in GOOD_PHOTO_FACTS.items()]
    fs.append(Fact("season", season, source="system_clock"))
    return fs + [Fact(k, v) for k, v in traits.items()]


def cfs(ev):
    return {w: round(cf, 4) for w, cf in ev.candidates}


# ---- every identification rule can fire on its own using only questionnaire values -------------
@pytest.mark.parametrize("rule_id", [f"R{i}" for i in range(4, 11)])
def test_each_identification_rule_activates_alone(kb, engine, rule_id):
    rule = kb.rule(rule_id)
    traits = {c["fact"]: c["equals"] for c in rule.conditions}
    for name, value in traits.items():                        # values must exist in the questionnaire
        assert value in kb.allowed_values(name)
    season = traits.pop("season", "other")
    ev = engine.run(facts(traits, season=season))
    assert ev.wm.fired == {rule_id}
    assert ev.candidates[0] == (rule.conclusion, pytest.approx(rule.cf))
    assert ev.conclusive and ev.explanation.decision_rule == "R12"   # every single rule has CF >= 0.70


# ---- four species ----------------------------------------------------------------------------
@pytest.mark.parametrize("weed", sorted(SPECIES_CASES))
def test_four_species_identified(engine, weed):
    checklist, followups = SPECIES_CASES[weed]
    ev = engine.run(facts({**checklist, **followups}))
    assert ev.conclusive and ev.candidates[0][0] == weed


# ---- multiple supporting rules combine -------------------------------------------------------
def test_betony_r8_and_r9_combine(engine):
    ev = engine.run(facts({"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed",
                           "underground_parts": "white_segmented_tubers"}))
    assert ev.wm.fired == {"R8", "R9"}
    assert cfs(ev)["florida_betony"] == pytest.approx(0.98)


def test_dollarweed_r6_and_r7_combine(engine):
    ev = engine.run(facts({"leaf_type": "round", "leaf_stalk_attachment": "center", "leaf_edge": "scalloped",
                           "growth_habit": "creeping", "site_moisture": "wet_or_irrigated"}))
    assert cfs(ev)["dollarweed"] == pytest.approx(0.9875)


def test_crabgrass_r4_and_r5_combine_in_summer(engine):
    t = {"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes", "growth_habit": "low_spreading_clump"}
    assert cfs(engine.run(facts(t, season="summer")))["crabgrass"] == pytest.approx(0.985)
    assert cfs(engine.run(facts(t, season="other")))["crabgrass"] == pytest.approx(0.95)   # R5 needs summer


def test_rerunning_does_not_inflate_cf(engine):
    f = facts({"stem_shape": "square", "underground_parts": "white_segmented_tubers"})
    first, second = engine.run(f), engine.run(f)
    assert cfs(first) == cfs(second) and cfs(first)["florida_betony"] == pytest.approx(0.90)
    assert [r["rule_id"] for r in second.explanation.fired_rules] == ["R9"]


def test_duplicate_facts_do_not_fire_rule_twice(engine):
    f = facts({"stem_shape": "square", "underground_parts": "white_segmented_tubers"})
    ev = engine.run(f + f)
    assert [r["rule_id"] for r in ev.explanation.fired_rules] == ["R9"]


# ---- unknown traits ----------------------------------------------------------------------------
def test_unknown_traits_are_not_negative_evidence(engine):
    base = {"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed"}
    with_unknowns = {**base, "leaf_type": "unknown", "seedhead": "unknown", "underground_parts": "unknown"}
    assert cfs(engine.run(facts(base))) == cfs(engine.run(facts(with_unknowns)))


def test_unknown_leaves_rule_unmet(engine):
    ev = engine.run(facts({"leaf_type": "round", "leaf_stalk_attachment": "unknown", "leaf_edge": "scalloped"}))
    assert not ev.wm.fired and not ev.conclusive


# ---- low confidence / separation / conflict ------------------------------------------------
def test_low_confidence_no_rule_fired(engine):
    ev = engine.run(facts({"leaf_type": "other", "leaf_edge": "smooth"}))
    assert ev.top_cf == 0 and not ev.conclusive
    assert ev.explanation.decision_rule == "R11" and "below 0.60" in ev.explanation.decision["reason"]


def test_conflicting_evidence_insufficient_lead(engine):
    # crabgrass R4 (0.95) vs Florida betony R9 (0.90): lead 0.05 < 0.15
    ev = engine.run(facts({"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes",
                           "stem_shape": "square", "underground_parts": "white_segmented_tubers"}))
    assert ev.top_cf >= 0.60 and ev.lead == pytest.approx(0.05)
    assert not ev.conclusive and "less than 0.15" in ev.explanation.decision["reason"]


def test_insufficient_separation_between_two_weaker_rules(engine):
    # Florida betony R8 (0.80) vs crabgrass R5 (0.70, summer): lead 0.10 < 0.15
    ev = engine.run(facts({"leaf_type": "narrow_grass_blade", "growth_habit": "low_spreading_clump",
                           "stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed"},
                          season="summer"))
    assert cfs(ev)["florida_betony"] == 0.8 and cfs(ev)["crabgrass"] == 0.7
    assert not ev.conclusive


def test_lead_exactly_at_boundary_is_conclusive(engine):
    # R4 crabgrass 0.95 vs R8 Florida betony 0.80 -> lead 0.15 (>= 0.15)
    ev = engine.run(facts({"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes",
                           "stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed"}))
    assert ev.lead == pytest.approx(0.15) and ev.conclusive and ev.candidates[0][0] == "crabgrass"


# ---- photo-quality facts ------------------------------------------------------------------------
@pytest.mark.parametrize("bad_fact, rule", [("closeup_sharp", "R1"), ("closeup_size_ok", "R1"),
                                            ("closeup_present", "R1"), ("wide_present", "R2"),
                                            ("closeup_exposure_ok", "R3"), ("wide_exposure_ok", "R3")])
def test_photo_facts_trigger_photo_rules(engine, bad_fact, rule):
    fs = [f if f.name != bad_fact else Fact(bad_fact, False, source="photo_checker")
          for f in facts({"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes"})]
    ev = engine.run(fs)
    assert [p["rule_id"] for p in ev.photo_requests] == [rule]
    assert not ev.candidates and not ev.wm.conclusions           # identification rules never ran


def test_whole_patch_no_triggers_r2(engine):
    ev = engine.run(facts({"wide_photo_shows_whole_patch": "no", "leaf_type": "round"}))
    assert [p["rule_id"] for p in ev.photo_requests] == ["R2"]


def test_wide_photo_blur_does_not_trigger_rules(engine):
    """M2 R1 checks blur/size for the close-up only; the wide photo is checked for presence and exposure."""
    fs = [f if f.name != "wide_sharp" else Fact("wide_sharp", False) for f in facts({})]
    assert engine.run(fs).photos_ok
