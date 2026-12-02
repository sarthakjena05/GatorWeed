"""Session-level flow: follow-up selection, the two-follow-up limit, season. Photo facts are injected (no checker)."""
import datetime

import pytest

from gatorweed.knowledge_base import TraitError

from .conftest import SPECIES_CASES


@pytest.mark.parametrize("weed", sorted(SPECIES_CASES))
def test_four_species_via_checklist_then_followups(make_session, weed):
    checklist, followups = SPECIES_CASES[weed]
    s = make_session()
    r = s.add_traits(checklist)
    asked = []
    while r["status"] == "needs_followup":
        trait = r["followup"]["trait"]
        asked.append(trait)
        r = s.answer_followup(trait, followups[trait])
    assert r["status"] == "identified" and r["result"]["weed_id"] == weed
    assert asked == list(followups)                       # exactly the follow-ups M2 expects for this weed
    assert r["reference"]["id"] == weed and r["explanation"]["decision_rule"] == "R12"


def test_followup_respects_ask_when(make_session):
    s = make_session()
    r = s.add_traits({"leaf_edge": "scalloped"})          # leaf_type unknown -> must ask leaf_type before attachment
    assert r["followup"]["trait"] == "leaf_type"
    r = s.answer_followup("leaf_type", "round")
    assert r["followup"]["trait"] == "leaf_stalk_attachment"


def test_followup_targets_top_two_candidates(make_session):
    s = make_session()
    r = s.add_traits({"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes",
                      "stem_shape": "square", "underground_parts": "white_segmented_tubers"})
    assert r["status"] == "needs_followup"
    assert r["followup"]["target_weed"] in {"crabgrass", "florida_betony"}


def test_unable_to_identify_after_two_inconclusive_followups(make_session):
    s = make_session()
    r = s.add_traits({"stem_shape": "square", "leaf_edge": "toothed"})   # R8 and R9 each one answer away
    asked = []
    for _ in range(2):
        assert r["status"] == "needs_followup"
        asked.append(r["followup"]["trait"])
        r = s.answer_followup(r["followup"]["trait"], "unknown")
    assert asked == ["underground_parts", "leaf_arrangement"]            # R9 (CF 0.90) first, then R8
    assert r["status"] == "unable_to_identify" and r["attempt"] == 3 and r["followups_used"] == 2
    assert "UF/IFAS" in r["explanation"]["summary"]
    with pytest.raises(TraitError) as e:
        s.answer_followup("leaf_edge", "toothed")
    assert e.value.code == "no_active_identification"


def test_unknown_followup_answer_is_not_asked_again(make_session):
    s = make_session()
    r = s.add_traits({"leaf_type": "round", "leaf_edge": "scalloped"})
    assert r["followup"]["trait"] == "leaf_stalk_attachment"
    r = s.answer_followup("leaf_stalk_attachment", "unknown")
    assert r["status"] != "needs_followup" or r["followup"]["trait"] != "leaf_stalk_attachment"


def test_unable_early_when_no_question_can_help(make_session):
    s = make_session()
    r = s.add_traits({"leaf_type": "other", "stem_shape": "round", "seedhead": "none_visible"})
    assert r["status"] == "unable_to_identify" and r["followups_used"] == 0


def test_conflict_unresolved_after_one_followup_ends_early(make_session):
    # crabgrass R4 0.95 vs betony R9 0.90; asking leaf_arrangement (R8) is the only option, and answering
    # "unknown" leaves no rule that can still change the ranking -> unable to identify
    s = make_session()
    r = s.add_traits({"leaf_type": "narrow_grass_blade", "seedhead": "finger_like_spikes",
                      "stem_shape": "square", "underground_parts": "white_segmented_tubers"})
    assert r["status"] == "needs_followup" and r["followup"]["trait"] == "leaf_arrangement"
    r = s.answer_followup("leaf_arrangement", "unknown")
    assert r["status"] == "unable_to_identify" and r["followups_used"] == 1


def test_followup_wrong_trait_rejected(make_session):
    s = make_session()
    r = s.add_traits({"leaf_type": "round", "leaf_edge": "scalloped"})
    with pytest.raises(TraitError) as e:
        s.answer_followup("stem_shape", "square")
    assert e.value.code == "unexpected_followup_trait"
    assert s.pending_followup["trait"] == r["followup"]["trait"]


def test_new_identify_resets_followups(make_session):
    s = make_session()
    s.add_traits({"leaf_type": "round", "leaf_edge": "scalloped"})
    s.answer_followup("leaf_stalk_attachment", "unknown")
    r = s.add_traits({"leaf_type": "round", "leaf_edge": "scalloped"})
    assert r["followups_used"] == 0 and r["followup"]["trait"] == "leaf_stalk_attachment"


def test_no_photos_means_photo_retake(make_session):
    r = make_session(photos_ok=False).add_traits({"leaf_type": "round"})
    assert r["status"] == "photo_retake"
    assert {p["rule_id"] for p in r["photo_requests"]} == {"R1", "R2"}


def test_season_from_clock_and_user_override(make_session):
    traits = {"leaf_type": "narrow_grass_blade", "growth_habit": "low_spreading_clump"}
    summer = make_session(today=datetime.date(2026, 7, 4))
    assert summer.season() == {"value": "summer", "source": "system_clock", "date": "2026-07-04"}
    assert summer.add_traits(traits)["result"]["weed_id"] == "crabgrass"         # R5 (0.70)
    winter = make_session()
    assert winter.add_traits(traits)["status"] != "identified"
    assert winter.add_traits({**traits, "season": "summer"})["status"] == "identified"   # user correction


def test_season_from_photo_date(make_session):
    s = make_session()
    s.photo_facts["closeup_date"] = "2026-08-10"
    assert s.season() == {"value": "summer", "source": "photo_date", "date": "2026-08-10"}


def test_explanation_structure(make_session):
    s = make_session()
    r = s.add_traits({"stem_shape": "square", "leaf_arrangement": "opposite", "leaf_edge": "toothed",
                      "underground_parts": "white_segmented_tubers", "seedhead": "unknown"})
    ex = r["explanation"]
    assert [f["rule_id"] for f in ex["fired_rules"]] == ["R8", "R9"]
    assert ex["fired_rules"][1]["cf_before"] == 0.8 and ex["fired_rules"][1]["cf_after"] == 0.98
    assert ex["fired_rules"][0]["evidence"] == {"stem_shape": "square", "leaf_arrangement": "opposite",
                                                "leaf_edge": "toothed"}
    assert "seedhead" in ex["unknown_traits"] and ex["decision_rule"] == "R12"
    assert any(f["name"] == "season" and f["source"] == "system_clock" for f in ex["facts"])
    assert r["candidates"][0] == {"weed_id": "florida_betony", "common_name": "Florida betony", "certainty": 0.98}
