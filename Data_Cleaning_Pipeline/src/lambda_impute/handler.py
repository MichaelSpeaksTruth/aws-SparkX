"""AWS Lambda handler for recipe quantity imputation (Contract C)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional, Protocol

import boto3
import pandas as pd

DEFAULT_STATS_CSV = Path("out/dish_ingredient_stats.csv")
DEFAULT_VAGUE_CSV = Path("out/vague_word_lookup.csv")


@dataclass(frozen=True)
class StatsRecord:
    """Per-kg ingredient distribution statistics."""

    p25_per_kg: float
    median_per_kg: float
    p75_per_kg: float
    n_recipes: int


@dataclass(frozen=True)
class VagueWordRule:
    """Lookup rule for a Hinglish vague phrase."""

    vague_word: str
    category: str
    percentile_position: Optional[float]
    fixed_amount: Optional[float]
    fixed_unit: Optional[str]


class LookupStore(Protocol):
    """Injectable lookup interface for stats and vague-word rules."""

    def get_ingredient_stats(self, dish: str, ingredient: str) -> Optional[StatsRecord]:
        """Return StatsRecord for (dish, ingredient), or None if missing."""

    def get_vague_word(self, vague_word: str) -> Optional[VagueWordRule]:
        """Return VagueWordRule for vague_word, or None if unknown."""


def _opt_float(val: Any) -> Optional[float]:
    if val is None or (isinstance(val, float) and pd.isna(val)) or val == "":
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _opt_str(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() == "":
        return None
    return str(val).strip()


class CsvLookupStore:
    """Local CSV-backed LookupStore for offline execution and demos."""

    def __init__(
        self,
        stats_csv: Path = DEFAULT_STATS_CSV,
        vague_csv: Path = DEFAULT_VAGUE_CSV,
    ) -> None:
        self._stats: dict[tuple[str, str], StatsRecord] = {}
        self._vague: dict[str, VagueWordRule] = {}

        stats_df = pd.read_csv(stats_csv)
        for _, row in stats_df.iterrows():
            key = (str(row["dish"]).strip().lower(), str(row["ingredient"]).strip().lower())
            self._stats[key] = StatsRecord(
                p25_per_kg=float(row["p25_per_kg"]),
                median_per_kg=float(row["median_per_kg"]),
                p75_per_kg=float(row["p75_per_kg"]),
                n_recipes=int(row["n_recipes"]),
            )

        vague_df = pd.read_csv(vague_csv)
        for _, row in vague_df.iterrows():
            word = str(row["vague_word"]).strip().lower()
            self._vague[word] = VagueWordRule(
                vague_word=word,
                category=str(row["category"]).strip().lower(),
                percentile_position=_opt_float(row.get("percentile_position")),
                fixed_amount=_opt_float(row.get("fixed_amount")),
                fixed_unit=_opt_str(row.get("fixed_unit")),
            )

    def get_ingredient_stats(self, dish: str, ingredient: str) -> Optional[StatsRecord]:
        return self._stats.get((dish.strip().lower(), ingredient.strip().lower()))

    def get_vague_word(self, vague_word: str) -> Optional[VagueWordRule]:
        return self._vague.get(vague_word.strip().lower())


class DynamoLookupStore:
    """AWS DynamoDB-backed LookupStore for production Lambda execution."""

    def __init__(
        self,
        stats_table_name: str = "DishIngredientStats",
        vague_table_name: str = "VagueWordLookup",
        dynamodb_resource: Any = None,
    ) -> None:
        ddb = dynamodb_resource or boto3.resource("dynamodb")
        self._stats_table = ddb.Table(stats_table_name)
        self._vague_table = ddb.Table(vague_table_name)

    def get_ingredient_stats(self, dish: str, ingredient: str) -> Optional[StatsRecord]:
        resp = self._stats_table.get_item(
            Key={"dish": dish.strip().lower(), "ingredient": ingredient.strip().lower()}
        )
        item = resp.get("Item")
        if not item:
            return None
        return StatsRecord(
            p25_per_kg=float(item["p25_per_kg"]),
            median_per_kg=float(item["median_per_kg"]),
            p75_per_kg=float(item["p75_per_kg"]),
            n_recipes=int(item["n_recipes"]),
        )

    def get_vague_word(self, vague_word: str) -> Optional[VagueWordRule]:
        resp = self._vague_table.get_item(
            Key={"vague_word": vague_word.strip().lower()}
        )
        item = resp.get("Item")
        if not item:
            return None
        return VagueWordRule(
            vague_word=str(item["vague_word"]).strip().lower(),
            category=str(item["category"]).strip().lower(),
            percentile_position=_opt_float(item.get("percentile_position")),
            fixed_amount=_opt_float(item.get("fixed_amount")),
            fixed_unit=_opt_str(item.get("fixed_unit")),
        )


def interpolate_percentile(stats: StatsRecord, position: float, scale: float) -> tuple[float, float, float]:
    """Scale p25/median/p75 by anchor ratio and interpolate best_g linearly.

    Clamps position to [0.25, 0.75] and interpolates piecewise-linearly between
    p25 (0.25), median (0.50), and p75 (0.75).
    """
    pos = max(0.25, min(0.75, float(position)))
    low_g = stats.p25_per_kg * scale
    med_g = stats.median_per_kg * scale
    high_g = stats.p75_per_kg * scale

    if pos <= 0.50:
        t = (pos - 0.25) / 0.25
        best_g = low_g + t * (med_g - low_g)
    else:
        t = (pos - 0.50) / 0.25
        best_g = med_g + t * (high_g - med_g)

    return low_g, best_g, high_g


def compute_confidence(stats: StatsRecord) -> float:
    """Compute confidence score in [0, 1] from sample size and IQR spread."""
    sample_term = min(1.0, stats.n_recipes / 20.0)
    if stats.median_per_kg > 0:
        spread_ratio = min(1.0, max(0.0, (stats.p75_per_kg - stats.p25_per_kg) / stats.median_per_kg))
    else:
        spread_ratio = 1.0
    score = 0.5 * sample_term + 0.5 * (1.0 - spread_ratio)
    return round(score, 4)


def _resolve_calibration_multiplier(
    calibration: dict[str, Any],
    vague_word: str,
    ingredient: str,
) -> float:
    """Look up calibration multiplier by vague_word (or composite key) if present."""
    if not calibration:
        return 1.0
    norm_cal = {str(k).strip().lower(): float(v) for k, v in calibration.items()}
    for key in (f"{vague_word}:{ingredient}", vague_word):
        if key in norm_cal:
            return norm_cal[key]
    return 1.0


def _build_default_store() -> LookupStore:
    if os.environ.get("USE_LOCAL_CSV", "").lower() == "true":
        return CsvLookupStore()
    return DynamoLookupStore(
        stats_table_name=os.environ.get("STATS_TABLE", "DishIngredientStats"),
        vague_table_name=os.environ.get("VAGUE_TABLE", "VagueWordLookup"),
    )


def impute_quantities(event: dict[str, Any], store: LookupStore) -> dict[str, list[dict[str, Any]]]:
    """Run statistical quantity imputation on a Contract C event."""
    dish = str(event.get("dish", "")).strip().lower()
    anchor = event.get("anchor") or {}
    anchor_g = float(anchor.get("quantity_g", 0.0))
    if anchor_g <= 0:
        raise ValueError(f"anchor.quantity_g must be positive, got {anchor_g}")

    scale = anchor_g / 1000.0
    calibration = event.get("calibration") or {}
    items = event.get("items") or []

    quantities: list[dict[str, Any]] = []
    for item in items:
        ingredient = str(item.get("ingredient", "")).strip().lower()
        vague_word = str(item.get("vague_word", "")).strip().lower()
        t_start = item.get("t_start")
        fallback_category = _opt_str(item.get("category"))

        rule = store.get_vague_word(vague_word)
        if rule is None:
            quantities.append(
                {
                    "ingredient": ingredient,
                    "low_g": None,
                    "best_g": None,
                    "high_g": None,
                    "confidence": 0.0,
                    "flag_for_review": True,
                    "t_start": t_start,
                    "category": fallback_category or "unknown",
                }
            )
            continue

        category = rule.category
        mult = _resolve_calibration_multiplier(calibration, vague_word, ingredient)

        if category == "texture":
            quantities.append(
                {
                    "ingredient": ingredient,
                    "low_g": None,
                    "best_g": None,
                    "high_g": None,
                    "confidence": 1.0,
                    "flag_for_review": False,
                    "t_start": t_start,
                    "category": category,
                }
            )
            continue

        if category == "fixed":
            if rule.fixed_amount is None:
                quantities.append(
                    {
                        "ingredient": ingredient,
                        "low_g": None,
                        "best_g": None,
                        "high_g": None,
                        "confidence": 0.0,
                        "flag_for_review": True,
                        "t_start": t_start,
                        "category": category,
                    }
                )
                continue
            val = round(rule.fixed_amount * mult, 2)
            quantities.append(
                {
                    "ingredient": ingredient,
                    "low_g": val,
                    "best_g": val,
                    "high_g": val,
                    "confidence": 1.0,
                    "flag_for_review": False,
                    "t_start": t_start,
                    "category": category,
                }
            )
            continue

        # Range word
        stats = store.get_ingredient_stats(dish, ingredient)
        if stats is None or rule.percentile_position is None:
            quantities.append(
                {
                    "ingredient": ingredient,
                    "low_g": None,
                    "best_g": None,
                    "high_g": None,
                    "confidence": 0.0,
                    "flag_for_review": True,
                    "t_start": t_start,
                    "category": category,
                }
            )
            continue

        low_g, best_g, high_g = interpolate_percentile(stats, rule.percentile_position, scale)
        low_g = round(low_g * mult, 2)
        best_g = round(best_g * mult, 2)
        high_g = round(high_g * mult, 2)
        confidence = compute_confidence(stats)

        quantities.append(
            {
                "ingredient": ingredient,
                "low_g": low_g,
                "best_g": best_g,
                "high_g": high_g,
                "confidence": confidence,
                "flag_for_review": confidence < 0.5,
                "t_start": t_start,
                "category": category,
            }
        )

    return {"quantities": quantities}


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    store: Optional[LookupStore] = None,
) -> dict[str, list[dict[str, Any]]]:
    """AWS Lambda entrypoint supporting injectable LookupStore for local/moto tests."""
    active_store = store or _build_default_store()
    return impute_quantities(event, active_store)
