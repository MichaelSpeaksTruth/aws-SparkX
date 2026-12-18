
# Andaaz Se — Data Pipeline, Contracts & Team Hand-Off

## 1. Raw Dataset Overview (`data/raw/`)

All statistics come strictly from the 3 raw CSVs in `data/raw/` (deduplicated by `recipe_id` = **361 unique recipes total**, zero fabricated data):

- `data/raw/gajar_halwa_plus_other_sweets.csv`: **2,601 rows**, **310 unique recipes** across 6 `dish_group`s.
- `data/raw/gajar_halwa_starter_raw.csv`: **144 rows**, **24 recipes** (`R01`–`R24`, identical to the `gajar halwa` subset above).
- `data/raw/archanas_kitchen_sweets_over5_by_dish.csv`: **1,549 rows**, **172 unique recipes** across 14 dish buckets (`121` overlap with above, adding **51 new recipes**).

### Target Sweet Dishes Selected (95 Sweet Recipes, 737 Ingredient Lines)
After excluding **22 savory false-positive recipes** (e.g. `Goan Kaju Curry`, `Kaju Karela`, `Boondi Sabzi`, `Ram Ladoo`, `Kesari Pittal`, `Garlic Kheer`), we kept **5 sweet dishes** with clear single-ingredient anchors:
1. **`gajar ka halwa`** (Primary, anchor `gajar`): **24 recipes** (**24/24** anchored)
2. **`kheer`** (anchor `doodh`): **31 recipes** (**27/31** anchored)
3. **`payasam`** (anchor `doodh`): **17 recipes** (**10/17** milk-anchored; others use coconut milk)
4. **`phirni`** (anchor `doodh`): **9 recipes** (**9/9** anchored)
5. **`sooji halwa`** (anchor `sooji`): **14 recipes** (**10/14** anchored)

---

## 2. What Has Been Performed (Phases 1–2)

### Phase 1 — Ingredient Mapping & Unit Normalisation (`src/units.py`, `src/clean.py`, `data/ingredient_aliases.csv`)
1. **Multi-CSV deduplication & savory filtering** (`load_combined_raw`, `_SAVORY_EXCLUSION_RE`).
2. **Canonical ingredient mapping** via `data/ingredient_aliases.csv` (`128` aliases across `22` canonical keys).
3. **Quantity & unit parsing** (`src/units.py`): unicode/mixed fractions, ranges (midpoint), compound `+` additions, explicit slash/parenthetical gram weights, and piece counts converted via `DENSITY_TABLE` (`doodh` at `1.0 g/ml`).
4. **Strict no-guessing drop policy**:
   - **All 5 target sweet dishes:** `737` read → **`529` kept** → **`208` dropped (`28.2%` drop rate)**: `unmapped_ingredient: 134`, `no_numeric_quantity: 48`, `unknown_density:kesar: 15`, `unsupported_unit:pinch: 4`, `unsupported_unit:handful: 3`, `unsupported_unit:inch: 2`, `unknown_piece_weight:nariyal: 1`, `unsupported_unit:strands: 1`.
   - **Savory false-positive recipes excluded:** `22`.

### Phase 2 — Per-1-kg Statistics & Vague-Word Lookup (`src/stats.py`, `src/vague_words.py`)
1. Summed duplicate ingredient lines per recipe.
2. Applied **minimum anchor sanity thresholds** (`gajar >= 100 g`, `doodh >= 200 g`, `sooji >= 20 g`) so tiny secondary uses (e.g., `30 g` milk used to soak saffron) cannot blow up per-kg ratios `33×`.
3. Scaled every non-anchor ingredient to **grams per 1 kg of anchor** (`quantity_g * 1000 / anchor_g`).
4. Removed **29** extreme values via the **1.5 × IQR** rule (flagged in `out/data_quality_report.md`, never silently altered).
5. Kept dish-ingredient pairs with `n_recipes >= 5` after outlier removal.

