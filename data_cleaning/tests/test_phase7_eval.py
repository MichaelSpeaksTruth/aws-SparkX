"""Phase 7 tests for real-cook accuracy evaluation, template creation, and charting."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.evaluate import run_measured_evaluation


def test_missing_measured_csv_creates_template(tmp_path: Path) -> None:
    missing_csv = tmp_path / "measured_amounts.csv"
    template_csv = tmp_path / "measured_amounts_template.csv"
    report_out = tmp_path / "accuracy_report.md"
    chart_out = tmp_path / "accuracy_comparison.png"

    res = run_measured_evaluation(
        measured_csv=missing_csv,
        template_csv=template_csv,
        report_out=report_out,
        chart_out=chart_out,
    )
    assert res is None
    assert template_csv.exists()
    tmpl_df = pd.read_csv(template_csv)
    assert list(tmpl_df.columns) == ["ingredient", "vague_word", "measured_g"]
    assert tmpl_df.empty
    assert not report_out.exists()


def test_measured_evaluation_writes_report_and_png(tmp_path: Path) -> None:
    measured_csv = tmp_path / "measured_amounts.csv"
    pd.DataFrame(
        [
            {"ingredient": "ghee", "vague_word": "thoda sa", "measured_g": 45.0},
            {"ingredient": "cheeni", "vague_word": "andaaz se", "measured_g": 210.0},
            {"ingredient": "doodh", "vague_word": "bahut sara", "measured_g": 950.0},
        ]
    ).to_csv(measured_csv, index=False)

    report_out = tmp_path / "accuracy_report.md"
    chart_out = tmp_path / "accuracy_comparison.png"
    summary = run_measured_evaluation(
        measured_csv=measured_csv,
        template_csv=tmp_path / "template.csv",
        report_out=report_out,
        chart_out=chart_out,
    )
    assert summary is not None
    assert summary["baseline"]["n_evaluated"] == 3
    assert summary["baseline"]["pct_within_range"] == pytest.approx(100.0)
    assert summary["baseline"]["mae_g"] >= 0.0

    assert report_out.exists()
    report_text = report_out.read_text(encoding="utf-8")
    assert "Statistical Lookup" in report_text

    assert chart_out.exists()
    assert chart_out.stat().st_size > 1000
