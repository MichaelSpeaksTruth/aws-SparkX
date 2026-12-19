import csv
from pathlib import Path

import pytest

from andaaz_nlp import (
    ANCHOR_INGREDIENTS,
    ANCHOR_MIN_GRAMS,
    CANONICAL_NAMES,
    DENSITY_G_PER_ML,
    DISH_FAMILIES,
    DISH_HINTS,
    INGREDIENT_ALIASES,
    ML_SUPPORTED_DISHES,
    build_ml_request,
    build_recipe,
    fill_line,
    identify_dish,
    validate_model,
)
from mock_ml import mock_ml_response
from llm_extractor import build_ml_request_llm, vague_level as llm_vague_level


def test_gajar_ka_halwa_end_to_end():
    transcript = (
        "Ek kilo gajar kaddukas kar lo. "
        "Ab thoda sa ghee daalo, phir doodh daal ke pakne do "
        "jab tak gaadha na ho jaaye."
    )
    request = build_ml_request(transcript)
    assert request["dish"]["name"] == "gajar ka halwa"
    assert request["anchor"] == {"ingredient": "gajar", "grams": 1000.0, "source": "stated"}
    assert {item["name"] for item in request["known_ingredients"]} == {"gajar"}
    assert {item["name"] for item in request["to_quantify"]} == {"ghee", "doodh"}

    recipe = build_recipe(request, mock_ml_response(request))
    assert recipe["title"] == "Gajar Ka Halwa"
    ghee = next(item for item in recipe["ingredients"] if item["name"] == "ghee")
    assert "thoda sa ghee" in ghee["cook_said"]
    assert "tbsp" in ghee["display"]
    assert not ghee["flag_for_user"]
    assert not validate_model(request, "ml_request")
    assert not validate_model(recipe, "final_recipe")


def test_vague_level_and_unresolved_response():
    request = build_ml_request(
        "Chutki bhar namak daalo aur thoda sa ghee daalo.",
        dish_hint="dal",
    )
    assert {item["vague_level"] for item in request["to_quantify"]} >= {"pinch", "low"}

    response = mock_ml_response(request)
    for result in response["results"]:
        if next(item for item in request["to_quantify"] if item["id"] == result["id"])["name"] == "namak":
            result["grams"] = None
            result["confidence"] = 0.2
            result["method"] = "unresolved"

    recipe = build_recipe(request, response)
    namak = next(item for item in recipe["ingredients"] if item["name"] == "namak")
    assert namak["grams"] is None
    assert namak["flag_for_user"] is True
    assert namak["cook_said"]
    assert "chutki bhar" in namak["cook_said"].lower()


def test_request_response_mismatch_is_rejected():
    request = build_ml_request("Thoda sa ghee daalo.", dish_hint="gajar ka halwa")
    response = mock_ml_response(request)
    response["request_id"] = "wrong-id"
    with pytest.raises(ValueError, match="request_id"):
        build_recipe(request, response)


def test_quantity_is_not_assigned_to_every_ingredient():
    request = build_ml_request(
        "Ek kilo gajar kaddukas kar lo. Thoda sa ghee daalo, phir doodh daal ke pakne do.",
    )
    assert request["anchor"] == {"ingredient": "gajar", "grams": 1000.0, "source": "stated"}
    assert [item["name"] for item in request["known_ingredients"]] == ["gajar"]
    assert {item["name"] for item in request["to_quantify"]} == {"ghee", "doodh"}


def test_dish_and_ingredient_matching_use_words():
    khichdi = build_ml_request("Ek cup chawal aur thoda sa ghee daalo.", dish_hint="khichdi")
    assert khichdi["dish"]["name"] == "khichdi"

    dal = build_ml_request("Daalo thoda sa ghee aur namak.", dish_hint="dal")
    assert dal["dish"]["name"] == "dal"

    devanagari = build_ml_request("Do kilo आलू aur चम्मच चीनी daalo.")
    known_names = {item["name"] for item in devanagari["known_ingredients"]}
    assert "aloo" in known_names


def test_number_words_spoon_and_cup_are_exact():
    request = build_ml_request("Do kilo gajar aur do chammach cheeni daalo.")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert known["gajar"] == 2000.0
    assert "cheeni" not in known
    assert "cheeni" in {item["name"] for item in request["to_quantify"]}


