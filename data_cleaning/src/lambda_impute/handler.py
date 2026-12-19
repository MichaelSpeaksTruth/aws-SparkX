"""AWS Lambda handler for recipe quantity imputation (Contract C & NLP ML Contract)."""

from __future__ import annotations

import csv
import logging
import math
import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional, Protocol

import boto3

logger = logging.getLogger(__name__)

DEFAULT_STATS_CSV = Path("out/dish_ingredient_stats.csv")
DEFAULT_VAGUE_CSV = Path("out/vague_word_lookup.csv")

# Maps Manish's NLP vague_level enum to canonical lookup vague words
_NLP_VAGUE_LEVEL_TO_WORD: dict[str, str] = {
    "low": "thoda sa",
    "mid": "andaaz se",
    "high": "bahut sara",
    "pinch": "chutki bhar",
    "unspecified": "andaaz se",
}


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
    if val is None or (isinstance(val, float) and math.isnan(val)) or str(val).strip() == "":
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _opt_str(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, float) and math.isnan(val)) or str(val).strip() == "":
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

        with stats_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                key = (str(row["dish"]).strip().lower(), str(row["ingredient"]).strip().lower())
                self._stats[key] = StatsRecord(
                    p25_per_kg=float(row["p25_per_kg"]),
                    median_per_kg=float(row["median_per_kg"]),
                    p75_per_kg=float(row["p75_per_kg"]),
                    n_recipes=int(row["n_recipes"]),
                )

        with vague_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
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


def _apply_budget_split(
    ingredient: str,
    low_g: float,
    best_g: float,
    high_g: float,
    used_budget_g: dict[str, float],
) -> tuple[float, float, float]:
    already_used = used_budget_g.get(ingredient, 0.0)
    if already_used > 0.0:
        rem_high = max(0.0, round(high_g - already_used, 2))
        rem_low = max(0.0, min(rem_high, round(low_g - already_used, 2)))
        best_g = max(0.0, round(min(best_g, rem_high), 2))
        low_g = rem_low
        high_g = rem_high
    used_budget_g[ingredient] = already_used + best_g
    return low_g, best_g, high_g


def _lookup_stats_with_family(
    store: LookupStore,
    dish_name: str,
    dish_family: str,
    ingredient: str,
) -> tuple[Optional[StatsRecord], str]:
    """Lookup (dish, ingredient) stats, with safe family fallback for generic 'halwa'."""
    stats = store.get_ingredient_stats(dish_name, ingredient)
    if stats is not None:
        return stats, "dish_stats"
    if dish_name == "halwa" and dish_family == "halwa":
        fam_stats = store.get_ingredient_stats("gajar ka halwa", ingredient)
        if fam_stats is not None:
            return fam_stats, "family_stats"
    return None, "unresolved"


def impute_nlp_request(event: dict[str, Any], store: LookupStore) -> dict[str, Any]:
    """Process Manish's ml_request.schema.json event and return ml_response.schema.json."""
    request_id = str(event.get("request_id", ""))
    dish_obj = event.get("dish") or {}
    dish_name = str(dish_obj.get("name", "")).strip().lower()
    dish_family = str(dish_obj.get("family", "")).strip().lower()

    anchor = event.get("anchor")
    anchor_g: Optional[float] = None
    if isinstance(anchor, dict):
        raw_g = anchor.get("grams", anchor.get("quantity_g"))
        if raw_g is not None and float(raw_g) > 0:
            anchor_g = float(raw_g)

    calibration = event.get("calibration") or {}
    split_repeated = bool(event.get("split_repeated", False))
    used_budget_g: dict[str, float] = {}
    warnings: list[str] = []
    if anchor_g is None:
        warnings.append("No positive anchor quantity provided; range items remain unresolved.")

    results: list[dict[str, Any]] = []
    for item in event.get("to_quantify") or []:
        item_id = str(item.get("id", ""))
        ingredient = str(item.get("name", "")).strip().lower()
        vague_level = str(item.get("vague_level", "unspecified")).strip().lower()
        mapped_word = _NLP_VAGUE_LEVEL_TO_WORD.get(vague_level)

        if mapped_word is None:
            warnings.append(
                f"{ingredient}: vague_level '{vague_level}' has no quantitative mapping."
            )
            results.append(
                {
                    "id": item_id,
                    "grams": None,
                    "confidence": 0.0,
                    "method": "unresolved",
                    "n_recipes": 0,
                }
            )
            continue

        rule = store.get_vague_word(mapped_word)
        if rule is None:
            warnings.append(f"{ingredient}: lookup rule missing for '{mapped_word}'.")
            results.append(
                {
                    "id": item_id,
                    "grams": None,
                    "confidence": 0.0,
                    "method": "unresolved",
                    "n_recipes": 0,
                }
            )
            continue

        mult = _resolve_calibration_multiplier(calibration, mapped_word, ingredient)
        if rule.category == "fixed" and rule.fixed_amount is not None:
            val = round(rule.fixed_amount * mult, 2)
            results.append(
                {
                    "id": item_id,
                    "grams": {"low": val, "mid": val, "high": val},
                    "confidence": 1.0,
                    "method": "dish_stats",
                    "n_recipes": 0,
                }
            )
            continue

        if anchor_g is None or rule.percentile_position is None:
            results.append(
                {
                    "id": item_id,
                    "grams": None,
                    "confidence": 0.0,
                    "method": "unresolved",
                    "n_recipes": 0,
                }
            )
            continue

        stats, method = _lookup_stats_with_family(store, dish_name, dish_family, ingredient)
        if stats is None:
            warnings.append(f"{ingredient}: no stats available for dish '{dish_name}'.")
            results.append(
                {
                    "id": item_id,
                    "grams": None,
                    "confidence": 0.0,
                    "method": "unresolved",
                    "n_recipes": 0,
                }
            )
            continue

        scale = anchor_g / 1000.0
        low_g, best_g, high_g = interpolate_percentile(stats, rule.percentile_position, scale)
        low_g = round(low_g * mult, 2)
        best_g = round(best_g * mult, 2)
        high_g = round(high_g * mult, 2)
        if split_repeated:
            low_g, best_g, high_g = _apply_budget_split(
                ingredient, low_g, best_g, high_g, used_budget_g
            )

        confidence = compute_confidence(stats)
        if vague_level == "unspecified":
            confidence = round(confidence * 0.85, 4)

        results.append(
            {
                "id": item_id,
                "grams": {"low": low_g, "mid": best_g, "high": high_g},
                "confidence": confidence,
                "method": method,
                "n_recipes": stats.n_recipes,
            }
        )

    return {"request_id": request_id, "results": results, "warnings": warnings}


