"""Vague-word lookup table builder (Contract B)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DEFAULT_VAGUE_OUT = Path("out/vague_word_lookup.csv")

VAGUE_WORD_COLUMNS = [
    "vague_word",
    "category",
    "percentile_position",
    "fixed_amount",
    "fixed_unit",
]

VAGUE_WORD_ROWS: list[dict[str, object]] = [
    {
        "vague_word": "thoda sa",
        "category": "range",
        "percentile_position": 0.25,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "zara sa",
        "category": "range",
        "percentile_position": 0.25,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "andaaz se",
        "category": "range",
        "percentile_position": 0.50,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "theek-thaak",
        "category": "range",
        "percentile_position": 0.50,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "bahut sara",
        "category": "range",
        "percentile_position": 0.75,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "khub",
        "category": "range",
        "percentile_position": 0.75,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "chutki bhar",
        "category": "fixed",
        "percentile_position": None,
        "fixed_amount": 0.5,
        "fixed_unit": "g",
    },
    {
        "vague_word": "barik sa",
        "category": "texture",
        "percentile_position": None,
        "fixed_amount": None,
        "fixed_unit": None,
    },
    {
        "vague_word": "gul jaaye",
        "category": "texture",
        "percentile_position": None,
        "fixed_amount": None,
        "fixed_unit": None,
    },
]


def build_vague_word_table() -> pd.DataFrame:
    """Return the vague-word lookup DataFrame matching Data Contract B."""
    return pd.DataFrame(VAGUE_WORD_ROWS, columns=VAGUE_WORD_COLUMNS)


def write_vague_word_table(out_path: Path = DEFAULT_VAGUE_OUT) -> pd.DataFrame:
    """Write out/vague_word_lookup.csv and return the DataFrame."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df = build_vague_word_table()
    df.to_csv(out_path, index=False)
    return df