@pytest.mark.parametrize(
    ("dish", "anchor", "ingredient"),
    [
        ("lauki ka halwa", "lauki", "lauki"),
        ("moong dal halwa", "moong_dal", "moong dal"),
        ("badam halwa", "badam", "badam"),
        ("atta halwa", "atta", "atta"),
        ("besan laddu", "besan", "besan"),
    ],
)
def test_ml_stat_dishes_use_their_configured_anchor(dish, anchor, ingredient):
    transcript = f"Ek kilo {ingredient} lo. {dish} banate hain."
    request = build_ml_request(transcript)
    assert request["dish"]["name"] == dish
    assert request["anchor"] == {"ingredient": anchor, "grams": 1000.0, "source": "stated"}


def test_stats_anchor_names_have_aliases_and_volume_densities():
    stats_anchors = {ANCHOR_INGREDIENTS[dish] for dish in ML_SUPPORTED_DISHES}
    assert stats_anchors <= set(INGREDIENT_ALIASES)
    assert stats_anchors <= set(CANONICAL_NAMES)
    assert stats_anchors <= set(DENSITY_G_PER_ML)
    assert stats_anchors <= set(ANCHOR_MIN_GRAMS)
    assert ANCHOR_MIN_GRAMS["doodh"] == 200.0
    assert ANCHOR_MIN_GRAMS["sooji"] == 20.0
    assert len(ML_SUPPORTED_DISHES) == 29


def test_vendored_ml_ingredient_aliases_are_loaded():
    alias_file = Path(__file__).resolve().parents[1] / "ingredient_aliases.csv"
    with alias_file.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            assert row["alias"] in INGREDIENT_ALIASES[row["canonical"]]


def test_every_ml_stats_dish_has_an_exact_nlp_match():
    assert ML_SUPPORTED_DISHES <= set(DISH_HINTS)
    assert ML_SUPPORTED_DISHES <= set(DISH_FAMILIES)
    assert {identify_dish(dish)["name"] for dish in ML_SUPPORTED_DISHES} == ML_SUPPORTED_DISHES


def test_ml_anchor_minimums_are_used_by_regex_extractor():
    below_milk_min = build_ml_request("150 g doodh lo.", dish_hint="kheer")
    assert below_milk_min["anchor"] is None
    assert below_milk_min["known_ingredients"] == []

    above_sooji_min = build_ml_request("25 g sooji lo.", dish_hint="sooji halwa")
    assert above_sooji_min["anchor"] == {
        "ingredient": "sooji",
        "grams": 25.0,
        "source": "stated",
    }


def test_ml_volume_densities_are_used_for_anchor_ingredients():
    request = build_ml_request("Ek cup besan lo.", dish_hint="besan laddu")
    assert request["anchor"]["grams"] == pytest.approx(120.0)


def test_dish_hint_aliases_are_canonicalized():
    request = build_ml_request("Ek kilo lauki lo.", dish_hint="ghiya ka halwa")
    assert request["dish"]["name"] == "lauki ka halwa"
    assert request["anchor"]["ingredient"] == "lauki"


def test_time_duration_does_not_create_vague_ingredient():
    request = build_ml_request("5 minute tak ghee mein bhoono.", dish_hint="gajar ka halwa")
    assert any(item["name"] == "ghee" for item in request["to_quantify"])


def test_repeated_ingredient_keeps_each_vague_occurrence():
    request = build_ml_request("Thoda sa doodh daalo. Phir doodh daal kar pakao.")
    matches = [item for item in request["to_quantify"] if item["name"] == "doodh"]
    assert len(matches) == 2
    assert len({item["occurrence_id"] for item in matches}) == 2
    assert [item["vague_level"] for item in matches] == ["low", "unspecified"]


def test_aloo_sabzi_anchor_and_real_steps_are_carried():
    request = build_ml_request(
        "Paanch aloo barik kaat lo. Ghee mein bhoono jab tak pak jaaye.",
        dish_hint="aloo sabzi",
    )
    assert request["anchor"] == {"ingredient": "aloo", "grams": 750.0, "source": "estimated"}
    assert request["steps"]
    assert "barik kaat lo" in request["steps"][0]["text"]

    recipe = build_recipe(request, mock_ml_response(request))
    assert recipe["steps"][0]["text"] == "Paanch aloo barik kaat lo."