def impute_quantities(
    event: dict[str, Any],
    store: LookupStore,
) -> dict[str, Any]:
    """Run statistical quantity imputation on Contract C or NLP ml_request events."""
    if "to_quantify" in event or isinstance(event.get("dish"), dict):
        return impute_nlp_request(event, store)

    dish = str(event.get("dish", "")).strip().lower()
    anchor = event.get("anchor") or {}
    anchor_g = float(anchor.get("quantity_g", anchor.get("grams", 0.0)))
    if anchor_g <= 0:
        raise ValueError(f"anchor.quantity_g must be positive, got {anchor_g}")

    scale = anchor_g / 1000.0
    calibration = event.get("calibration") or {}
    items = event.get("items") or []
    split_repeated = bool(event.get("split_repeated", False))
    used_budget_g: dict[str, float] = {}

    quantities: list[dict[str, Any]] = []
    for item in items:
        ingredient = str(item.get("ingredient", "")).strip().lower()
        vague_word = str(item.get("vague_word", "")).strip().lower()
        t_start = item.get("t_start")
        item_id = item.get("id")
        fallback_category = _opt_str(item.get("category"))

        def _with_id(entry: dict[str, Any]) -> dict[str, Any]:
            if item_id is not None:
                entry["id"] = item_id
            return entry

        rule = store.get_vague_word(vague_word)
        if rule is None:
            quantities.append(
                _with_id(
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
            )
            continue

        category = rule.category
        mult = _resolve_calibration_multiplier(calibration, vague_word, ingredient)

        if category == "texture":
            quantities.append(
                _with_id(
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
            )
            continue

        if category == "fixed":
            if rule.fixed_amount is None:
                quantities.append(
                    _with_id(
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
                )
                continue
            val = round(rule.fixed_amount * mult, 2)
            quantities.append(
                _with_id(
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
            )
            continue

        # Range word
        stats = store.get_ingredient_stats(dish, ingredient)
        if rule.percentile_position is None or stats is None:
            quantities.append(
                _with_id(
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
            )
            continue

        low_g, best_g, high_g = interpolate_percentile(stats, rule.percentile_position, scale)
        confidence = compute_confidence(stats)
        flag = confidence < 0.5

        low_g = round(low_g * mult, 2)
        best_g = round(best_g * mult, 2)
        high_g = round(high_g * mult, 2)

        if split_repeated:
            low_g, best_g, high_g = _apply_budget_split(
                ingredient, low_g, best_g, high_g, used_budget_g
            )

        quantities.append(
            _with_id(
                {
                    "ingredient": ingredient,
                    "low_g": low_g,
                    "best_g": best_g,
                    "high_g": high_g,
                    "confidence": confidence,
                    "flag_for_review": flag,
                    "t_start": t_start,
                    "category": category,
                }
            )
        )

    out: dict[str, Any] = {"quantities": quantities}
    if "request_id" in event:
        out["request_id"] = event["request_id"]
    return out


def _update_job_status(
    event: dict[str, Any],
    status: str,
    dynamodb_resource: Any = None,
) -> None:
    """Optionally update RecipesAndJobs status when JOBS_TABLE and jobId are present."""
    table_name = os.environ.get("JOBS_TABLE", "").strip()
    job_id = str(event.get("jobId") or event.get("job_id") or "").strip()
    if not table_name or not job_id:
        return
    try:
        ddb = dynamodb_resource or boto3.resource("dynamodb")
        ddb.Table(table_name).update_item(
            Key={"jobId": job_id},
            UpdateExpression="SET #st = :s",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={":s": status},
        )
    except Exception as exc:
        logger.warning("Failed to update JOBS_TABLE=%s for jobId=%s: %s", table_name, job_id, exc)


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    store: Optional[LookupStore] = None,
    dynamodb_resource: Any = None,
) -> dict[str, Any]:
    """AWS Lambda entrypoint supporting Contract C and Manish's NLP ml_request schema."""
    _update_job_status(event, "IMPUTING", dynamodb_resource=dynamodb_resource)
    active_store = store or _build_default_store()
    return impute_quantities(event, active_store)
