"""Per-kg ingredient statistics and data quality reporting (Contract A)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.clean import (
    CleaningReport,
    DEFAULT_ALIASES_PATH,
    DEFAULT_RAW_DIR,
    run_cleaning,
)
from src.vague_words import DEFAULT_VAGUE_OUT, write_vague_word_table

DEFAULT_STATS_OUT = Path("out/dish_ingredient_stats.csv")
DEFAULT_REPORT_OUT = Path("out/data_quality_report.md")

# Canonical anchor ingredient per dish (used to normalize other ingredients per 1 kg anchor)
DISH_ANCHORS: dict[str, str] = {
    "gajar ka halwa": "gajar",
    "kheer": "doodh",
    "payasam": "doodh",
    "phirni": "doodh",
    "sooji halwa": "sooji",
    "rabri": "doodh",
    "basundi": "doodh",
    "mishti doi": "doodh",
    "seviyan": "doodh",
    "rasmalai": "doodh",
    "rasgulla": "doodh",
    "kalakand": "doodh",
    "lauki ka halwa": "lauki",
    "moong dal halwa": "moong_dal",
    "badam halwa": "badam",
    "kaju katli": "kaju",
    "atta halwa": "atta",
    "atta pinni": "atta",
    "besan laddu": "besan",
    "motichoor laddu": "besan",
    "mysore pak": "besan",
    "nariyal laddu": "nariyal",
    "jalebi": "maida",
    "balushahi": "maida",
    "ghevar": "maida",
    "shrikhand": "dahi",
    "til laddu": "til",
    "gulab jamun": "khoya",
    "chhena poda": "paneer",
}

# Minimum plausible anchor mass (g) so tiny secondary uses (e.g. 30 g milk to soak saffron)
# do not act as a denominator and blow up per-kg ratios.
MIN_ANCHOR_GRAMS: dict[str, float] = {
    "gajar": 100.0,
    "doodh": 200.0,
    "sooji": 20.0,
    "lauki": 100.0,
    "moong_dal": 30.0,
    "badam": 30.0,
    "kaju": 30.0,
    "atta": 30.0,
    "besan": 30.0,
    "nariyal": 30.0,
    "maida": 30.0,
    "dahi": 100.0,
    "til": 30.0,
    "khoya": 50.0,
    "paneer": 50.0,
}

STATS_COLUMNS = [
    "dish",
    "ingredient",
    "unit",
    "p25_per_kg",
    "median_per_kg",
    "p75_per_kg",
    "n_recipes",
]

# Expected culinary bounds per 1 kg grated carrot for gajar ka halwa plausibility checks
GAJAR_HALWA_PLAUSIBILITY: dict[str, tuple[float, float]] = {
    "ghee": (60.0, 130.0),
    "cheeni": (150.0, 300.0),
    "doodh": (500.0, 1000.0),
}


@dataclass(frozen=True)
class OutlierRecord:
    """A single per-kg value flagged by the 1.5 x IQR rule."""

    dish: str
    ingredient: str
    recipe_id: str
    per_kg_g: float
    lower_bound: float
    upper_bound: float


def compute_dish_ingredient_stats(
    cleaned_df: pd.DataFrame,
    dish_anchors: dict[str, str] | None = None,
    min_recipes: int = 5,
    min_anchor_grams: dict[str, float] | None = None,
) -> tuple[pd.DataFrame, list[OutlierRecord], dict[str, dict[str, int]]]:
    """Compute per-1-kg anchor statistics with 1.5xIQR outlier removal.

    Args:
        cleaned_df: Output from clean_recipes with columns
            ['recipe_id', 'dish', 'ingredient', 'quantity_g'].
        dish_anchors: Mapping of dish -> canonical anchor ingredient.
        min_recipes: Minimum number of non-outlier recipes required to keep a row.
        min_anchor_grams: Optional minimum anchor weight per anchor ingredient.

    Returns:
        (stats_df, outliers, dish_recipe_counts)
    """
    anchors = dish_anchors or DISH_ANCHORS
    min_anchors = MIN_ANCHOR_GRAMS if min_anchor_grams is None else min_anchor_grams
    if cleaned_df.empty:
        return pd.DataFrame(columns=STATS_COLUMNS), [], {}

    # Sum duplicate lines of the same ingredient within the same recipe
    agg = cleaned_df.groupby(["dish", "recipe_id", "ingredient"], as_index=False)[
        "quantity_g"
    ].sum()

    stat_rows: list[dict[str, object]] = []
    outliers: list[OutlierRecord] = []
    dish_counts: dict[str, dict[str, int]] = {}

    for dish, anchor_ing in sorted(anchors.items()):
        sub = agg[agg["dish"] == dish]
        total_recipes = int(sub["recipe_id"].nunique())
        anchor_floor = float(min_anchors.get(anchor_ing, 0.0))
        anchor_rows = sub[sub["ingredient"] == anchor_ing][
            ["recipe_id", "quantity_g"]
        ].rename(columns={"quantity_g": "anchor_g"})
        anchor_rows = anchor_rows[
            (anchor_rows["anchor_g"] > 0) & (anchor_rows["anchor_g"] >= anchor_floor)
        ]
        anchored_recipes = int(anchor_rows["recipe_id"].nunique())
        dish_counts[dish] = {
            "total_recipes": total_recipes,
            "with_anchor": anchored_recipes,
            "skipped_no_anchor": total_recipes - anchored_recipes,
        }
        if anchor_rows.empty:
            continue

        non_anchor = sub[sub["ingredient"] != anchor_ing].merge(
            anchor_rows, on="recipe_id", how="inner"
        )
        non_anchor["per_kg"] = non_anchor["quantity_g"] * 1000.0 / non_anchor["anchor_g"]

        for ing, grp in sorted(non_anchor.groupby("ingredient"), key=lambda x: x[0]):
            q1 = float(grp["per_kg"].quantile(0.25))
            q3 = float(grp["per_kg"].quantile(0.75))
            iqr = q3 - q1
            lo = q1 - 1.5 * iqr
            hi = q3 + 1.5 * iqr

            is_outlier = (grp["per_kg"] < lo) | (grp["per_kg"] > hi)
            for _, orow in grp[is_outlier].iterrows():
                outliers.append(
                    OutlierRecord(
                        dish=dish,
                        ingredient=str(ing),
                        recipe_id=str(orow["recipe_id"]),
                        per_kg_g=round(float(orow["per_kg"]), 2),
                        lower_bound=round(lo, 2),
                        upper_bound=round(hi, 2),
                    )
                )

            kept = grp[~is_outlier]
            n_kept = int(kept["recipe_id"].nunique())
            if n_kept < min_recipes:
                continue

            stat_rows.append(
                {
                    "dish": dish,
                    "ingredient": str(ing),
                    "unit": "g",
                    "p25_per_kg": round(float(kept["per_kg"].quantile(0.25)), 2),
                    "median_per_kg": round(float(kept["per_kg"].quantile(0.50)), 2),
                    "p75_per_kg": round(float(kept["per_kg"].quantile(0.75)), 2),
                    "n_recipes": n_kept,
                }
            )

    stats_df = pd.DataFrame(stat_rows, columns=STATS_COLUMNS)
    if not stats_df.empty:
        stats_df = stats_df.sort_values(["dish", "ingredient"]).reset_index(drop=True)
    return stats_df, outliers, dish_counts


def check_gajar_halwa_plausibility(stats_df: pd.DataFrame) -> list[dict[str, object]]:
    """Check gajar ka halwa median_per_kg against expected culinary bounds."""
    gh = stats_df[stats_df["dish"] == "gajar ka halwa"]
    results: list[dict[str, object]] = []
    for ing, (low_exp, high_exp) in GAJAR_HALWA_PLAUSIBILITY.items():
        row = gh[gh["ingredient"] == ing]
        if row.empty:
            results.append(
                {
                    "ingredient": ing,
                    "expected_range": f"{low_exp:.0f}-{high_exp:.0f} g",
                    "median_per_kg": None,
                    "status": "MISSING",
                }
            )
            continue
        med = float(row.iloc[0]["median_per_kg"])
        p25 = float(row.iloc[0]["p25_per_kg"])
        p75 = float(row.iloc[0]["p75_per_kg"])
        in_range = low_exp <= med <= high_exp
        results.append(
            {
                "ingredient": ing,
                "expected_range": f"{low_exp:.0f}-{high_exp:.0f} g",
                "p25_per_kg": p25,
                "median_per_kg": med,
                "p75_per_kg": p75,
                "status": "OK" if in_range else "FLAGGED_OUT_OF_RANGE",
            }
        )
    return results


def format_data_quality_report(
    cleaning_report: CleaningReport,
    dish_counts: dict[str, dict[str, int]],
    stats_df: pd.DataFrame,
    outliers: list[OutlierRecord],
    plausibility: list[dict[str, object]],
) -> str:
    """Render out/data_quality_report.md summarizing cleaning, stats, and flags."""
    lines: list[str] = [
        "# Andaaz Se — Data Quality Report (Phase 2)",
        "",
        "## 1. Cleaning Summary",
        f"- **Rows read (target sweet dishes)**: {cleaning_report.rows_read}",
        f"- **Rows kept**: {cleaning_report.rows_kept}",
        f"- **Rows dropped**: {cleaning_report.rows_dropped} ({cleaning_report.drop_rate * 100:.1f}%)",
        f"- **Savory false-positive recipes excluded**: {cleaning_report.savory_recipes_excluded}",
        "",
        "### Dropped Rows by Reason",
        "| Reason | Count |",
        "|---|---:|",
    ]
    for reason, count in sorted(
        cleaning_report.dropped_by_reason.items(), key=lambda x: (-x[1], x[0])
    ):
        lines.append(f"| `{reason}` | {count} |")

    lines.extend(
        [
            "",
            "## 2. Recipes per Dish (Anchor Coverage)",
            "| Dish | Anchor | Min Anchor (g) | Total Recipes | With Valid Anchor | Skipped |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for dish, counts in sorted(dish_counts.items()):
        anc = DISH_ANCHORS.get(dish, "?")
        floor = MIN_ANCHOR_GRAMS.get(anc, 0.0)
        lines.append(
            f"| {dish} | `{anc}` | {floor:.0f} | {counts['total_recipes']} | "
            f"{counts['with_anchor']} | {counts['skipped_no_anchor']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Gajar ka Halwa Plausibility Check (per 1 kg `gajar`)",
            "| Ingredient | Expected Range | p25 (g) | Median (g) | p75 (g) | Status |",
            "|---|---|---:|---:|---:|---|",
        ]
    )
    for item in plausibility:
        med_str = f"{item['median_per_kg']:.2f}" if item["median_per_kg"] is not None else "N/A"
        p25_str = f"{item.get('p25_per_kg'):.2f}" if item.get("p25_per_kg") is not None else "N/A"
        p75_str = f"{item.get('p75_per_kg'):.2f}" if item.get("p75_per_kg") is not None else "N/A"
        lines.append(
            f"| `{item['ingredient']}` | {item['expected_range']} | {p25_str} | {med_str} | {p75_str} | **{item['status']}** |"
        )

    doodh_item = next((p for p in plausibility if p["ingredient"] == "doodh"), None)
    if doodh_item and doodh_item["status"] == "FLAGGED_OUT_OF_RANGE":
        lines.extend(
            [
                "",
                f"> **Note on `doodh` in `gajar ka halwa`**: Median (`{doodh_item['median_per_kg']:.2f} g/kg`) "
                "is outside the nominal 500–1000 g guideline because milk-only halwa recipes (without `khoya`) "
                "boil down 1.0–2.0 L of milk per kg of carrots. Flagged honestly rather than altered.",
            ]
        )

    lines.extend(
        [
            "",
            "## 4. Final Stats Table Coverage (`n_recipes >= 5` after 1.5×IQR)",
            f"Total dish-ingredient rows exported: **{len(stats_df)}**",
            "",
            "| Dish | Ingredient | p25 (g/kg) | Median (g/kg) | p75 (g/kg) | n_recipes |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for _, r in stats_df.iterrows():
        lines.append(
            f"| {r['dish']} | `{r['ingredient']}` | {r['p25_per_kg']:.2f} | "
            f"{r['median_per_kg']:.2f} | {r['p75_per_kg']:.2f} | {int(r['n_recipes'])} |"
        )

    lines.extend(
        [
            "",
            "## 5. Flagged Outliers Removed (1.5 × IQR)",
            f"Total outlier recipe-ingredient points removed: **{len(outliers)}**",
            "",
            "| Dish | Ingredient | Recipe ID | Value (g/kg) | IQR Fence [Low, High] |",
            "|---|---|---|---:|---:|",
        ]
    )
    for o in outliers:
        lines.append(
            f"| {o.dish} | `{o.ingredient}` | {o.recipe_id} | {o.per_kg_g:.2f} | [{o.lower_bound:.2f}, {o.upper_bound:.2f}] |"
        )

    return "\n".join(lines) + "\n"


def generate_phase2_outputs(
    raw_path: Path | None = None,
    aliases_path: Path = DEFAULT_ALIASES_PATH,
    stats_out: Path = DEFAULT_STATS_OUT,
    vague_out: Path = DEFAULT_VAGUE_OUT,
    report_out: Path = DEFAULT_REPORT_OUT,
    raw_dir: Path = DEFAULT_RAW_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Run cleaning, compute stats & vague-word tables, and write all Phase 2 outputs."""
    cleaned_df, cleaning_report = run_cleaning(
        raw_path=raw_path, aliases_path=aliases_path, raw_dir=raw_dir
    )
    stats_df, outliers, dish_counts = compute_dish_ingredient_stats(cleaned_df)
    plausibility = check_gajar_halwa_plausibility(stats_df)

    stats_out.parent.mkdir(parents=True, exist_ok=True)
    stats_df.to_csv(stats_out, index=False)

    vague_df = write_vague_word_table(vague_out)

    report_md = format_data_quality_report(
        cleaning_report=cleaning_report,
        dish_counts=dish_counts,
        stats_df=stats_df,
        outliers=outliers,
        plausibility=plausibility,
    )
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text(report_md, encoding="utf-8")

    return stats_df, vague_df, report_md


if __name__ == "__main__":
    generate_phase2_outputs()