def test_nearest_quantity_wins_across_ingredients():
    request = build_ml_request("Ghee do chammach, gajar ek kilo.")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert "ghee" not in known
    assert known["gajar"] == 1000.0
    assert request["anchor"]["ingredient"] == "gajar"


def test_counts_belong_to_their_own_ingredient():
    request = build_ml_request("Do gajar aur paanch aloo.")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert known["gajar"] == 160.0
    assert known["aloo"] == 750.0


def test_dhai_kilo_is_two_and_a_half_kilo():
    request = build_ml_request("Dhai kilo gajar.")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert known["gajar"] == 2500.0


def test_verb_do_is_not_a_gajar_count():
    request = build_ml_request("Phir dal do gajar.")
    assert not any(item["name"] == "gajar" and item["grams"] == 200.0 for item in request["known_ingredients"])


def test_devanagari_numbers_units_and_ingredients():
    request = build_ml_request("एक किलो गाजर। थोड़ा सा घी डालो।")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert known["gajar"] == 1000.0
    assert request["dish"]["name"] == "gajar ka halwa"
    assert "ghee" in {item["name"] for item in request["to_quantify"]}


def test_verb_dal_and_generic_sabzi_do_not_false_match_dishes():
    assert build_ml_request("Gobhi dal ke pakao.", dish_hint=None)["dish"]["name"] != "dal"
    assert build_ml_request("Paneer ki sabzi bana lo.", dish_hint=None)["dish"]["name"] != "aloo sabzi"


def test_duration_sentence_keeps_ghee_as_vague():
    request = build_ml_request("5 minute tak ghee mein bhoono.", dish_hint="gajar ka halwa")
    assert any(item["name"] == "ghee" for item in request["to_quantify"])


def test_repeated_vague_ingredient_keeps_each_level():
    request = build_ml_request("Doodh daalo. Phir thoda sa doodh daal kar pakao.")
    matches = [item for item in request["to_quantify"] if item["name"] == "doodh"]
    assert len(matches) == 2
    assert [item["vague_level"] for item in matches] == ["unspecified", "low"]


def test_unknown_halwa_ingredients_are_kept():
    request = build_ml_request("Khoya aur elaichi daalo.")
    names = {item["name"] for item in request["to_quantify"]}
    assert {"khoya", "elaichi"} <= names


def test_recipe_steps_use_filled_vague_amount():
    request = build_ml_request("Thoda sa ghee daalo.")
    response = mock_ml_response(request)
    recipe = build_recipe(request, response)
    ghee = next(item for item in recipe["ingredients"] if item["name"] == "ghee")
    assert "tbsp ghee" in recipe["steps"][0]["text"]


def test_request_carries_vague_term_category_and_ingredient():
    request = build_ml_request("Thoda sa ghee daalo.")
    item = request["to_quantify"][0]
    assert item["name"] == "ghee"
    assert item["vague_word"] == "thoda sa"
    assert item["category"] == "range"


@pytest.mark.parametrize(
    ("phrase", "level", "word", "category"),
    [
        ("thoda sa", "low", "thoda sa", "range"),
        ("zara sa", "low", "zara sa", "range"),
        ("andaaz se", "mid", "andaaz se", "range"),
        ("theek-thaak", "mid", "theek-thaak", "range"),
        ("bahut sara", "high", "bahut sara", "range"),
        ("khub", "high", "khub", "range"),
        ("chutki bhar", "pinch", "chutki bhar", "fixed"),
        ("barik sa", "texture", "barik sa", "texture"),
        ("gul jaaye", "texture", "gul jaaye", "texture"),
    ],
)
def test_all_ml_lookup_vague_phrases_are_recognized(phrase, level, word, category):
    request = build_ml_request(f"{phrase} ghee daalo.")
    item = request["to_quantify"][0]
    assert item["vague_level"] == level
    assert item["vague_word"] == word
    assert item["category"] == category


