"""Phase 5 tests for calibration math and Contract D handler."""

from __future__ import annotations

import json
import math

import pytest

from src.calibrate import calibrate, handle_calibrate_event
from src.lambda_impute.handler import CsvLookupStore, lambda_handler as impute_handler


def test_first_and_repeated_calibration() -> None:
    # First calibration: prev defaults to 1.0; measured=30, predicted=40 -> ratio=0.75 -> 0.5*1.0 + 0.5*0.75 = 0.875
    p1 = calibrate({}, "thoda sa", measured_g=30.0, predicted_best_g=40.0)
    assert p1 == {"thoda sa": pytest.approx(0.875)}

    # Repeated calibration on same key: prev=0.875; measured=30, predicted=40 -> 0.5*0.875 + 0.5*0.75 = 0.8125
    p2 = calibrate(p1, "thoda sa", measured_g=30.0, predicted_best_g=40.0)
    assert p2 == {"thoda sa": pytest.approx(0.8125)}
    # Does not mutate input dict
    assert p1 == {"thoda sa": pytest.approx(0.875)}

    # Adding a second vague word preserves existing key
    p3 = calibrate(p2, "Andaaz Se", measured_g=240.0, predicted_best_g=200.0)
    assert p3["thoda sa"] == pytest.approx(0.8125)
    assert p3["andaaz se"] == pytest.approx(1.1)


def test_calibration_clamping_bounds() -> None:
    # Extreme low ratio -> clamped at 0.3
    low = calibrate({"thoda sa": 0.3}, "thoda sa", measured_g=1.0, predicted_best_g=100.0)
    assert low["thoda sa"] == pytest.approx(0.3)

    # Extreme high ratio -> clamped at 3.0
    high = calibrate({"bahut sara": 2.5}, "bahut sara", measured_g=1000.0, predicted_best_g=100.0)
    assert high["bahut sara"] == pytest.approx(3.0)


@pytest.mark.parametrize(
    "vague_word,measured,predicted",
    [
        ("", 30.0, 40.0),
        ("   ", 30.0, 40.0),
        ("thoda sa", 0.0, 40.0),
        ("thoda sa", -10.0, 40.0),
        ("thoda sa", 30.0, 0.0),
        ("thoda sa", 30.0, -5.0),
        ("thoda sa", float("nan"), 40.0),
        ("thoda sa", 30.0, float("inf")),
        ("thoda sa", True, 40.0),
        ("thoda sa", "abc", 40.0),
    ],
)
def test_calibration_rejects_bad_inputs(vague_word: str, measured: object, predicted: object) -> None:
    with pytest.raises(ValueError):
        calibrate({}, vague_word, measured, predicted)  # type: ignore[arg-type]


def test_contract_d_handler_and_roundtrip_with_imputation() -> None:
    # Direct dict call
    res = handle_calibrate_event(
        {
            "vague_word": "thoda sa",
            "ingredient": "ghee",
            "measured_g": 32.76,
            "predicted_best_g": 40.95,
            "personal": {},
        }
    )
    assert res["personal"]["thoda sa"] == pytest.approx(0.9)

    # API Gateway proxy call
    apigw = handle_calibrate_event(
        {
            "body": json.dumps(
                {
                    "vague_word": "thoda sa",
                    "ingredient": "ghee",
                    "measured_g": 32.76,
                    "predicted_best_g": 40.95,
                    "personal": res["personal"],
                }
            )
        }
    )
    assert apigw["statusCode"] == 200
    personal = json.loads(apigw["body"])["personal"]
    assert math.isclose(personal["thoda sa"], 0.85, rel_tol=1e-4)

    # Feed personal calibration into Imputation Lambda
    store = CsvLookupStore()
    ghee_s = store.get_ingredient_stats("gajar ka halwa", "ghee")
    assert ghee_s is not None
    imputed = impute_handler(
        {
            "dish": "gajar ka halwa",
            "anchor": {"ingredient": "gajar", "quantity_g": 1000},
            "calibration": personal,
            "items": [
                {"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 10.0, "t_end": 12.0}
            ],
        },
        store=store,
    )
    assert imputed["quantities"][0]["best_g"] == pytest.approx(round(ghee_s.p25_per_kg * personal["thoda sa"], 2))
