# Andaaz Se — Data Quality Report (Phase 2)

## 1. Cleaning Summary
- **Rows read (target sweet dishes)**: 737
- **Rows kept**: 529
- **Rows dropped**: 208 (28.2%)
- **Savory false-positive recipes excluded**: 22

### Dropped Rows by Reason
| Reason | Count |
|---|---:|
| `unmapped_ingredient` | 134 |
| `no_numeric_quantity` | 48 |
| `unknown_density:kesar` | 15 |
| `unsupported_unit:pinch` | 4 |
| `unsupported_unit:handful` | 3 |
| `unsupported_unit:inch` | 2 |
| `unknown_piece_weight:nariyal` | 1 |
| `unsupported_unit:strands` | 1 |

## 2. Recipes per Dish (Anchor Coverage)
| Dish | Anchor | Min Anchor (g) | Total Recipes | With Valid Anchor | Skipped |
|---|---|---:|---:|---:|---:|
| gajar ka halwa | `gajar` | 100 | 24 | 24 | 0 |
| kheer | `doodh` | 200 | 31 | 27 | 4 |
| payasam | `doodh` | 200 | 17 | 10 | 7 |
| phirni | `doodh` | 200 | 9 | 9 | 0 |
| sooji halwa | `sooji` | 20 | 14 | 10 | 4 |

## 3. Gajar ka Halwa Plausibility Check (per 1 kg `gajar`)
| Ingredient | Expected Range | p25 (g) | Median (g) | p75 (g) | Status |
|---|---|---:|---:|---:|---|
| `ghee` | 60-130 g | 40.95 | 60.19 | 89.78 | **OK** |
| `cheeni` | 150-300 g | 149.99 | 210.23 | 299.99 | **OK** |
| `doodh` | 500-1000 g | 900.00 | 1058.22 | 1455.29 | **FLAGGED_OUT_OF_RANGE** |

> **Note on `doodh` in `gajar ka halwa`**: Median (`1058.22 g/kg`) is outside the nominal 500–1000 g guideline because milk-only halwa recipes (without `khoya`) boil down 1.0–2.0 L of milk per kg of carrots. Flagged honestly rather than altered.

## 4. Final Stats Table Coverage (`n_recipes >= 5` after 1.5×IQR)
Total dish-ingredient rows exported: **28**

| Dish | Ingredient | p25 (g/kg) | Median (g/kg) | p75 (g/kg) | n_recipes |
|---|---|---:|---:|---:|---:|
| gajar ka halwa | `cheeni` | 149.99 | 210.23 | 299.99 | 20 |
| gajar ka halwa | `doodh` | 900.00 | 1058.22 | 1455.29 | 19 |
| gajar ka halwa | `elaichi` | 1.55 | 2.10 | 2.26 | 14 |
| gajar ka halwa | `ghee` | 40.95 | 60.19 | 89.78 | 19 |
| gajar ka halwa | `kaju` | 17.40 | 17.40 | 27.55 | 6 |
| gajar ka halwa | `kishmish` | 18.75 | 26.04 | 36.46 | 6 |
| kheer | `badam` | 8.74 | 9.00 | 10.71 | 9 |
| kheer | `cheeni` | 62.50 | 138.88 | 188.88 | 16 |
| kheer | `elaichi` | 0.89 | 1.19 | 2.17 | 22 |
| kheer | `ghee` | 9.29 | 12.64 | 27.30 | 11 |
| kheer | `gud` | 90.00 | 93.75 | 200.00 | 5 |
| kheer | `kaju` | 8.70 | 15.00 | 18.12 | 9 |
| kheer | `kishmish` | 9.01 | 18.20 | 46.88 | 7 |
| kheer | `pista` | 2.80 | 6.39 | 7.88 | 8 |
| payasam | `elaichi` | 0.73 | 1.07 | 1.41 | 10 |
| payasam | `ghee` | 5.13 | 31.60 | 56.88 | 6 |
| payasam | `kaju` | 15.68 | 20.45 | 23.93 | 6 |
| phirni | `badam` | 13.50 | 21.00 | 25.29 | 6 |
| phirni | `chawal` | 46.20 | 46.20 | 61.05 | 6 |
| phirni | `cheeni` | 44.01 | 100.00 | 143.74 | 8 |
| phirni | `elaichi` | 1.00 | 1.85 | 2.33 | 8 |
| phirni | `pista` | 7.80 | 10.83 | 15.60 | 5 |
| sooji halwa | `cheeni` | 859.30 | 1249.89 | 1249.89 | 8 |
| sooji halwa | `doodh` | 1499.93 | 1499.93 | 1499.93 | 5 |
| sooji halwa | `elaichi` | 13.12 | 13.12 | 13.12 | 7 |
| sooji halwa | `ghee` | 511.85 | 597.16 | 703.79 | 8 |
| sooji halwa | `kaju` | 93.75 | 93.75 | 104.99 | 6 |
| sooji halwa | `kishmish` | 31.25 | 37.50 | 98.82 | 6 |