def test_llm_vague_classifier_covers_taste_phrases_from_lexicon():
    assert llm_vague_level("namak swaad ke hisaab") == "to_taste"
    assert llm_vague_level("स्वाद के अनुसार") == "to_taste"


def test_known_raw_phrase_includes_ingredient_and_original_units():
    request = build_ml_request("Ek kilo gajar lo.")
    assert request["known_ingredients"][0]["raw_phrase"] == "Ek kilo gajar"


def test_piece_counts_use_typical_ingredient_weights():
    request = build_ml_request("Do gajar aur paanch aloo.")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert known["gajar"] == 160.0
    assert known["aloo"] == 750.0


def test_implausible_exact_amount_is_demoted():
    request = build_ml_request("Das gram gajar lo.")
    assert request["known_ingredients"] == []
    assert any("implausible" in warning for warning in request["warnings"])


def test_nfc_and_original_wording_are_preserved():
    request = build_ml_request("थोड़ा सा घी डालो")
    ghee = next(item for item in request["to_quantify"] if item["name"] == "ghee")
    assert ghee["raw_phrase"] == "थोड़ा सा घी"


def test_daal_verb_is_not_dish_but_explicit_daal_dish_is_detected():
    verb = build_ml_request("Gobhi lo, namak daal do aur ghee daal ke pakao.")
    devanagari_verb = build_ml_request("गोभी में दाल डालो।")
    dish = build_ml_request("Aaj daal banate hain.")
    assert verb["dish"]["name"] != "dal"
    assert devanagari_verb["dish"]["name"] != "dal"
    assert dish["dish"]["name"] == "dal"


def test_gajar_sabzi_is_not_misclassified_as_gajar_halwa():
    request = build_ml_request("Gajar matar ki sabzi banate hain. Ek kilo gajar lo.")
    assert request["dish"]["name"] == "unknown dish"


def test_devanagari_fraction_and_vague_terms_are_normalized():
    exact = build_ml_request("आधा किलो आलू छील लो।", dish_hint="aloo sabzi")
    vague = build_ml_request("चुटकी भर नमक डालो।")
    assert exact["known_ingredients"][0]["grams"] == 500.0
    assert exact["known_ingredients"][0]["raw_phrase"] == "आधा किलो आलू"
    assert vague["to_quantify"][0]["vague_word"] == "chutki bhar"
    assert vague["to_quantify"][0]["category"] == "fixed"


def test_vague_term_does_not_leak_to_neighbouring_ingredient():
    request = build_ml_request(
        "Ek kilo gajar lo. Thoda sa ghee daalo, phir doodh daal ke pakne do."
    )
    vague = {item["name"]: item for item in request["to_quantify"]}
    assert vague["ghee"]["vague_word"] == "thoda sa"
    assert vague["doodh"]["vague_word"] == "unspecified"
    assert vague["doodh"]["raw_phrase"] == "doodh"


def test_exact_and_vague_mentions_of_same_ingredient_remain_separate():
    request = build_ml_request("Doodh daalo. Baad mein ek glass doodh daalo.")
    assert [item["name"] for item in request["known_ingredients"]] == ["doodh"]
    assert [item["name"] for item in request["to_quantify"]] == ["doodh"]


def test_same_sentence_repeated_vague_additions_are_replaced_independently():
    request = build_ml_request(
        "Ek kilo gajar lo. Thoda sa doodh daalo, phir thoda sa doodh aur daalo."
    )
    milk_items = [item for item in request["to_quantify"] if item["name"] == "doodh"]
    assert len(milk_items) == 2
    assert milk_items[0]["source_span"] != milk_items[1]["source_span"]

    recipe = build_recipe(request, mock_ml_response(request))
    repeated_step = next(step for step in recipe["steps"] if "phir" in step["text"].lower())
    assert repeated_step["text"].count("cup doodh") == 2
    assert len({item["occurrence_id"] for item in recipe["ingredients"] if item["name"] == "doodh"}) == 2


def test_repeated_exact_amounts_are_assigned_to_their_own_occurrence():
    request = build_ml_request("Ek cup doodh daalo, phir do cup doodh daalo.")
    milk_items = [item for item in request["known_ingredients"] if item["name"] == "doodh"]
    assert [item["grams"] for item in milk_items] == pytest.approx([240.0, 480.0])
    assert [item["raw_phrase"] for item in milk_items] == ["Ek cup doodh", "do cup doodh"]
    assert len({item["occurrence_id"] for item in milk_items}) == 2


