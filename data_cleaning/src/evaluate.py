"""Real-cook accuracy evaluation against the statistical imputation baseline."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import matplotlib
import numpy as np
import pandas as pd

from src.lambda_impute.handler import CsvLookupStore, impute_quantities

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DEFAULT_MEASURED_CSV = Path("data/real/measured_amounts.csv")
DEFAULT_TEMPLATE_CSV = Path("data/real/measured_amounts_template.csv")
DEFAULT_ACCURACY_REPORT = Path("out/accuracy_report.md")
DEFAULT_ACCURACY_CHART = Path("out/accuracy_comparison.png")


def ensure_measured_template(template_path: Path = DEFAULT_TEMPLATE_CSV) -> Path:
    """Write an empty template CSV with the expected columns for real-cook measurements."""
    template_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(columns=["ingredient", "vague_word", "measured_g"]).to_csv(
        template_path, index=False
    )
    return template_path


def evaluate_measured_amounts(
    measured_csv: Path = DEFAULT_MEASURED_CSV,
    stats_csv: Path = Path("out/dish_ingredient_stats.csv"),
    vague_csv: Path = Path("out/vague_word_lookup.csv"),
    dish: str = "gajar ka halwa",
    anchor_ingredient: str = "gajar",
    anchor_g: float = 1000.0,
) -> tuple[pd.DataFrame, dict[str, dict[str, float]]]:
    """Compare statistical baseline predictions against measured_amounts.csv."""
    df = pd.read_csv(measured_csv)
    required = {"ingredient", "vague_word", "measured_g"}
    missing_cols = required - set(df.columns)
    if missing_cols:
        raise ValueError(f"measured_amounts.csv missing required columns: {sorted(missing_cols)}")
    if df.empty:
        raise ValueError("measured_amounts.csv has 0 rows; populate real measurements first.")

    store = CsvLookupStore(stats_csv=stats_csv, vague_csv=vague_csv)
    items = [
        {
            "ingredient": str(row["ingredient"]).strip().lower(),
            "vague_word": str(row["vague_word"]).strip().lower(),
            "t_start": float(idx),
            "t_end": float(idx) + 1.0,
        }
        for idx, row in df.iterrows()
    ]
    event = {
        "dish": dish,
        "anchor": {"ingredient": anchor_ingredient, "quantity_g": float(anchor_g)},
        "items": items,
    }
    base_out = impute_quantities(event, store=store)["quantities"]

    records: list[dict[str, object]] = []
    for idx, row in df.iterrows():
        measured_g = float(row["measured_g"])
        b = base_out[idx]
        b_best = b["best_g"]
        b_low = b["low_g"]
        b_high = b["high_g"]
        b_err = abs(b_best - measured_g) if b_best is not None else None
        b_in_range = (
            (b_low <= measured_g <= b_high)
            if (b_low is not None and b_high is not None)
            else None
        )
        records.append(
            {
                "ingredient": str(row["ingredient"]).strip().lower(),
                "vague_word": str(row["vague_word"]).strip().lower(),
                "measured_g": round(measured_g, 2),
                "baseline_low_g": b_low,
                "baseline_best_g": b_best,
                "baseline_high_g": b_high,
                "baseline_abs_err_g": round(b_err, 2) if b_err is not None else None,
                "baseline_in_range": b_in_range,
            }
        )

    eval_df = pd.DataFrame(records)
    errs = eval_df["baseline_abs_err_g"].dropna().astype(float)
    in_rng = eval_df["baseline_in_range"].dropna().astype(bool)
    summary = {
        "baseline": {
            "n_evaluated": int(len(errs)),
            "mae_g": round(float(errs.mean()), 2) if len(errs) else 0.0,
            "pct_within_range": round(float(in_rng.mean() * 100.0), 1) if len(in_rng) else 0.0,
        }
    }
    return eval_df, summary


def plot_accuracy_chart(
    eval_df: pd.DataFrame,
    chart_path: Path = DEFAULT_ACCURACY_CHART,
) -> Path:
    """Save a grouped bar chart comparing measured vs predicted quantities."""
    chart_path.parent.mkdir(parents=True, exist_ok=True)
    labels = [f"{r['ingredient']}\n({r['vague_word']})" for _, r in eval_df.iterrows()]
    x = np.arange(len(labels))
    width = 0.34

    fig, ax = plt.subplots(figsize=(max(7, len(labels) * 1.3), 4.5))
    ax.bar(x - width / 2, eval_df["measured_g"].astype(float), width, label="Measured (g)")
    ax.bar(
        x + width / 2,
        eval_df["baseline_best_g"].fillna(0.0).astype(float),
        width,
        label="Predicted (g)",
    )
    ax.set_ylabel("Quantity (g)")
    ax.set_title("Andaaz Se — Measured vs Predicted Quantities")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    return chart_path


def format_accuracy_report(
    eval_df: pd.DataFrame,
    summary: dict[str, dict[str, float]],
    chart_path: Path,
) -> str:
    """Render out/accuracy_report.md from real measured-vs-predicted results."""
    lines = [
        "# Andaaz Se — Real Cook Accuracy Report",
        "",
        "## 1. Summary Metrics",
        "| Method | Items Evaluated | MAE (g) | % Within Predicted Range |",
        "|---|---:|---:|---:|",
        f"| Statistical Lookup | {summary['baseline']['n_evaluated']} | {summary['baseline']['mae_g']:.2f} | {summary['baseline']['pct_within_range']:.1f}% |",
        "",
        f"Chart saved to `{chart_path.as_posix()}`.",
        "",
        "## 2. Per-Ingredient Comparison",
        "| Ingredient | Vague Word | Measured (g) | Predicted [low, best, high] (g) | Abs Error (g) | In Range? |",
        "|---|---|---:|---|---:|---|",
    ]
    for _, r in eval_df.iterrows():
        rng_str = (
            f"[{r['baseline_low_g']:.2f}, {r['baseline_best_g']:.2f}, {r['baseline_high_g']:.2f}]"
            if pd.notna(r["baseline_best_g"])
            else "N/A"
        )
        b_err = f"{r['baseline_abs_err_g']:.2f}" if pd.notna(r["baseline_abs_err_g"]) else "N/A"
        in_rng = str(r["baseline_in_range"]) if pd.notna(r["baseline_in_range"]) else "N/A"
        lines.append(
            f"| `{r['ingredient']}` | `{r['vague_word']}` | {r['measured_g']:.2f} | "
            f"{rng_str} | {b_err} | {in_rng} |"
        )
    return "\n".join(lines) + "\n"


def run_measured_evaluation(
    measured_csv: Path = DEFAULT_MEASURED_CSV,
    template_csv: Path = DEFAULT_TEMPLATE_CSV,
    report_out: Path = DEFAULT_ACCURACY_REPORT,
    chart_out: Path = DEFAULT_ACCURACY_CHART,
) -> Optional[dict[str, dict[str, float]]]:
    """Run real-cook evaluation if measured_amounts.csv exists; else write template CSV."""
    if not measured_csv.exists():
        ensure_measured_template(template_csv)
        print(
            f"Missing {measured_csv.as_posix()}. Created template at {template_csv.as_posix()} "
            "(columns: ingredient, vague_word, measured_g). Populate it with real test-cook "
            "measurements and re-run `python -m src.evaluate`."
        )
        return None

    eval_df, summary = evaluate_measured_amounts(measured_csv=measured_csv)
    plot_accuracy_chart(eval_df, chart_path=chart_out)
    report_md = format_accuracy_report(eval_df, summary, chart_path=chart_out)
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text(report_md, encoding="utf-8")
    print(f"Wrote {report_out.as_posix()} and {chart_out.as_posix()}")
    return summary


if __name__ == "__main__":
    run_measured_evaluation()