---

## 3. Output Files & Results (`out/`, `data/`)

| File | Description | Rows |
|---|---|---:|
| `out/dish_ingredient_stats.csv` | Per-1-kg `p25`, `median`, `p75`, and `n_recipes` across **5 dishes** | 28 |
| `out/vague_word_lookup.csv` | Hinglish vague-word to percentile/fixed/texture rules | 9 |
| `out/data_quality_report.md` | Drop breakdown, anchor coverage, plausibility audit, and 29 flagged outliers | — |
| `out/andaaz_se_data_pipeline_report.md` | Full PDF-ready theory + methodology + results document | — |
| `data/ingredient_aliases.csv` | Shared canonical ingredient key dictionary (`22` canonical keys) | 128 |

### `gajar ka halwa` Plausibility Check (per 1 kg `gajar`)
| Ingredient | p25 (g) | Median (g) | p75 (g) | n_recipes | Expected Range Check |
|---|---:|---:|---:|---:|---|
| `ghee` | 40.95 | 60.19 | 89.78 | 19 | **OK** (60–130 g) |
| `cheeni` | 149.99 | 210.23 | 299.99 | 20 | **OK** (150–300 g) |
| `doodh` | 900.00 | 1058.22 | 1455.29 | 19 | **FLAGGED** (500–1000 g; milk-only recipes reduce 1–2 L milk without `khoya`) |

### Coverage Across All 5 Dishes in `out/dish_ingredient_stats.csv` (28 Rows)
- **`gajar ka halwa` (6):** `cheeni`, `doodh`, `elaichi`, `ghee`, `kaju`, `kishmish`
- **`kheer` (8):** `badam`, `cheeni`, `elaichi`, `ghee`, `gud`, `kaju`, `kishmish`, `pista`
- **`payasam` (3):** `elaichi`, `ghee`, `kaju`
- **`phirni` (5):** `badam`, `chawal` (`46.20 g/kg`), `cheeni`, `elaichi`, `pista`
- **`sooji halwa` (6):** `cheeni`, `doodh`, `elaichi`, `ghee`, `kaju`, `kishmish`

*(Note on `sooji halwa`: `1 cup sooji` = `160 g`, whereas `1 cup sugar` = `200 g` and `1 cup milk` = `240 g`, so a `1:1` cup sheera recipe mathematically equals `1,250 g` sugar and `1,500 g` milk per `1 kg` sooji; `elaichi` and `doodh` still have zero IQR spread due to identical cup ratios across 5–7 recipes.)*

### How to Reproduce Locally
```bash
python -m src.stats
python -m pytest -v
```

---

## 4. Team Contracts & Action Items

- **S. Roy (AWS Infra / DynamoDB / API Gateway):**
  - Load `out/dish_ingredient_stats.csv` into `DishIngredientStats` (**PK:** `dish`, **SK:** `ingredient`; `unit = "g"`). Supported dishes: `"gajar ka halwa"`, `"kheer"`, `"payasam"`, `"phirni"`, `"sooji halwa"`.
  - Load `out/vague_word_lookup.csv` into `VagueWordLookup` (**PK:** `vague_word`).
- **Manish (NLP / Transcribe / Strands Agents):**
  - Emit exact canonical keys from `data/ingredient_aliases.csv` (`gajar`, `ghee`, `cheeni`, `doodh`, `khoya`, `elaichi`, `kaju`, `badam`, `kishmish`, `chawal`, `sooji`, etc.) and exact dish names above.
  - Emit Contract C (`items[]` with `vague_word`, `category`, `t_start`, `t_end`) to Imputation Lambda and Contract E (`video_s3_uri`, `items[]`) to Frame Sampler Lambda.
- **Anurag (Next.js / Amplify UI):**
  - Render `low_g`–`high_g`, `best_g`, `confidence`, `visual_cue` (nullable), highlight `flag_for_review: true` items, and wire calibration to `POST /calibrate`.
