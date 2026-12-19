"""Phase 2 tests for per-kg statistics and vague-word lookup (with fake data)."""

from __future__ import annotations

import pandas as pd
import pytest

from src.stats import STATS_COLUMNS, compute_dish_ingredient_stats
from src.vague_words import VAGUE_WORD_COLUMNS, build_vague_word_table


def test_compute_stats_synthetic_scaling_outlier_and_min_recipes() -> None:
    # 6 recipes with anchor 'gajar', 1 recipe without anchor (skipped),
    # 1 recipe with duplicate 'ghee' lines summed, 1 outlier 'ghee' removed,
    # and 'badam' present in only 4 recipes (<5 -> excluded).
    rows = [
        # R1: 500 g gajar, 30 g ghee -> 60 g/kg
        {"recipe_id": "R1", "dish": "gajar ka halwa", "ingredient": "gajar", "quantity_g": 500.0},
        {"recipe_id": "R1", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 30.0},
        {"recipe_id": "R1", "dish": "gajar ka halwa", "ingredient": "badam", "quantity_g": 10.0},
        # R2: 1000 g gajar, 70 g ghee (split into two lines: 50 + 20) -> 70 g/kg
        {"recipe_id": "R2", "dish": "gajar ka halwa", "ingredient": "gajar", "quantity_g": 1000.0},
        {"recipe_id": "R2", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 50.0},
        {"recipe_id": "R2", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 20.0},
        {"recipe_id": "R2", "dish": "gajar ka halwa", "ingredient": "badam", "quantity_g": 20.0},
        # R3: 1000 g gajar, 80 g ghee -> 80 g/kg
        {"recipe_id": "R3", "dish": "gajar ka halwa", "ingredient": "gajar", "quantity_g": 1000.0},
        {"recipe_id": "R3", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 80.0},
        {"recipe_id": "R3", "dish": "gajar ka halwa", "ingredient": "badam", "quantity_g": 20.0},
        # R4: 2000 g gajar, 180 g ghee -> 90 g/kg
        {"recipe_id": "R4", "dish": "gajar ka halwa", "ingredient": "gajar", "quantity_g": 2000.0},
        {"recipe_id": "R4", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 180.0},
        {"recipe_id": "R4", "dish": "gajar ka halwa", "ingredient": "badam", "quantity_g": 40.0},
        # R5: 1000 g gajar, 100 g ghee -> 100 g/kg
        {"recipe_id": "R5", "dish": "gajar ka halwa", "ingredient": "gajar", "quantity_g": 1000.0},
        {"recipe_id": "R5", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 100.0},
        # R6: 1000 g gajar, 500 g ghee -> 500 g/kg (1.5xIQR outlier!)
        {"recipe_id": "R6", "dish": "gajar ka halwa", "ingredient": "gajar", "quantity_g": 1000.0},
        {"recipe_id": "R6", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 500.0},
        # R7: no anchor -> must be skipped
        {"recipe_id": "R7", "dish": "gajar ka halwa", "ingredient": "ghee", "quantity_g": 60.0},
    ]
    df = pd.DataFrame(rows)
    stats_df, outliers, dish_counts = compute_dish_ingredient_stats(
        df, dish_anchors={"gajar ka halwa": "gajar"}, min_recipes=5
    )

    assert list(stats_df.columns) == STATS_COLUMNS
    assert dish_counts["gajar ka halwa"]["total_recipes"] == 7
    assert dish_counts["gajar ka halwa"]["with_anchor"] == 6
    assert dish_counts["gajar ka halwa"]["skipped_no_anchor"] == 1

    # R6 ghee=500 must be flagged as outlier and removed, leaving 5 recipes [60, 70, 80, 90, 100]
    assert len(outliers) == 1
    assert outliers[0].recipe_id == "R6"
    assert outliers[0].per_kg_g == pytest.approx(500.0)

    # badam had only 4 recipes (< 5) -> excluded; gajar is anchor -> excluded
    assert list(stats_df["ingredient"]) == ["ghee"]
    row = stats_df.iloc[0]
    assert row["unit"] == "g"
    assert row["n_recipes"] == 5
    assert row["p25_per_kg"] == pytest.approx(70.0)
    assert row["median_per_kg"] == pytest.approx(80.0)
    assert row["p75_per_kg"] == pytest.approx(90.0)


def test_vague_word_table_contract_b() -> None:
    df = build_vague_word_table()
    assert list(df.columns) == VAGUE_WORD_COLUMNS
    expected_words = {
        "thoda sa",
        "zara sa",
        "andaaz se",
        "theek-thaak",
        "bahut sara",
        "khub",
        "chutki bhar",
        "barik sa",
        "gul jaaye",
    }
    assert set(df["vague_word"]) == expected_words

    chutki = df[df["vague_word"] == "chutki bhar"].iloc[0]
    assert chutki["category"] == "fixed"
    assert chutki["fixed_amount"] == pytest.approx(0.5)
    assert chutki["fixed_unit"] == "g"

    thoda = df[df["vague_word"] == "thoda sa"].iloc[0]
    assert thoda["category"] == "range"
    assert thoda["percentile_position"] == pytest.approx(0.25)

    gul = df[df["vague_word"] == "gul jaaye"].iloc[0]
    assert gul["category"] == "texture"
    assert pd.isna(gul["percentile_position"])
    assert pd.isna(gul["fixed_amount"])


def test_min_anchor_grams_skips_tiny_anchor() -> None:
    rows = []
    for i in range(1, 6):
        rows.append({"recipe_id": f"K{i}", "dish": "kheer", "ingredient": "doodh", "quantity_g": 1000.0})
        rows.append({"recipe_id": f"K{i}", "dish": "kheer", "ingredient": "cheeni", "quantity_g": 100.0})
    # Tiny 30 g saffron-soaking milk anchor must be skipped when min_anchor_grams={"doodh": 200.0}
    rows.append({"recipe_id": "K_TINY", "dish": "kheer", "ingredient": "doodh", "quantity_g": 30.0})
    rows.append({"recipe_id": "K_TINY", "dish": "kheer", "ingredient": "cheeni", "quantity_g": 90.0})

    stats_df, _, dish_counts = compute_dish_ingredient_stats(
        pd.DataFrame(rows),
        dish_anchors={"kheer": "doodh"},
        min_recipes=5,
        min_anchor_grams={"doodh": 200.0},
    )
    assert dish_counts["kheer"]["with_anchor"] == 5
    assert dish_counts["kheer"]["skipped_no_anchor"] == 1
    assert stats_df.iloc[0]["median_per_kg"] == pytest.approx(100.0)
