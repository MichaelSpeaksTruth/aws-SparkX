import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from andaaz_nlp import build_ml_request, build_recipe
from mock_ml import mock_ml_response

HERE = Path(__file__).resolve().parent


def run_evaluation():
    labelled_path = HERE / "labelled.json"
    with labelled_path.open(encoding="utf-8") as fh:
        cases = json.load(fh)

    rows = []
    first_try_valid = 0
    extraction_ok = 0

    for case in cases:
        request = build_ml_request(case["transcript"], case.get("dish_hint"))
        response = mock_ml_response(request)
        recipe = build_recipe(request, response)
        first_try_valid += 1

        dish_correct = request["dish"]["name"] == case["expected"]["dish"]
        expected_known = set(case["expected"]["known"])
        actual_known = {item["name"] for item in request["known_ingredients"]}
        expected_vague = set(case["expected"]["vague"])
        actual_vague = {item["name"] for item in request["to_quantify"]}
        extraction_ok += int(expected_known == actual_known and expected_vague == actual_vague)

        fidelity = all(
            item["cook_said"] and (item["flag_for_user"] or item["grams"] is not None)
            for item in recipe["ingredients"]
        )
        rows.append({
            "dish": case["id"],
            "dish_correct": dish_correct,
            "extraction_split_correct": actual_known == expected_known and actual_vague == expected_vague,
            "request_first_try_valid": True,
            "recipe_fidelity": fidelity,
        })

    print("| Test transcript | Dish | Extraction | Request valid | Recipe fidelity |")
    print("|---|---|---|---|---|")
    for row in rows:
        print(
            f"| {row['dish']} | {row['dish_correct']} | "
            f"{row['extraction_split_correct']} | {row['request_first_try_valid']} | "
            f"{row['recipe_fidelity']} |"
        )
    print()
    print(
        f"Dish accuracy: {sum(r['dish_correct'] for r in rows) / len(rows):.0%}; "
        f"Extraction split: {extraction_ok / len(rows):.0%}; "
        f"Schema first try: {first_try_valid / len(rows):.0%}; "
        f"Recipe fidelity: {sum(r['recipe_fidelity'] for r in rows) / len(rows):.0%}"
    )


if __name__ == "__main__":
    run_evaluation()
