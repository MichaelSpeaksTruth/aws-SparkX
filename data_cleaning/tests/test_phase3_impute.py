"""Phase 3 tests for Imputation Lambda using pytest + moto DynamoDB mocks."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
import pandas as pd
import pytest
from moto import mock_aws

from src.lambda_impute.handler import (
    CsvLookupStore,
    DynamoLookupStore,
    StatsRecord,
    compute_confidence,
    interpolate_percentile,
    lambda_handler,
)


def _populate_moto_tables(ddb: Any) -> None:
    stats_tbl = ddb.create_table(
        TableName="DishIngredientStats",
        KeySchema=[
            {"AttributeName": "dish", "KeyType": "HASH"},
            {"AttributeName": "ingredient", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "dish", "AttributeType": "S"},
            {"AttributeName": "ingredient", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    vague_tbl = ddb.create_table(
        TableName="VagueWordLookup",
        KeySchema=[{"AttributeName": "vague_word", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "vague_word", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    stats_df = pd.read_csv(Path("out/dish_ingredient_stats.csv"))
    for _, row in stats_df.iterrows():
        stats_tbl.put_item(
            Item={
                "dish": str(row["dish"]),
                "ingredient": str(row["ingredient"]),
                "unit": str(row["unit"]),
                "p25_per_kg": Decimal(str(row["p25_per_kg"])),
                "median_per_kg": Decimal(str(row["median_per_kg"])),
                "p75_per_kg": Decimal(str(row["p75_per_kg"])),
                "n_recipes": int(row["n_recipes"]),
            }
        )

    vague_df = pd.read_csv(Path("out/vague_word_lookup.csv"))
    for _, row in vague_df.iterrows():
        item: dict[str, Any] = {
            "vague_word": str(row["vague_word"]),
            "category": str(row["category"]),
        }
        if not pd.isna(row["percentile_position"]):
            item["percentile_position"] = Decimal(str(row["percentile_position"]))
        if not pd.isna(row["fixed_amount"]):
            item["fixed_amount"] = Decimal(str(row["fixed_amount"]))
        if not pd.isna(row["fixed_unit"]):
            item["fixed_unit"] = str(row["fixed_unit"])
        vague_tbl.put_item(Item=item)


def test_normal_fixed_texture_missing_and_unknown_via_moto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")

    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="us-east-1")
        _populate_moto_tables(ddb)
        store = DynamoLookupStore(dynamodb_resource=ddb)

        event = {
            "dish": "gajar ka halwa",
            "anchor": {"ingredient": "gajar", "quantity_g": 1000},
            "items": [
                {"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 10.0, "t_end": 12.0},
                {"ingredient": "cheeni", "vague_word": "andaaz se", "category": "range", "t_start": 20.0, "t_end": 22.0},
                {"ingredient": "doodh", "vague_word": "bahut sara", "category": "range", "t_start": 30.0, "t_end": 32.0},
                {"ingredient": "elaichi", "vague_word": "chutki bhar", "category": "fixed", "t_start": 40.0, "t_end": 41.0},
                {"ingredient": "gajar", "vague_word": "gul jaaye", "category": "texture", "t_start": 50.0, "t_end": 52.0},
                {"ingredient": "besan", "vague_word": "thoda sa", "category": "range", "t_start": 60.0, "t_end": 62.0},
                {"ingredient": "ghee", "vague_word": "mutthi bhar", "category": "range", "t_start": 70.0, "t_end": 71.0},
            ],
        }
        out = lambda_handler(event, store=store)
        qs = out["quantities"]
        assert len(qs) == 7

        ghee_s = store.get_ingredient_stats("gajar ka halwa", "ghee")
        cheeni_s = store.get_ingredient_stats("gajar ka halwa", "cheeni")
        doodh_s = store.get_ingredient_stats("gajar ka halwa", "doodh")
        assert ghee_s and cheeni_s and doodh_s

        # Normal range cases
        ghee_q, cheeni_q, doodh_q = qs[0], qs[1], qs[2]
        assert ghee_q["best_g"] == pytest.approx(ghee_q["low_g"])
        assert ghee_q["low_g"] == pytest.approx(ghee_s.p25_per_kg)
        assert ghee_q["high_g"] == pytest.approx(ghee_s.p75_per_kg)
        assert ghee_q["flag_for_review"] is False
        assert ghee_q["t_start"] == pytest.approx(10.0)

        assert cheeni_q["best_g"] == pytest.approx(cheeni_s.median_per_kg)
        assert doodh_q["best_g"] == pytest.approx(doodh_q["high_g"])
        assert doodh_q["high_g"] == pytest.approx(doodh_s.p75_per_kg)

        # Fixed case
        elaichi_q = qs[3]
        assert elaichi_q["category"] == "fixed"
        assert elaichi_q["low_g"] == pytest.approx(0.5)
        assert elaichi_q["best_g"] == pytest.approx(0.5)
        assert elaichi_q["high_g"] == pytest.approx(0.5)
        assert elaichi_q["flag_for_review"] is False

        # Texture case
        texture_q = qs[4]
        assert texture_q["category"] == "texture"
        assert texture_q["low_g"] is None
        assert texture_q["best_g"] is None
        assert texture_q["high_g"] is None
        assert texture_q["flag_for_review"] is False

        # Missing ingredient stats (besan is not in gajar ka halwa)
        missing_q = qs[5]
        assert missing_q["best_g"] is None
        assert missing_q["confidence"] == 0.0
        assert missing_q["flag_for_review"] is True

        # Unknown vague word
        unk_q = qs[6]
        assert unk_q["best_g"] is None
        assert unk_q["confidence"] == 0.0
        assert unk_q["flag_for_review"] is True


def test_calibration_and_anchor_scaling_500g_and_2000g() -> None:
    store = CsvLookupStore()
    ghee_s = store.get_ingredient_stats("gajar ka halwa", "ghee")
    assert ghee_s is not None
    base_items = [{"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 5.0, "t_end": 7.0}]

    # 500 g anchor -> 0.5x of 1 kg stats
    out_500 = lambda_handler(
        {"dish": "gajar ka halwa", "anchor": {"ingredient": "gajar", "quantity_g": 500}, "items": base_items},
        store=store,
    )["quantities"][0]
    assert out_500["low_g"] == pytest.approx(round(ghee_s.p25_per_kg * 0.5, 2))
    assert out_500["best_g"] == pytest.approx(round(ghee_s.p25_per_kg * 0.5, 2))
    assert out_500["high_g"] == pytest.approx(round(ghee_s.p75_per_kg * 0.5, 2))

    # 2000 g anchor -> 2.0x of 1 kg stats
    out_2000 = lambda_handler(
        {"dish": "gajar ka halwa", "anchor": {"ingredient": "gajar", "quantity_g": 2000}, "items": base_items},
        store=store,
    )["quantities"][0]
    assert out_2000["low_g"] == pytest.approx(round(ghee_s.p25_per_kg * 2.0, 2))
    assert out_2000["best_g"] == pytest.approx(round(ghee_s.p25_per_kg * 2.0, 2))
    assert out_2000["high_g"] == pytest.approx(round(ghee_s.p75_per_kg * 2.0, 2))

    # Calibration multiplier 0.8 applied at 1000 g
    out_cal = lambda_handler(
        {
            "dish": "gajar ka halwa",
            "anchor": {"ingredient": "gajar", "quantity_g": 1000},
            "calibration": {"thoda sa": 0.8},
            "items": base_items,
        },
        store=store,
    )["quantities"][0]
    assert out_cal["low_g"] == pytest.approx(round(ghee_s.p25_per_kg * 0.8, 2))
    assert out_cal["best_g"] == pytest.approx(round(ghee_s.p25_per_kg * 0.8, 2))
    assert out_cal["high_g"] == pytest.approx(round(ghee_s.p75_per_kg * 0.8, 2))


def test_piecewise_interpolation_and_low_confidence_flag() -> None:
    stats = StatsRecord(p25_per_kg=40.0, median_per_kg=60.0, p75_per_kg=100.0, n_recipes=20)
    # pos=0.375 is midpoint between 0.25 (40) and 0.50 (60) -> 50.0
    low, best, high = interpolate_percentile(stats, position=0.375, scale=1.0)
    assert (low, best, high) == pytest.approx((40.0, 50.0, 100.0))

    # pos=0.625 is midpoint between 0.50 (60) and 0.75 (100) -> 80.0
    _, best_hi, _ = interpolate_percentile(stats, position=0.625, scale=1.0)
    assert best_hi == pytest.approx(80.0)

    # Clamping outside [0.25, 0.75]
    _, best_clamped_lo, _ = interpolate_percentile(stats, position=0.05, scale=1.0)
    _, best_clamped_hi, _ = interpolate_percentile(stats, position=0.95, scale=1.0)
    assert best_clamped_lo == pytest.approx(40.0)
    assert best_clamped_hi == pytest.approx(100.0)

    # Low sample + wide spread -> confidence < 0.5
    noisy_stats = StatsRecord(p25_per_kg=10.0, median_per_kg=50.0, p75_per_kg=90.0, n_recipes=5)
    assert compute_confidence(noisy_stats) < 0.5


def test_optional_split_repeated_budget_deduction() -> None:
    store = CsvLookupStore()
    ghee_s = store.get_ingredient_stats("gajar ka halwa", "ghee")
    assert ghee_s is not None
    items = [
        {"ingredient": "ghee", "vague_word": "andaaz se", "category": "range", "t_start": 10.0, "t_end": 12.0},
        {"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 80.0, "t_end": 82.0},
    ]
    # Default (split_repeated omitted): each item is independent (zero behavior change)
    default_out = lambda_handler(
        {"dish": "gajar ka halwa", "anchor": {"ingredient": "gajar", "quantity_g": 1000}, "items": items},
        store=store,
    )["quantities"]
    assert default_out[0]["best_g"] == pytest.approx(ghee_s.median_per_kg)
    assert default_out[1]["best_g"] == pytest.approx(ghee_s.p25_per_kg)

    # Opt-in split_repeated=True: 2nd ghee deducts median from total high_g
    split_out = lambda_handler(
        {
            "dish": "gajar ka halwa",
            "anchor": {"ingredient": "gajar", "quantity_g": 1000},
            "split_repeated": True,
            "items": items,
        },
        store=store,
    )["quantities"]
    expected_rem_high = round(ghee_s.p75_per_kg - ghee_s.median_per_kg, 2)
    assert split_out[0]["best_g"] == pytest.approx(ghee_s.median_per_kg)
    assert split_out[1]["low_g"] == pytest.approx(0.0)
    assert split_out[1]["high_g"] == pytest.approx(expected_rem_high)
    assert split_out[1]["best_g"] == pytest.approx(min(ghee_s.p25_per_kg, expected_rem_high))
    assert split_out[0]["best_g"] + split_out[1]["best_g"] <= split_out[0]["high_g"] + 1e-6


def test_jobs_table_status_update_is_optional_and_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    store = CsvLookupStore()
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="us-east-1")
        jobs_tbl = ddb.create_table(
            TableName="RecipesAndJobs",
            KeySchema=[{"AttributeName": "jobId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "jobId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        jobs_tbl.put_item(Item={"jobId": "job-42", "status": "DETECTING"})

        monkeypatch.setenv("JOBS_TABLE", "RecipesAndJobs")
        out = lambda_handler(
            {
                "jobId": "job-42",
                "dish": "gajar ka halwa",
                "anchor": {"ingredient": "gajar", "quantity_g": 1000},
                "items": [{"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 5.0}],
            },
            store=store,
            dynamodb_resource=ddb,
        )
        assert len(out["quantities"]) == 1
        assert jobs_tbl.get_item(Key={"jobId": "job-42"})["Item"]["status"] == "IMPUTING"