def test_devanagari_occurrence_replacements_preserve_ingredient_spelling():
    request = build_ml_request(
        "एक किलो गाजर लो। थोड़ा सा दूध डालो, फिर ज़्यादा दूध डालो।"
    )
    recipe = build_recipe(request, mock_ml_response(request))
    repeated_step = next(step for step in recipe["steps"] if "फिर" in step["text"])
    assert repeated_step["text"].count("दूध") == 2
    assert "थोड़ा सा" not in repeated_step["text"]
    assert "ज़्यादा" not in repeated_step["text"]


def test_anchor_is_not_reported_complete_when_an_addition_is_vague():
    request = build_ml_request(
        "Ek kilo gajar lo. Thoda sa gajar aur daalo.",
        dish_hint="gajar ka halwa",
    )
    assert request["anchor"] is None
    assert any("incomplete" in warning for warning in request["warnings"])


def test_anchor_sums_multiple_exact_additions_of_its_ingredient():
    request = build_ml_request(
        "Ek kilo gajar lo. Do kilo gajar aur lo.",
        dish_hint="gajar ka halwa",
    )
    assert request["anchor"] == {"ingredient": "gajar", "grams": 3000.0, "source": "stated"}


def test_fill_line_handles_shared_vague_phrase_and_unresolved_items():
    items = [
        {
            "name": "elaichi",
            "display": "about 1 to 3 g",
            "cook_said": "Thoda sa elaichi",
            "confidence": 0.7,
            "flag_for_user": False,
        },
        {
            "name": "khoya",
            "display": "about 50 to 150 g",
            "cook_said": "Thoda sa elaichi aur khoya",
            "confidence": 0.7,
            "flag_for_user": False,
        },
    ]
    text, replacements = fill_line("Thoda sa elaichi aur khoya daal do.", items)
    assert text == "1-3 g elaichi aur 50-150 g khoya daal do."
    assert {replacement["ingredient"] for replacement in replacements} == {"elaichi", "khoya"}


def test_high_confidence_fixed_vague_quantity_is_filled():
    request = build_ml_request("Chutki bhar namak daalo.")
    response = mock_ml_response(request)
    response["results"][0]["grams"] = {"low": 0.5, "mid": 0.5, "high": 0.5}
    response["results"][0]["confidence"] = 1.0
    recipe = build_recipe(request, response)
    assert "0.5 g namak" in recipe["steps"][0]["text"]


def _llm_ingredient(name, quantity_type, phrase, index=0, value=None, unit=None, vague_phrase=None):
    return {
        "name": name,
        "spoken_name": None,
        "quantity_type": quantity_type,
        "value": value,
        "unit": unit,
        "vague_phrase": vague_phrase,
        "raw_phrase": phrase,
        "chunk_index": index,
    }


def test_structured_extractor_validates_grounding_and_keeps_full_lines():
    transcript = [
        {"text": "Ek kilo gajar lo.", "timestamp_sec": 4.0},
        {"text": "Ab thoda sa ghee daalo.", "timestamp_sec": 9.0},
    ]
    extraction = {
        "dish": {"name": "gajar ka halwa", "confidence": 0.95},
        "ingredients": [
            _llm_ingredient("gajar", "exact", "Ek kilo gajar", index=0, value=1, unit="kg"),
            _llm_ingredient("ghee", "vague", "thoda sa ghee", index=1, vague_phrase="thoda sa"),
        ],
        "steps": [{"text": "Ab thoda sa ghee daalo.", "cue": None, "chunk_index": 1}],
    }
    request = build_ml_request_llm(transcript, lambda system, user, schema: extraction, fallback=None)
    assert [step["text"] for step in request["steps"]] == [line["text"] for line in transcript]
    assert request["steps"][1]["timestamp_sec"] == 9.0
    assert request["to_quantify"][0]["vague_word"] == "thoda sa"
    assert request["to_quantify"][0]["name"] == "ghee"
    assert request["anchor"] == {"ingredient": "gajar", "grams": 1000.0, "source": "stated"}


