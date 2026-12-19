"""Recipe cleaning, canonical ingredient mapping, and unit normalization."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd

from src.units import convert_to_grams, parse_quantity_and_unit

logger = logging.getLogger(__name__)

DEFAULT_RAW_PATH = Path("data/raw/gajar_halwa_plus_other_sweets.csv")
DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_ALIASES_PATH = Path("data/ingredient_aliases.csv")

# Savory or non-sweet false positives present in keyword-scraped sweet buckets
_SAVORY_EXCLUSION_RE = re.compile(
    r"\b(?:sabzi|curry|kurma|amti|pakoda|karela|saaru|savoury|savory|"
    r"khatta|ram ladoo|pittal|khatti|dahi gujiya|matar|garlic kheer|"
    r"salt pudding)\b",
    re.IGNORECASE,
)

# Leading prep adjectives (English + Hindi) that do not alter ingredient identity.
_LEADING_ADJECTIVES = {
    "fresh",
    "freshly",
    "chopped",
    "finely",
    "coarsely",
    "roughly",
    "sliced",
    "slivered",
    "grated",
    "peeled",
    "crushed",
    "ground",
    "powdered",
    "melted",
    "roasted",
    "toasted",
    "soaked",
    "whole",
    "raw",
    "deseeded",
    "shelled",
    "unsweetened",
    "coarse",
    "fine",
    "packed",
    "tightly",
    "warm",
    "hot",
    "cold",
    "chilled",
    "ripe",
    "medium",
    "large",
    "small",
    "good",
    "quality",
    "thickly",
    "thinly",
    "crumbled",
    "or",
    "and",
    # Hindi adjectives
    "अॉरेन्ज",
    "ऑरेंज",
    "लाल",
    "ताजा",
    "ताजी",
    "बड़ी",
    "बड़ा",
    "छोटी",
    "छोटा",
    "कद्दूकस",
    "बारीक",
    "कटा",
    "कटी",
    "कटे",
    "पिसी",
    "पिसा",
    "भुना",
    "भुनी",
    "पतली",
    "कसा",
    "हुआ",
}

_TRAILING_PREP_RE = re.compile(
    r",.*$"
    r"|\s+-\s+.*$"
    r"|\s+\((?:about|around|optional|unsweetened|1 tin|for\b|lightly\b|strands\b|if you\b|use\b|adjust\b|कटा|बारीक|छिली|यदि|कद्दूकस).*?\)"
    r"|\s+(?:for garnish|to taste|as required|optional)$",
    re.IGNORECASE,
)

# Direct mapping from recipes_all.csv dish_name -> canonical dish name
_RECIPES_ALL_DISH_MAP: dict[str, str] = {
    "gajar ka halwa": "gajar ka halwa",
    "kheer (rice / chawal kheer)": "kheer",
    "payasam (semiya / pal / paruppu)": "payasam",
    "phirni": "phirni",
    "suji halwa / rava kesari / sheera": "sooji halwa",
    "rabri / rabdi": "rabri",
    "basundi": "basundi",
    "mishti doi": "mishti doi",
    "seviyan / sheer khurma": "seviyan",
    "rasmalai": "rasmalai",
    "rasgulla": "rasgulla",
    "lauki ka halwa / dudhi halwa": "lauki ka halwa",
    "moong dal halwa": "moong dal halwa",
    "badam halwa": "badam halwa",
    "kaju katli": "kaju katli",
    "atta halwa / kada prasad": "atta halwa",
    "atta pinni / punjabi pinni": "atta pinni",
    "besan laddu": "besan laddu",
    "motichoor / boondi laddu": "motichoor laddu",
    "mysore pak": "mysore pak",
    "nariyal laddu / coconut ladoo": "nariyal laddu",
    "jalebi": "jalebi",
    "balushahi / badusha": "balushahi",
    "ghevar": "ghevar",
    "shrikhand": "shrikhand",
    "til laddu / tilgul": "til laddu",
    "gulab jamun": "gulab jamun",
    "kalakand / milk cake": "kalakand",
    "chhena poda": "chhena poda",
}


@dataclass
class CleaningReport:
    """Summary counters for rows read and dropped during cleaning."""

    rows_read: int = 0
    rows_kept: int = 0
    rows_dropped: int = 0
    savory_recipes_excluded: int = 0
    dropped_by_reason: dict[str, int] = field(default_factory=dict)

    @property
    def drop_rate(self) -> float:
        """Fraction of read rows dropped."""
        return (self.rows_dropped / self.rows_read) if self.rows_read else 0.0

    def record_drop(self, reason: str) -> None:
        """Increment drop counter for a specific reason."""
        self.rows_dropped += 1
        self.dropped_by_reason[reason] = self.dropped_by_reason.get(reason, 0) + 1


def load_alias_map(aliases_path: Path = DEFAULT_ALIASES_PATH) -> dict[str, str]:
    """Load lowercase alias -> canonical ingredient mapping from CSV."""
    df = pd.read_csv(aliases_path)
    alias_map: dict[str, str] = {}
    for _, row in df.iterrows():
        canonical = str(row["canonical"]).strip().lower()
        alias = str(row["alias"]).strip().lower()
        if canonical and alias:
            alias_map[alias] = canonical
            alias_map.setdefault(canonical, canonical)
    return alias_map


def map_canonical_dish(
    dish: str,
    dish_group: str = "",
    ak_bucket: str = "",
) -> Optional[str]:
    """Map raw dish metadata to a target canonical sweet dish, or None to exclude."""
    d = str(dish).strip().lower()
    grp = str(dish_group).strip().lower()
    ak = str(ak_bucket).strip().lower()

    if _SAVORY_EXCLUSION_RE.search(d):
        return None
    if d in _RECIPES_ALL_DISH_MAP:
        return _RECIPES_ALL_DISH_MAP[d]
    if grp == "gajar halwa":
        return "gajar ka halwa"
    if ak == "kheer" or (grp == "kheer/pudding" and "kheer" in d):
        return "kheer"
    if ak == "payasam" or any(w in d for w in ("payasam", "payasa", "payesh")):
        return "payasam"
    if ak == "phirni" or any(w in d for w in ("phirni", "firni")):
        return "phirni"
    if ak in ("sooji/rava halwa", "kesari/sheera") or (
        grp == "halwa"
        and re.search(r"\b(?:sooji|suji|rava|semolina|sheera|kesari|mohan bhog)\b", d)
    ):
        if not any(
            w in d for w in ("burfi", "barfi", "laddu", "ladoo", "gujiya", "pitha", "phirni")
        ):
            return "sooji halwa"
    return None


def _explode_recipes_all(ra_df: pd.DataFrame, seen_urls: set[str]) -> pd.DataFrame:
    """Explode pipe-joined recipes_all.csv rows into per-ingredient rows, deduplicating by URL."""
    rows: list[dict[str, object]] = []
    for _, r in ra_df.iterrows():
        url = str(r.get("url", "")).strip().lower()
        if url and url in seen_urls:
            continue
        if url:
            seen_urls.add(url)

        rid = str(r["dedup_id"])
        dish_name = str(r.get("dish_name", "")).strip()
        joined = str(r.get("ingredients_raw_joined", ""))
        if not joined or joined.lower() == "nan":
            continue
        for part in joined.split("|"):
            line = part.strip()
            if line:
                rows.append(
                    {
                        "recipe_id": rid,
                        "dish": dish_name,
                        "dish_group": "",
                        "ak_bucket": "",
                        "ingredient_line": line,
                    }
                )
    return pd.DataFrame(rows)


def load_combined_raw(raw_dir: Path = DEFAULT_RAW_DIR) -> pd.DataFrame:
    """Load and deduplicate all raw recipe CSVs in data/raw/.

    Combines gajar_halwa_plus_other_sweets.csv (which contains all 24 recipes from
    gajar_halwa_starter_raw.csv), archanas_kitchen_sweets_over5_by_dish.csv, and
    recipes_all.csv, deduplicating across recipe_id and normalized URL.
    """
    plus_path = raw_dir / "gajar_halwa_plus_other_sweets.csv"
    ak_path = raw_dir / "archanas_kitchen_sweets_over5_by_dish.csv"
    starter_path = raw_dir / "gajar_halwa_starter_raw.csv"
    all_path = raw_dir / "recipes_all.csv"

    frames: list[pd.DataFrame] = []
    ak_buckets: dict[str, str] = {}
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()

    if ak_path.exists():
        ak_df = pd.read_csv(ak_path)
        for _, r in ak_df[["recipe_id", "dish"]].drop_duplicates().iterrows():
            ak_buckets[str(r["recipe_id"])] = str(r["dish"])

    if plus_path.exists():
        pl_raw = pd.read_csv(plus_path)
        pl_df = pl_raw[["recipe_id", "dish", "dish_group", "ingredient_line"]].copy()
        pl_df["ak_bucket"] = pl_df["recipe_id"].astype(str).map(lambda rid: ak_buckets.get(rid, ""))
        seen_ids.update(pl_df["recipe_id"].astype(str))
        seen_urls.update(pl_raw["url"].dropna().astype(str).str.strip().str.lower())
        frames.append(pl_df)
    elif starter_path.exists():
        st_df = pd.read_csv(starter_path)
        st_norm = pd.DataFrame(
            {
                "recipe_id": st_df["recipe_id"],
                "dish": "Gajar ka halwa (" + st_df["variant"].astype(str) + ")",
                "dish_group": "gajar halwa",
                "ak_bucket": "",
                "ingredient_line": st_df["ingredient_line"],
            }
        )
        seen_ids.update(st_norm["recipe_id"].astype(str))
        seen_urls.update(st_df["url"].dropna().astype(str).str.strip().str.lower())
        frames.append(st_norm)

    if ak_path.exists():
        ak_df = pd.read_csv(ak_path)
        ak_new = ak_df[~ak_df["recipe_id"].astype(str).isin(seen_ids)].copy()
        if not ak_new.empty:
            seen_ids.update(ak_new["recipe_id"].astype(str))
            seen_urls.update(ak_new["url"].dropna().astype(str).str.strip().str.lower())
            ak_norm = pd.DataFrame(
                {
                    "recipe_id": ak_new["recipe_id"],
                    "dish": ak_new["recipe_name"],
                    "dish_group": "",
                    "ak_bucket": ak_new["dish"],
                    "ingredient_line": ak_new["ingredient_line"],
                }
            )
            frames.append(ak_norm)

    if all_path.exists():
        ra_df = pd.read_csv(all_path)
        ra_norm = _explode_recipes_all(ra_df, seen_urls=seen_urls)
        if not ra_norm.empty:
            frames.append(ra_norm)

    if not frames:
        raise FileNotFoundError(f"No raw recipe CSVs found in {raw_dir}")
    return pd.concat(frames, ignore_index=True)


def _extract_candidate_name(remainder: str) -> str:
    """Clean prep annotations from the ingredient remainder text."""
    text = remainder.strip()
    text = re.sub(r"^(?:of\s+)+", "", text, flags=re.IGNORECASE)
    prev = None
    while prev != text:
        prev = text
        text = _TRAILING_PREP_RE.sub("", text).strip()
    text = re.sub(r"\s+", " ", text).strip(" ,.-/")
    return text.lower()


def _lookup_with_adjectives(text: str, alias_map: dict[str, str]) -> Optional[str]:
    cleaned = text.strip(" ,.-/").lower()
    if not cleaned:
        return None
    if cleaned in alias_map:
        return alias_map[cleaned]
    tokens = cleaned.split()
    while tokens and tokens[0] in _LEADING_ADJECTIVES:
        tokens = tokens[1:]
        sub = " ".join(tokens)
        if sub in alias_map:
            return alias_map[sub]
    return None


def resolve_ingredient(remainder: str, alias_map: dict[str, str]) -> Optional[str]:
    """Map ingredient text remainder to a canonical name via alias_map."""
    candidate = _extract_candidate_name(remainder)
    if not candidate:
        return None
    hit = _lookup_with_adjectives(candidate, alias_map)
    if hit:
        return hit

    no_paren = re.sub(r"\s*\([^)]*\)", "", candidate).strip(" ,.-/")
    hit = _lookup_with_adjectives(no_paren, alias_map)
    if hit:
        return hit

    if "/" in no_paren:
        for seg in no_paren.split("/"):
            hit = _lookup_with_adjectives(seg, alias_map)
            if hit:
                return hit

    for paren_inner in re.findall(r"\(([^)]*)\)", candidate):
        hit = _lookup_with_adjectives(paren_inner, alias_map)
        if hit:
            return hit

    return None


def clean_recipes(
    raw_df: pd.DataFrame,
    alias_map: dict[str, str],
    filter_target_dishes: bool = True,
) -> tuple[pd.DataFrame, CleaningReport]:
    """Parse ingredient lines, map canonical names, and convert quantities to grams."""
    report = CleaningReport()
    records: list[dict[str, object]] = []
    excluded_savory_ids: set[str] = set()

    for _, row in raw_df.iterrows():
        dish_group = str(row.get("dish_group", ""))
        dish_raw = str(row.get("dish", ""))
        ak_bucket = str(row.get("ak_bucket", ""))

        if _SAVORY_EXCLUSION_RE.search(dish_raw):
            excluded_savory_ids.add(str(row["recipe_id"]))
            continue

        if filter_target_dishes:
            canonical_dish = map_canonical_dish(dish_raw, dish_group, ak_bucket)
            if canonical_dish is None:
                continue
        else:
            canonical_dish = dish_raw.strip().lower() or dish_group.strip().lower()

        report.rows_read += 1
        line = str(row.get("ingredient_line", "")).strip()
        if not line or line.lower() == "nan":
            report.record_drop("empty_line")
            continue

        parsed = parse_quantity_and_unit(line)
        if parsed is None:
            report.record_drop("no_numeric_quantity")
            continue

        canonical_ing = resolve_ingredient(parsed.remainder, alias_map)
        if canonical_ing is None:
            report.record_drop("unmapped_ingredient")
            continue

        grams, drop_reason = convert_to_grams(
            parsed.quantity, parsed.unit, canonical_ing
        )
        if grams is None:
            report.record_drop(drop_reason or "conversion_failed")
            continue

        report.rows_kept += 1
        records.append(
            {
                "recipe_id": row["recipe_id"],
                "dish": canonical_dish,
                "dish_raw": dish_raw,
                "ingredient": canonical_ing,
                "quantity_g": grams,
                "parsed_qty": round(parsed.quantity, 4),
                "parsed_unit": parsed.unit,
                "ingredient_line": line,
            }
        )

    report.savory_recipes_excluded = len(excluded_savory_ids)
    logger.info(
        "Cleaned recipes: read=%d kept=%d dropped=%d (%.1f%%) savory_excluded=%d reasons=%s",
        report.rows_read,
        report.rows_kept,
        report.rows_dropped,
        report.drop_rate * 100.0,
        report.savory_recipes_excluded,
        report.dropped_by_reason,
    )
    cleaned_df = pd.DataFrame(records)
    return cleaned_df, report


def run_cleaning(
    raw_path: Path | None = None,
    aliases_path: Path = DEFAULT_ALIASES_PATH,
    raw_dir: Path = DEFAULT_RAW_DIR,
) -> tuple[pd.DataFrame, CleaningReport]:
    """Load raw CSV(s) and aliases CSV from disk and return cleaned DataFrame + report."""
    raw_df = pd.read_csv(raw_path) if raw_path is not None else load_combined_raw(raw_dir)
    alias_map = load_alias_map(aliases_path)
    return clean_recipes(raw_df, alias_map, filter_target_dishes=True)
