import pytest

from andaaz_nlp import build_ml_request, build_recipe, validate_model
from mock_ml import mock_ml_response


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


def test_time_duration_does_not_create_vague_ingredient():
    request = build_ml_request("5 minute tak ghee mein bhoono.", dish_hint="gajar ka halwa")
    assert any(item["name"] == "ghee" for item in request["to_quantify"])


def test_repeated_ingredient_is_only_quantified_once():
    request = build_ml_request("Thoda sa doodh daalo. Phir doodh daal kar pakao.")
    matches = [item for item in request["to_quantify"] if item["name"] == "doodh"]
    assert len(matches) == 1
    assert "doodh" in matches[0]["raw_phrase"].lower()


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
    assert known["gajar"] == 200.0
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


def test_repeated_vague_ingredient_keeps_stronger_level():
    request = build_ml_request("Doodh daalo. Phir thoda sa doodh daal kar pakao.")
    matches = [item for item in request["to_quantify"] if item["name"] == "doodh"]
    assert len(matches) == 1
    assert matches[0]["vague_level"] == "low"


def test_unknown_halwa_ingredients_are_kept():
    request = build_ml_request("Khoya aur elaichi daalo.")
    names = {item["name"] for item in request["to_quantify"]}
    assert {"khoya", "elaichi"} <= names


def test_recipe_steps_use_filled_vague_amount():
    request = build_ml_request("Thoda sa ghee daalo.")
    response = mock_ml_response(request)
    recipe = build_recipe(request, response)
    ghee = next(item for item in recipe["ingredients"] if item["name"] == "ghee")
    assert ghee["display"] in recipe["steps"][0]["text"]


def test_piece_counts_use_typical_ingredient_weights():
    request = build_ml_request("Do gajar aur paanch aloo.")
    known = {item["name"]: item["grams"] for item in request["known_ingredients"]}
    assert known["gajar"] == 200.0
    assert known["aloo"] == 750.0


def test_implausible_exact_amount_is_demoted():
    request = build_ml_request("Das gram gajar lo.")
    assert request["known_ingredients"] == []
    assert any("implausible" in warning for warning in request["warnings"])


def test_nfc_and_original_wording_are_preserved():
    request = build_ml_request("थोड़ा सा घी डालो")
    ghee = next(item for item in request["to_quantify"] if item["name"] == "ghee")
    assert ghee["raw_phrase"] == "थोड़ा सा घी"
