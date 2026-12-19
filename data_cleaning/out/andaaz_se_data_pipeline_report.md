# Andaaz Se — Data Pipeline Theory, Methodology, Results & Team Contracts

**Project:** Andaaz Se (*From Dadi's "thoda sa" to a recipe anyone can follow*)  
**Event:** WeMakeDevs x AWS Winter Hacks 2026 (Dec 17–20, 2026)  
**Scope Covered:** Phases 0–2 (Updated across all 3 CSVs in `data/raw/`)

---

## 1. Core Theory: How We Turn Vague Words into Real Quantities

### 1.1 The Problem
In spoken Hinglish cooking commentary (*"1 kg gajar mein thoda sa ghee daalo, andaaz se cheeni, chutki bhar elaichi"*), quantities are **relative** and **unmeasured**:
- **"thoda sa" is not a fixed number**: "thoda sa ghee" is very different from "thoda sa doodh" or "thoda sa elaichi".
- **Batch size changes everything**: "andaaz se cheeni" for `500 g` carrots is half as much as for `1 kg` carrots.
- **Some phrases aren't quantities at all**: *"chutki bhar"* is a fixed pinch of spice, while *"barik sa"* or *"gul jaaye"* describe texture/doneness, not weight.

### 1.2 The Four-Part Mathematical Idea
1. **Common Unit Normalisation (Grams)**:
   Written recipes use mixed units (`cups`, `tbsp`, `tsp`, `lb`, `oz`, `ml`, `l`, `pieces`). Converting every line into **grams** via explicit culinary densities makes all recipes directly comparable.
2. **Anchor-Weight Scaling (Per 1 kg Normalization)**:
   Every dish has a primary base ingredient called the **anchor**:
   - `gajar ka halwa` → **`gajar`** (grated carrots)
   - `kheer`, `payasam`, `phirni` → **`doodh`** (milk)
   - `sooji halwa` → **`sooji`** (semolina/rava)

   We divide every other ingredient's weight by that recipe's anchor weight and express it **per 1 kg (1,000 g) of anchor**:
   $$\text{amount\_per\_kg} = \text{ingredient\_g} \times \frac{1000}{\text{anchor\_g}}$$
   At inference time, we scale by $\frac{\text{detected\_anchor\_g}}{1000}$. To prevent tiny secondary uses (e.g., `30 g` milk used to soak saffron) from blowing up ratios $33\times$, we enforce minimum anchor thresholds (`gajar >= 100 g`, `doodh >= 200 g`, `sooji >= 20 g`).
3. **Robust Distribution via IQR Outlier Filtering & Percentiles**:
   We remove extreme points outside Tukey's $1.5 \times \text{IQR}$ fences:
   $$[Q_1 - 1.5 \cdot (Q_3 - Q_1),\;\; Q_3 + 1.5 \cdot (Q_3 - Q_1)]$$
   and store the **25th percentile ($p_{25}$)**, **median ($p_{50}$)**, and **75th percentile ($p_{75}$)** alongside `n_recipes` (keeping $n \ge 5$).
4. **Mapping Vague Words onto the Percentile Spectrum**:
   - `thoda sa` / `zara sa` → $p_{25}$ (`0.25`)
   - `andaaz se` / `theek-thaak` → median (`0.50`)
   - `bahut sara` / `khub` → $p_{75}$ (`0.75`)
   - `chutki bhar` → fixed `0.5 g`
   - `barik sa`, `gul jaaye` → texture cue (no quantity)

---

## 2. Raw Dataset Inventory (`data/raw/`)

All numbers are derived strictly from the 3 CSVs in `data/raw/` (deduplicated by `recipe_id` = **361 unique recipes total**, zero fabricated data):

| File | Rows | Unique Recipes | Notes |
|---|---:|---:|---|
| `data/raw/gajar_halwa_plus_other_sweets.csv` | 2,601 | 310 | 6 `dish_group`s |
| `data/raw/gajar_halwa_starter_raw.csv` | 144 | 24 | `R01`–`R24` (`gajar halwa` subset; identical to above) |
| `data/raw/archanas_kitchen_sweets_over5_by_dish.csv` | 1,549 | 172 | 14 buckets (`121` overlap; adds `51` new recipes) |

- **Savory false positives excluded (`22` recipes):** Keyword-matched dishes like `Goan Kaju Curry`, `Kaju Karela`, `Boondi Sabzi`, `Ram Ladoo`, `Kesari Pittal`, `Garlic Kheer`, `Katachi Amti`, `Dahi Gujiya`, and `Rajasthani Bajre Khatti Rabri` are automatically filtered out.
- **Target sweet dishes kept (`95` sweet recipes, `737` ingredient lines):** `gajar ka halwa` (24), `kheer` (31), `payasam` (17), `phirni` (9), `sooji halwa` (14).

---

## 3. Data Cleaning & Unit Normalisation (`src/units.py`, `src/clean.py`)

### 3.1 Kitchen Volume Standards & Documented `DENSITY_TABLE`
- `1 cup = 240 ml` | `1 tbsp = 15 ml` | `1 tsp = 5 ml` | `1 l = 1000 ml` | `1 oz = 28.3495 g` | `1 lb = 453.592 g`.
- Key densities (`g/ml`): `ghee: 0.91`, `butter: 0.95`, `cheeni: 0.8333`, `gajar: 0.52` (`80 g/piece`), `khoya: 0.85`, `doodh: 1.0`, `cream: 1.0`, `kaju: 0.58` (`1.5 g/piece`), `badam: 0.60` (`1.2 g/piece`), `kishmish: 0.625` (`0.5 g/piece`), `elaichi: 0.42` (`0.2 g/pod`), `laung: 0.44` (`0.1 g/clove`), `sooji: 0.6667`, `chawal: 0.77`, `paani: 1.0`, `pista: 0.52` (`0.7 g/piece`), `condensed_milk: 1.275`, `milk_powder: 0.50`, `gud: 0.75`, `nariyal: 0.354`.

### 3.2 Cleaning Drop Summary (`737` read → `529` kept → `208` dropped, `28.2%`)
| Drop Reason | Count |
|---|---:|
| `unmapped_ingredient` | 134 |
| `no_numeric_quantity` | 48 |
| `unknown_density:kesar` | 15 |
| `unsupported_unit:pinch` | 4 |
| `unsupported_unit:handful` | 3 |
| `unsupported_unit:inch` | 2 |
| `unknown_piece_weight:nariyal` | 1 |
| `unsupported_unit:strands` | 1 |

---

## 4. Statistical Results (`out/dish_ingredient_stats.csv` — 28 Rows Across 5 Dishes)

### 4.1 Anchor Coverage
| Dish | Anchor | Min Anchor (g) | Total Sweet Recipes | Valid Anchored | Skipped |
|---|---|---:|---:|---:|---:|
| `gajar ka halwa` | `gajar` | 100 | 24 | **24** | 0 |
| `kheer` | `doodh` | 200 | 31 | **27** | 4 |
| `payasam` | `doodh` | 200 | 17 | **10** | 7 |
| `phirni` | `doodh` | 200 | 9 | **9** | 0 |
| `sooji halwa` | `sooji` | 20 | 14 | **10** | 4 |

### 4.2 Exported Per-1-kg Stats (`unit = "g"`, `n_recipes >= 5`)
| Dish | Ingredient | p25 (g/kg) | Median (g/kg) | p75 (g/kg) | n_recipes |
|---|---|---:|---:|---:|---:|
| `gajar ka halwa` | `cheeni` | 149.99 | 210.23 | 299.99 | 20 |
| `gajar ka halwa` | `doodh` | 900.00 | 1058.22 | 1455.29 | 19 |
| `gajar ka halwa` | `elaichi` | 1.55 | 2.10 | 2.26 | 14 |
| `gajar ka halwa` | `ghee` | 40.95 | 60.19 | 89.78 | 19 |
| `gajar ka halwa` | `kaju` | 17.40 | 17.40 | 27.55 | 6 |
| `gajar ka halwa` | `kishmish` | 18.75 | 26.04 | 36.46 | 6 |
| `kheer` | `badam` | 8.74 | 9.00 | 10.71 | 9 |
| `kheer` | `cheeni` | 62.50 | 138.88 | 188.88 | 16 |
| `kheer` | `elaichi` | 0.89 | 1.19 | 2.17 | 22 |
| `kheer` | `ghee` | 9.29 | 12.64 | 27.30 | 11 |
| `kheer` | `gud` | 90.00 | 93.75 | 200.00 | 5 |
| `kheer` | `kaju` | 8.70 | 15.00 | 18.12 | 9 |
| `kheer` | `kishmish` | 9.01 | 18.20 | 46.88 | 7 |
| `kheer` | `pista` | 2.80 | 6.39 | 7.88 | 8 |
| `payasam` | `elaichi` | 0.73 | 1.07 | 1.41 | 10 |
| `payasam` | `ghee` | 5.13 | 31.60 | 56.88 | 6 |
| `payasam` | `kaju` | 15.68 | 20.45 | 23.93 | 6 |
| `phirni` | `badam` | 13.50 | 21.00 | 25.29 | 6 |
| `phirni` | `chawal` | 46.20 | 46.20 | 61.05 | 6 |
| `phirni` | `cheeni` | 44.01 | 100.00 | 143.74 | 8 |
| `phirni` | `elaichi` | 1.00 | 1.85 | 2.33 | 8 |
| `phirni` | `pista` | 7.80 | 10.83 | 15.60 | 5 |
| `sooji halwa` | `cheeni` | 859.30 | 1249.89 | 1249.89 | 8 |
| `sooji halwa` | `doodh` | 1499.93 | 1499.93 | 1499.93 | 5 |
| `sooji halwa` | `elaichi` | 13.12 | 13.12 | 13.12 | 7 |
| `sooji halwa` | `ghee` | 511.85 | 597.16 | 703.79 | 8 |
| `sooji halwa` | `kaju` | 93.75 | 93.75 | 104.99 | 6 |
| `sooji halwa` | `kishmish` | 31.25 | 37.50 | 98.82 | 6 |

### 4.3 `out/vague_word_lookup.csv` (9 Rows)
| vague_word | category | percentile_position | fixed_amount | fixed_unit |
|---|---|---:|---:|---|
| `thoda sa` | `range` | 0.25 | — | — |
| `zara sa` | `range` | 0.25 | — | — |
| `andaaz se` | `range` | 0.50 | — | — |
| `theek-thaak` | `range` | 0.50 | — | — |
| `bahut sara` | `range` | 0.75 | — | — |
| `khub` | `range` | 0.75 | — | — |
| `chutki bhar` | `fixed` | — | 0.5 | `g` |
| `barik sa` | `texture` | — | — | — |
| `gul jaaye` | `texture` | — | — | — |

---

## 5. Teammate Integration Contracts

- **S. Roy:** Load `out/dish_ingredient_stats.csv` (`PK: dish`, `SK: ingredient`) into `DishIngredientStats` and `out/vague_word_lookup.csv` (`PK: vague_word`) into `VagueWordLookup`.
- **Manish:** Output exact canonical keys from `data/ingredient_aliases.csv`, exact dish names (`gajar ka halwa`, `kheer`, `payasam`, `phirni`, `sooji halwa`), and exact `vague_word` / `category` keys from `out/vague_word_lookup.csv`.
- **Anurag:** Display `low_g`–`high_g`, `best_g`, `confidence`, `visual_cue`, highlight `flag_for_review: true` items, and wire calibration to `POST /calibrate`.
