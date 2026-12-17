from __future__ import annotations

MOCK_RANGES = {
    "ghee": {"low": 40, "mid": 55, "high": 70},
    "doodh": {"low": 480, "mid": 600, "high": 720},
    "cheeni": {"low": 80, "mid": 100, "high": 120},
    "namak": {"low": 2, "mid": 3, "high": 5},
    "besan": {"low": 80, "mid": 100, "high": 120},
    "atta": {"low": 100, "mid": 150, "high": 200},
    "paneer": {"low": 150, "mid": 200, "high": 250},
    "pyaaz": {"low": 100, "mid": 150, "high": 200},
}


def mock_ml_response(ml_request: dict) -> dict:
    results = []
    for item in ml_request["to_quantify"]:
        grams = MOCK_RANGES.get(
            item["name"],
            {"low": 10, "mid": 20, "high": 30},
        )
        results.append({
            "id": item["id"],
            "grams": grams,
            "confidence": 0.72,
            "method": "dish_stats",
            "n_recipes": 48,
        })
    return {
        "request_id": ml_request["request_id"],
        "results": results,
        "warnings": [],
    }
