"""Phase 1 unit tests for src/units.py and src/clean.py."""

from __future__ import annotations

import pandas as pd
import pytest

from src.clean import clean_recipes, load_alias_map, load_combined_raw, map_canonical_dish, resolve_ingredient
from src.units import (
    DENSITY_TABLE,
    convert_to_grams,
    normalize_unicode_fractions,
    parse_number_or_range,
    parse_quantity_and_unit,
)


def test_unicode_and_mixed_fractions() -> None:
    assert normalize_unicode_fractions("1½ cups grated carrot") == "1 1/2 cups grated carrot"
    assert normalize_unicode_fractions("¼ tsp cardamom") == "1/4 tsp cardamom"
    assert parse_number_or_range("1 1/2") == pytest.approx(1.5)
    assert parse_number_or_range("1-1/2") == pytest.approx(1.5)
    assert parse_number_or_range("1/3") == pytest.approx(1.0 / 3.0)


def test_ranges_return_midpoint() -> None:
    assert parse_number_or_range("2-3") == pytest.approx(2.5)
    assert parse_number_or_range("1 to 1.25") == pytest.approx(1.125)
    assert parse_number_or_range("400 to 410") == pytest.approx(405.0)
    parsed = parse_quantity_and_unit("2-3 tbsp ghee")
    assert parsed is not None
    assert parsed.quantity == pytest.approx(2.5)
    assert parsed.unit == "tbsp"


def test_all_unit_conversions_to_grams() -> None:
    # Mass units
    assert convert_to_grams(1.5, "kg", "gajar")[0] == pytest.approx(1500.0)
    assert convert_to_grams(250, "g", "cheeni")[0] == pytest.approx(250.0)
    assert convert_to_grams(1, "oz", "butter")[0] == pytest.approx(28.3495)
    assert convert_to_grams(1, "lb", "gajar")[0] == pytest.approx(453.592)

    # Volume units (1 cup=240ml, 1 tbsp=15ml, 1 tsp=5ml, 1 l=1000ml)
    assert convert_to_grams(1, "l", "doodh")[0] == pytest.approx(1000.0)
    assert convert_to_grams(250, "ml", "doodh")[0] == pytest.approx(250.0)
    assert convert_to_grams(1, "cup", "doodh")[0] == pytest.approx(240.0)
    assert convert_to_grams(1, "tbsp", "ghee")[0] == pytest.approx(15.0 * DENSITY_TABLE["ghee"]["g_per_ml"])
    assert convert_to_grams(1, "tsp", "elaichi")[0] == pytest.approx(5.0 * DENSITY_TABLE["elaichi"]["g_per_ml"])

    # Piece counts
    assert convert_to_grams(10, "piece", "kaju")[0] == pytest.approx(10 * DENSITY_TABLE["kaju"]["g_per_piece"])
    assert convert_to_grams(6, "pods", "elaichi")[0] == pytest.approx(6 * DENSITY_TABLE["elaichi"]["g_per_piece"])
    assert convert_to_grams(4, "cloves", "laung")[0] == pytest.approx(4 * DENSITY_TABLE["laung"]["g_per_piece"])


def test_parenthetical_slash_and_compound_parsing() -> None:
    p1 = parse_quantity_and_unit("1 1/2 cups grated carrot")
    assert p1 is not None and p1.quantity == pytest.approx(1.5) and p1.unit == "cups"

    p2 = parse_quantity_and_unit("2 cups khoya or mawa (400 to 410 g)")
    assert p2 is not None and p2.quantity == pytest.approx(405.0) and p2.unit == "g"

    p3 = parse_quantity_and_unit("1 1/2 lb/680 g coarse or finely grated carrots")
    assert p3 is not None and p3.quantity == pytest.approx(680.0) and p3.unit == "g"
    assert "carrots" in p3.remainder

    p4 = parse_quantity_and_unit("1/2 cup + 2 tablespoons sugar")
    assert p4 is not None and p4.unit == "ml" and p4.quantity == pytest.approx(150.0)