def test_structured_extractor_uses_new_ml_dish_anchor_and_density():
    extraction = {
        "dish": {"name": "moong dal halwa", "confidence": 0.95},
        "ingredients": [
            _llm_ingredient("moong_dal", "exact", "Ek cup moong dal", value=1, unit="cup"),
        ],
        "steps": [],
    }
    request = build_ml_request_llm(
        "Ek cup moong dal lo. Moong dal halwa banao.",
        lambda system, user, schema: extraction,
        fallback=None,
    )
    assert request["dish"]["name"] == "moong dal halwa"
    assert request["anchor"]["ingredient"] == "moong_dal"
    assert request["anchor"]["grams"] == pytest.approx(240 * DENSITY_G_PER_ML["moong_dal"])


def test_structured_extractor_preserves_repeated_ingredient_additions():
    transcript = [
        {"text": "Ek kilo gajar lo.", "timestamp_sec": 1.0},
        {"text": "Thoda sa doodh daalo.", "timestamp_sec": 5.0},
        {"text": "Bahut sara doodh daalo.", "timestamp_sec": 12.0},
    ]
    extraction = {
        "dish": {"name": "gajar ka halwa", "confidence": 0.95},
        "ingredients": [
            _llm_ingredient("gajar", "exact", "Ek kilo gajar", index=0, value=1, unit="kg"),
            _llm_ingredient("doodh", "vague", "Thoda sa doodh", index=1, vague_phrase="thoda sa"),
            _llm_ingredient("doodh", "vague", "Bahut sara doodh", index=2, vague_phrase="bahut sara"),
        ],
        "steps": [],
    }
    request = build_ml_request_llm(
        transcript,
        lambda system, user, schema: extraction,
        fallback=None,
    )
    milk_items = [item for item in request["to_quantify"] if item["name"] == "doodh"]
    assert [item["vague_word"] for item in milk_items] == ["thoda sa", "bahut sara"]
    assert len({item["id"] for item in milk_items}) == 2
    assert len({item["occurrence_id"] for item in milk_items}) == 2
    recipe = build_recipe(request, mock_ml_response(request))
    milk_steps = [step["text"] for step in recipe["steps"] if "doodh" in step["text"]]
    assert len(milk_steps) == 2
    assert all("doodh" in text and "sa" not in text for text in milk_steps)


def test_structured_extractor_uses_regex_fallback_and_surfaces_failure():
    calls = []

    def invalid_model(system, user, schema):
        calls.append(True)
        return {"dish": {}}

    request = build_ml_request_llm("Thoda sa ghee daalo.", invalid_model, max_attempts=2)
    assert len(calls) == 2
    assert "regex fallback used" in request["warnings"][-1]
    assert request["to_quantify"][0]["vague_word"] == "thoda sa"


def test_structured_extractor_drops_ungrounded_or_unrelated_items():
    extraction = {
        "dish": {"name": "gajar ka halwa", "confidence": 0.9},
        "ingredients": [
            _llm_ingredient("gajar", "exact", "ek kilo ghee", value=1, unit="kg"),
            _llm_ingredient("ghee", "vague", "gajar", vague_phrase="thoda sa"),
        ],
        "steps": [],
    }
    request = build_ml_request_llm(
        "ek kilo gajar lo",
        lambda system, user, schema: extraction,
        fallback=None,
    )
    assert request["known_ingredients"] == []
    assert any("not grounded" in warning for warning in request["warnings"])
    assert any("does not contain" in warning for warning in request["warnings"])


def test_fill_line_is_compact_and_does_not_break_partial_words():
    item = {
        "name": "ghee",
        "display": "about 3 to 5 tbsp",
        "cook_said": "thoda sa ghee",
        "confidence": 0.7,
        "flag_for_user": False,
    }
    assert fill_line("Ab thoda sa ghee daalo.", [item])[0] == "Ab 3-5 tbsp ghee daalo."
    cut = {**item, "cook_said": "thoda sa ghee daalo aur p"}
    assert fill_line("thoda sa ghee daalo aur pakao.", [cut])[0] == "thoda sa ghee daalo aur pakao."