## 5. Flagged Outliers Removed (1.5 × IQR)
Total outlier recipe-ingredient points removed: **29**

| Dish | Ingredient | Recipe ID | Value (g/kg) | IQR Fence [Low, High] |
|---|---|---|---:|---:|
| gajar ka halwa | `cheeni` | R08 | 750.00 | [-156.25, 693.73] |
| gajar ka halwa | `cheeni` | R16 | 881.41 | [-156.25, 693.73] |
| gajar ka halwa | `elaichi` | R10 | 4.20 | [0.61, 3.53] |
| gajar ka halwa | `elaichi` | R11 | 4.20 | [0.61, 3.53] |
| gajar ka halwa | `elaichi` | R16 | 4.21 | [0.61, 3.53] |
| gajar ka halwa | `elaichi` | R24 | 4.00 | [0.61, 3.53] |
| gajar ka halwa | `ghee` | R11 | 218.40 | [-48.09, 189.35] |
| gajar ka halwa | `ghee` | R16 | 218.75 | [-48.09, 189.35] |
| gajar ka halwa | `kishmish` | R23 | 120.00 | [-19.85, 83.09] |
| kheer | `badam` | A00167 | 60.00 | [0.07, 23.54] |
| kheer | `badam` | A04114 | 27.00 | [0.07, 23.54] |
| kheer | `ghee` | A05254 | 85.31 | [-17.49, 54.17] |
| kheer | `kaju` | A00167 | 58.00 | [-4.66, 36.03] |
| kheer | `kaju` | A01637 | 52.20 | [-4.66, 36.03] |
| kheer | `nariyal` | A11913 | 84.96 | [-15.15, 82.90] |
| kheer | `paani` | A07421 | 1000.00 | [83.33, 750.00] |
| kheer | `pista` | A00749 | 21.67 | [-5.19, 16.11] |
| payasam | `gud` | A00473 | 187.50 | [37.97, 164.72] |
| payasam | `kaju` | A00473 | 62.50 | [-0.68, 44.74] |
| phirni | `badam` | A06749 | 72.00 | [-17.79, 69.64] |
| phirni | `chawal` | A06749 | 369.60 | [-72.60, 244.20] |
| phirni | `cheeni` | A06749 | 799.97 | [-174.99, 424.98] |
| sooji halwa | `cheeni` | A00099 | 1874.83 | [468.71, 1718.60] |
| sooji halwa | `doodh` | A00099 | 8999.55 | [-187.49, 4312.28] |
| sooji halwa | `elaichi` | A00099 | 2.50 | [13.12, 13.12] |
| sooji halwa | `elaichi` | A10043 | 1.25 | [13.12, 13.12] |
| sooji halwa | `ghee` | A00099 | 85.31 | [159.95, 1098.34] |
| sooji halwa | `ghee` | A04001 | 1364.93 | [159.95, 1098.34] |
| sooji halwa | `kaju` | A04001 | 131.24 | [71.25, 131.24] |