def test_unknown_density_and_unsupported_units_drop() -> None:
    grams, reason = convert_to_grams(1, "cup", "mystery_herb")
    assert grams is None and reason == "unknown_density:mystery_herb"

    grams_piece, reason_piece = convert_to_grams(2, "piece", "ghee")
    assert grams_piece is None and reason_piece == "unknown_piece_weight:ghee"

    grams_pinch, reason_pinch = convert_to_grams(1, "pinch", "elaichi")
    assert grams_pinch is None and reason_pinch == "unsupported_unit:pinch"


def test_clean_recipes_drops_and_logs() -> None:
    alias_map = load_alias_map()
    assert resolve_ingredient("fresh red carrots, grated", alias_map) == "gajar"
    assert resolve_ingredient("Cardamom Powder (Elaichi)", alias_map) == "elaichi"
    assert resolve_ingredient("Coconut milk", alias_map) is None

    df = pd.DataFrame(
        [
            {"recipe_id": "T1", "dish": "Gajar ka halwa", "dish_group": "gajar halwa", "ingredient_line": "1 1/2 cups grated carrot"},
            {"recipe_id": "T1", "dish": "Gajar ka halwa", "dish_group": "gajar halwa", "ingredient_line": "2-3 tbsp ghee"},
            {"recipe_id": "T1", "dish": "Gajar ka halwa", "dish_group": "gajar halwa", "ingredient_line": "1 pinch saffron"},
            {"recipe_id": "T1", "dish": "Gajar ka halwa", "dish_group": "gajar halwa", "ingredient_line": "1/4 cup dragonfruit puree"},
            {"recipe_id": "T1", "dish": "Gajar ka halwa", "dish_group": "gajar halwa", "ingredient_line": "sugar as required"},
            {"recipe_id": "T1", "dish": "Gajar ka halwa", "dish_group": "gajar halwa", "ingredient_line": "1 tbsp kesar"},
        ]
    )
    cleaned, report = clean_recipes(df, alias_map, filter_target_dishes=True)
    assert report.rows_read == 6
    assert report.rows_kept == 2
    assert report.rows_dropped == 4
    assert report.dropped_by_reason["unsupported_unit:pinch"] == 1
    assert report.dropped_by_reason["unmapped_ingredient"] == 1
    assert report.dropped_by_reason["no_numeric_quantity"] == 1
    assert report.dropped_by_reason["unknown_density:kesar"] == 1
    assert list(cleaned["ingredient"]) == ["gajar", "ghee"]


def test_savory_exclusion_and_combined_dedup() -> None:
    assert map_canonical_dish("Kaju Curry Recipe", ak_bucket="kaju katli/kaju barfi") is None
    assert map_canonical_dish("Garlic Kheer", dish_group="kheer/pudding", ak_bucket="kheer") is None
    assert map_canonical_dish("Kesari Pittal Recipe", ak_bucket="kesari/sheera") is None
    assert map_canonical_dish("Chocolate And Semolina Halwa Recipe", ak_bucket="sooji/rava halwa") == "sooji halwa"
    assert map_canonical_dish("Creamy Phirni Recipe", ak_bucket="phirni") == "phirni"

    combined = load_combined_raw()
    # Deduplicated across all 4 CSVs (including recipes_all.csv): 3,500+ unique recipes
    assert combined["recipe_id"].nunique() > 3000

    # Verify Hindi ingredient line parsing + alias mapping
    alias_map = load_alias_map()
    hi_df = pd.DataFrame(
        [
            {"recipe_id": "H1", "dish": "Gajar Ka Halwa", "dish_group": "", "ingredient_line": "गाजर - 4 (500 ग्राम)"},
            {"recipe_id": "H1", "dish": "Gajar Ka Halwa", "dish_group": "", "ingredient_line": "देशी घी - एक टेबल स्पून"},
            {"recipe_id": "H1", "dish": "Gajar Ka Halwa", "dish_group": "", "ingredient_line": "चीनी - ½ कप (125 ग्राम)"},
        ]
    )
    cleaned_hi, _ = clean_recipes(hi_df, alias_map, filter_target_dishes=True)
    assert list(cleaned_hi["ingredient"]) == ["gajar", "ghee", "cheeni"]
    assert list(cleaned_hi["quantity_g"]) == pytest.approx([500.0, 13.65, 125.0])
