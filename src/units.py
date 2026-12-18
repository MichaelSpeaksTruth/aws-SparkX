"""Unit parsing and gram conversion with documented culinary densities."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

# Standard metric-kitchen volume assumptions used across all volume conversions:
#   1 cup  = 240.0 ml
#   1 tbsp = 15.0 ml
#   1 tsp  = 5.0 ml
#   1 l    = 1000.0 ml
VOLUME_TO_ML: dict[str, float] = {
    "ml": 1.0,
    "milliliter": 1.0,
    "milliliters": 1.0,
    "millilitre": 1.0,
    "millilitres": 1.0,
    "l": 1000.0,
    "liter": 1000.0,
    "liters": 1000.0,
    "litre": 1000.0,
    "litres": 1000.0,
    "cup": 240.0,
    "cups": 240.0,
    "c": 240.0,
    "tbsp": 15.0,
    "tbs": 15.0,
    "tbspn": 15.0,
    "tablespoon": 15.0,
    "tablespoons": 15.0,
    "tsp": 5.0,
    "tspn": 5.0,
    "teaspoon": 5.0,
    "teaspoons": 5.0,
}

MASS_TO_GRAMS: dict[str, float] = {
    "g": 1.0,
    "gm": 1.0,
    "gms": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "kilogram": 1000.0,
    "kilograms": 1000.0,
    "oz": 28.3495,
    "ounce": 28.3495,
    "ounces": 28.3495,
    "lb": 453.592,
    "lbs": 453.592,
    "pound": 453.592,
    "pounds": 453.592,
}

PIECE_UNITS: set[str] = {
    "piece",
    "pieces",
    "pc",
    "pcs",
    "pod",
    "pods",
    "clove",
    "cloves",
    "whole",
}

UNSUPPORTED_UNITS: set[str] = {
    "pinch",
    "pinches",
    "handful",
    "handfuls",
    "strand",
    "strands",
    "drop",
    "drops",
    "can",
    "cans",
    "tin",
    "tins",
    "inch",
    "inches",
    "stick",
    "sticks",
    "leaf",
    "leaves",
    "bunch",
    "bunches",
    "sprig",
    "sprigs",
    "dash",
    "dashes",
    "fl",
    "fl oz",
}

# Single documented density table (g/ml and optional g/piece) with explicit assumptions.
# Ingredients missing from this table are NEVER guessed — rows are dropped and logged.
DENSITY_TABLE: dict[str, dict[str, float]] = {
    # Ghee (clarified butter): ~218 g per 240 ml cup (melted/semi-solid culinary density)
    "ghee": {"g_per_ml": 0.91},
    # Butter: ~227 g per 240 ml cup (USDA standard butter density)
    "butter": {"g_per_ml": 0.95},
    # Sugar (granulated/caster/brown packed lightly): ~200 g per 240 ml cup
    "cheeni": {"g_per_ml": 0.8333},
    # Grated carrot: ~125 g per 240 ml cup loosely packed; ~80 g per medium whole carrot
    "gajar": {"g_per_ml": 0.52, "g_per_piece": 80.0},
    # Khoya / mawa (grated/crumbled milk solids): ~204 g per 240 ml cup (per dataset 400-410g / 2 cups)
    "khoya": {"g_per_ml": 0.85},
    # Milk: 1 ml milk ~= 1.0 g (explicitly specified in project normalization rules)
    "doodh": {"g_per_ml": 1.0},
    # Heavy/fresh cream: ~240 g per 240 ml cup (approx. water/milk density)
    "cream": {"g_per_ml": 1.0},
    # Cashews (whole/chopped): ~140 g per 240 ml cup; ~1.5 g per whole cashew kernel
    "kaju": {"g_per_ml": 0.58, "g_per_piece": 1.5},
    # Almonds (whole/sliced): ~144 g per 240 ml cup; ~1.2 g per whole almond kernel
    "badam": {"g_per_ml": 0.60, "g_per_piece": 1.2},
    # Raisins (golden/sultana): ~150 g per 240 ml cup; ~0.5 g per individual raisin
    "kishmish": {"g_per_ml": 0.625, "g_per_piece": 0.5},
    # Cardamom (ground powder ~0.42 g/ml, ~2.1 g/tsp; whole green pod ~0.2 g/pod)
    "elaichi": {"g_per_ml": 0.42, "g_per_piece": 0.2},
    # Cloves (ground ~0.44 g/ml, ~2.2 g/tsp; whole dried bud ~0.1 g/clove)
    "laung": {"g_per_ml": 0.44, "g_per_piece": 0.1},
    # Semolina / sooji / rava: ~160 g per 240 ml cup (dry coarse/fine semolina)
    "sooji": {"g_per_ml": 0.6667},
    # Raw rice (basmati/short grain): ~185 g per 240 ml cup
    "chawal": {"g_per_ml": 0.77},
    # Water: 1.0 g per ml
    "paani": {"g_per_ml": 1.0},
    # Pistachios (shelled): ~125 g per 240 ml cup; ~0.7 g per pistachio kernel
    "pista": {"g_per_ml": 0.52, "g_per_piece": 0.7},
    # Sweetened condensed milk: ~306 g per 240 ml cup
    "condensed_milk": {"g_per_ml": 1.275},
    # Milk powder: ~120 g per 240 ml cup
    "milk_powder": {"g_per_ml": 0.50},
    # Jaggery (grated/powdered): ~180 g per 240 ml cup
    "gud": {"g_per_ml": 0.75},
    # Desiccated / grated coconut: ~85 g per 240 ml cup
    "nariyal": {"g_per_ml": 0.354},
}

UNICODE_FRACTIONS: dict[str, str] = {
    "½": "1/2",
    "⅓": "1/3",
    "⅔": "2/3",
    "¼": "1/4",
    "¾": "3/4",
    "⅕": "1/5",
    "⅖": "2/5",
    "⅗": "3/5",
    "⅘": "4/5",
    "⅙": "1/6",
    "⅚": "5/6",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8",
}

_ALL_UNIT_WORDS = (
    sorted(
        set(MASS_TO_GRAMS) | set(VOLUME_TO_ML) | PIECE_UNITS | UNSUPPORTED_UNITS,
        key=len,
        reverse=True,
    )
)
_UNIT_PATTERN = "|".join(re.escape(u) for u in _ALL_UNIT_WORDS)

# Matches a single numeric token: decimal, integer, or simple fraction (e.g., 1.5, 1/2, 1 1/2, 1-1/2)
_SINGLE_NUM = r"(?:\d+\s+\d+/\d+|\d+-\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
_QTY_EXPR = rf"(?P<qty>{_SINGLE_NUM}(?:\s*(?:-|–|to)\s*{_SINGLE_NUM})?)"
_LEADING_QTY_UNIT_RE = re.compile(
    rf"^\s*{_QTY_EXPR}\s*(?P<unit>(?:{_UNIT_PATTERN})\b)?",
    re.IGNORECASE,
)
_SLASH_ALT_RE = re.compile(
    rf"/\s*{_QTY_EXPR}\s*(?P<unit>(?:{_UNIT_PATTERN})\b)",
    re.IGNORECASE,
)
_PAREN_QTY_UNIT_RE = re.compile(
    rf"\(\s*{_QTY_EXPR}\s*(?P<unit>(?:{_UNIT_PATTERN})\b)\s*\)",
    re.IGNORECASE,
)
_COMPOUND_ADD_RE = re.compile(
    rf"(?:^|\+)\s*{_QTY_EXPR}\s*(?P<unit>(?:{_UNIT_PATTERN})\b)?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedQuantity:
    """Result of parsing a quantity expression and optional unit."""

    quantity: float
    unit: str
    remainder: str


def normalize_unicode_fractions(text: str) -> str:
    """Replace unicode vulgar fraction characters with ASCII fractions."""
    out = text
    for char, repl in UNICODE_FRACTIONS.items():
        # Insert space if preceded by a digit (e.g. '1½' -> '1 1/2')
        out = re.sub(rf"(\d){re.escape(char)}", rf"\1 {repl}", out)
        out = out.replace(char, f" {repl} ")
    return re.sub(r"\s+", " ", out).strip()


def _parse_single_number(token: str) -> float:
    """Parse an integer, decimal, simple fraction, or mixed fraction like '1 1/2' or '1-1/2'."""
    tok = token.strip()
    if " " in tok:
        whole, frac = tok.split(None, 1)
        return float(whole) + _parse_single_number(frac)
    if "-" in tok and "/" in tok:
        whole, frac = tok.split("-", 1)
        return float(whole) + _parse_single_number(frac)
    if "/" in tok:
        num, den = tok.split("/", 1)
        den_val = float(den)
        if den_val == 0:
            raise ValueError(f"Zero denominator in fraction: {token}")
        return float(num) / den_val
    return float(tok)


def parse_number_or_range(expr: str) -> float:
    """Parse a single number, fraction, or range (returning midpoint)."""
    cleaned = expr.strip()
    # First check explicit 'to' or en-dash separator
    parts = re.split(r"\s+(?:to)\s+|\s*–\s*", cleaned, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        low = _parse_single_number(parts[0])
        high = _parse_single_number(parts[1])
        return (low + high) / 2.0

    # Check hyphen range, making sure NOT to split mixed fraction like '1-1/2'
    if re.fullmatch(rf"{_SINGLE_NUM}\s*-\s*{_SINGLE_NUM}", cleaned):
        # If it matches 'int-int/int' (e.g. '1-1/2'), treat as mixed fraction, not range
        if re.fullmatch(r"\d+-\d+/\d+", cleaned):
            return _parse_single_number(cleaned)
        left, right = re.split(r"\s*-\s*", cleaned, maxsplit=1)
        return (_parse_single_number(left) + _parse_single_number(right)) / 2.0

    return _parse_single_number(cleaned)


def parse_quantity_and_unit(line: str) -> Optional[ParsedQuantity]:
    """Extract primary (quantity, unit) from an ingredient line.

    Prefers explicit mass units in slash/parenthetical annotations (e.g.
    '2 cups khoya (400 to 410 g)' or '1/2 cup/100 g sugar') when present,
    and sums compound '+' terms (e.g. '1/2 cup + 2 tablespoons sugar').
    """
    norm = normalize_unicode_fractions(line)
    m = _LEADING_QTY_UNIT_RE.match(norm)
    if not m:
        return None

    primary_qty = parse_number_or_range(m.group("qty"))
    primary_unit = (m.group("unit") or "").lower().strip()
    remainder = norm[m.end() :].strip()

    # Check for compound '+' quantity (e.g., '1/2 cup + 2 tablespoons sugar')
    if remainder.startswith("+"):
        plus_match = _LEADING_QTY_UNIT_RE.match(remainder[1:].strip())
        if plus_match and plus_match.group("unit"):
            sec_qty = parse_number_or_range(plus_match.group("qty"))
            sec_unit = plus_match.group("unit").lower().strip()
            # Keep compound as a special list? Convert both via ml if both are volume, or keep primary
            if primary_unit in VOLUME_TO_ML and sec_unit in VOLUME_TO_ML:
                total_ml = primary_qty * VOLUME_TO_ML[primary_unit] + sec_qty * VOLUME_TO_ML[sec_unit]
                return ParsedQuantity(
                    quantity=total_ml,
                    unit="ml",
                    remainder=remainder[1:].strip()[plus_match.end() :].strip(),
                )
            if primary_unit in MASS_TO_GRAMS and sec_unit in MASS_TO_GRAMS:
                total_g = primary_qty * MASS_TO_GRAMS[primary_unit] + sec_qty * MASS_TO_GRAMS[sec_unit]
                return ParsedQuantity(
                    quantity=total_g,
                    unit="g",
                    remainder=remainder[1:].strip()[plus_match.end() :].strip(),
                )

    # Check for slash alternative like '1/2 cup/100 g sugar' or '1 1/2 lb/680 g carrots'
    slash_m = _SLASH_ALT_RE.match(remainder)
    if slash_m:
        alt_unit = slash_m.group("unit").lower().strip()
        alt_qty = parse_number_or_range(slash_m.group("qty"))
        new_rem = remainder[slash_m.end() :].strip()
        # Prefer explicit metric mass/volume in slash alt when primary is non-metric or volume
        if primary_unit not in MASS_TO_GRAMS and (
            alt_unit in MASS_TO_GRAMS or alt_unit in VOLUME_TO_ML
        ):
            return ParsedQuantity(quantity=alt_qty, unit=alt_unit, remainder=new_rem)
        if primary_unit in MASS_TO_GRAMS and alt_unit in MASS_TO_GRAMS:
            return ParsedQuantity(quantity=alt_qty, unit=alt_unit, remainder=new_rem)
        remainder = new_rem

    # Check for explicit gram/kg weight inside parentheses, e.g. '2 cups khoya (400 to 410 g)'
    if primary_unit not in MASS_TO_GRAMS:
        for pm in _PAREN_QTY_UNIT_RE.finditer(norm):
            p_unit = pm.group("unit").lower().strip()
            if p_unit in MASS_TO_GRAMS:
                p_qty = parse_number_or_range(pm.group("qty"))
                cleaned_rem = (norm[m.end() : pm.start()] + " " + norm[pm.end() :]).strip()
                return ParsedQuantity(quantity=p_qty, unit=p_unit, remainder=cleaned_rem)

    # Unitless count (e.g., '10 cashew, chopped', '15 almonds') -> treat as 'piece'
    if not primary_unit:
        primary_unit = "piece"

    return ParsedQuantity(quantity=primary_qty, unit=primary_unit, remainder=remainder)


def convert_to_grams(
    quantity: float,
    unit: str,
    canonical_ingredient: str,
) -> tuple[Optional[float], Optional[str]]:
    """Convert a parsed (quantity, unit) to grams using DENSITY_TABLE.

    Returns (grams, None) on success or (None, drop_reason) when conversion is impossible.
    Never guesses unknown densities or piece weights.
    """
    if quantity <= 0:
        return None, "non_positive_quantity"

    u = unit.lower().strip()
    if u in MASS_TO_GRAMS:
        return round(quantity * MASS_TO_GRAMS[u], 4), None

    if u in UNSUPPORTED_UNITS:
        return None, f"unsupported_unit:{u}"

    spec = DENSITY_TABLE.get(canonical_ingredient)
    if spec is None:
        return None, f"unknown_density:{canonical_ingredient}"

    if u in VOLUME_TO_ML:
        g_per_ml = spec.get("g_per_ml")
        if g_per_ml is None:
            return None, f"unknown_density:{canonical_ingredient}"
        ml = quantity * VOLUME_TO_ML[u]
        return round(ml * g_per_ml, 4), None

    if u in PIECE_UNITS:
        g_per_piece = spec.get("g_per_piece")
        if g_per_piece is None:
            return None, f"unknown_piece_weight:{canonical_ingredient}"
        return round(quantity * g_per_piece, 4), None

    return None, f"unsupported_unit:{u}"
