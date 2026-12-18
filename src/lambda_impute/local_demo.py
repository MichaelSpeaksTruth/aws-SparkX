"""Local demo runner for Imputation Lambda using out/ CSVs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.lambda_impute.handler import CsvLookupStore, lambda_handler

SAMPLE_EVENT: dict[str, Any] = {
    "dish": "gajar ka halwa",
    "anchor": {"ingredient": "gajar", "quantity_g": 1000},
    "items": [
        {"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 18.2, "t_end": 20.1},
        {"ingredient": "doodh", "vague_word": "bahut sara", "category": "range", "t_start": 54.0, "t_end": 56.5},
        {"ingredient": "gajar", "vague_word": "gul jaaye", "category": "texture", "t_start": 110.4, "t_end": 112.0},
        {"ingredient": "cheeni", "vague_word": "andaaz se", "category": "range", "t_start": 142.0, "t_end": 144.3},
        {"ingredient": "elaichi", "vague_word": "chutki bhar", "category": "fixed", "t_start": 175.5, "t_end": 177.0},
        {"ingredient": "kaju", "vague_word": "thoda sa", "category": "range", "t_start": 192.0, "t_end": 193.8},
        {"ingredient": "kishmish", "vague_word": "zara sa", "category": "range", "t_start": 195.0, "t_end": 196.4},
        {"ingredient": "khoya", "vague_word": "thoda sa", "category": "range", "t_start": 210.0, "t_end": 212.0},
    ],
}


def run_demo(
    stats_csv: Path = Path("out/dish_ingredient_stats.csv"),
    vague_csv: Path = Path("out/vague_word_lookup.csv"),
) -> dict[str, list[dict[str, Any]]]:
    """Run SAMPLE_EVENT against local CSV lookup tables and print formatted output."""
    store = CsvLookupStore(stats_csv=stats_csv, vague_csv=vague_csv)
    result = lambda_handler(SAMPLE_EVENT, store=store)

    print(
        f"\nDemo: dish='{SAMPLE_EVENT['dish']}', "
        f"anchor={SAMPLE_EVENT['anchor']['quantity_g']} g {SAMPLE_EVENT['anchor']['ingredient']}\n"
    )
    header = (
        f"{'Ingredient':10s} {'Vague Word':12s} {'Category':8s} "
        f"{'low_g':>8s} {'best_g':>8s} {'high_g':>8s} {'Conf':>6s} {'Review?':8s}"
    )
    print(header)
    print("-" * len(header))

    for item, q in zip(SAMPLE_EVENT["items"], result["quantities"]):
        low = f"{q['low_g']:.2f}" if q["low_g"] is not None else "-"
        best = f"{q['best_g']:.2f}" if q["best_g"] is not None else "-"
        high = f"{q['high_g']:.2f}" if q["high_g"] is not None else "-"
        print(
            f"{q['ingredient']:10s} {item['vague_word']:12s} {q['category']:8s} "
            f"{low:>8s} {best:>8s} {high:>8s} {q['confidence']:6.2f} {str(q['flag_for_review']):8s}"
        )
    print()
    return result


if __name__ == "__main__":
    run_demo()
