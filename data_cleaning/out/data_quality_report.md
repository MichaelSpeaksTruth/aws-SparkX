# Andaaz Se — Data Quality Report (Phase 2)

## 1. Cleaning Summary
- **Rows read (target sweet dishes)**: 18090
- **Rows kept**: 8341
- **Rows dropped**: 9749 (53.9%)
- **Savory false-positive recipes excluded**: 22

### Dropped Rows by Reason
| Reason | Count |
|---|---:|
| `unmapped_ingredient` | 6407 |
| `no_numeric_quantity` | 2547 |
| `unsupported_unit:katori` | 345 |
| `unknown_density:kesar` | 175 |
| `unsupported_unit:pinch` | 76 |
| `unknown_piece_weight:cheeni` | 54 |
| `unknown_piece_weight:ghee` | 46 |
| `unsupported_unit:strands` | 23 |
| `unknown_piece_weight:doodh` | 15 |
| `unsupported_unit:bowl` | 9 |
| `unknown_piece_weight:nariyal` | 6 |
| `unknown_density:dalchini` | 5 |
| `unknown_piece_weight:besan` | 5 |
| `unknown_piece_weight:paani` | 5 |
| `unknown_piece_weight:milk_powder` | 4 |
| `unknown_piece_weight:gud` | 3 |
| `unsupported_unit:handful` | 3 |
| `unsupported_unit:inch` | 3 |
| `unknown_piece_weight:condensed_milk` | 2 |
| `unknown_piece_weight:khoya` | 2 |
| `unknown_piece_weight:maida` | 2 |
| `unknown_piece_weight:moong_dal` | 2 |
| `unknown_piece_weight:sooji` | 2 |
| `unsupported_unit:can` | 2 |
| `unsupported_unit:pinches` | 2 |
| `unknown_piece_weight:atta` | 1 |
| `unknown_piece_weight:cream` | 1 |
| `unknown_piece_weight:paneer` | 1 |
| `unsupported_unit:tin` | 1 |

## 2. Recipes per Dish (Anchor Coverage)
| Dish | Anchor | Min Anchor (g) | Total Recipes | With Valid Anchor | Skipped |
|---|---|---:|---:|---:|---:|
| atta halwa | `atta` | 30 | 58 | 24 | 34 |
| atta pinni | `atta` | 30 | 62 | 39 | 23 |
| badam halwa | `badam` | 30 | 71 | 45 | 26 |
| balushahi | `maida` | 30 | 63 | 51 | 12 |
| basundi | `doodh` | 200 | 80 | 52 | 28 |
| besan laddu | `besan` | 30 | 56 | 42 | 14 |
| chhena poda | `paneer` | 50 | 23 | 6 | 17 |
| gajar ka halwa | `gajar` | 100 | 111 | 91 | 20 |
| ghevar | `maida` | 30 | 68 | 51 | 17 |
| gulab jamun | `khoya` | 50 | 82 | 25 | 57 |
| jalebi | `maida` | 30 | 75 | 48 | 27 |
| kaju katli | `kaju` | 30 | 63 | 47 | 16 |
| kalakand | `doodh` | 200 | 87 | 36 | 51 |
| kheer | `doodh` | 200 | 116 | 80 | 36 |
| lauki ka halwa | `lauki` | 100 | 86 | 66 | 20 |
| mishti doi | `doodh` | 200 | 57 | 41 | 16 |
| moong dal halwa | `moong_dal` | 30 | 72 | 38 | 34 |
| motichoor laddu | `besan` | 30 | 72 | 50 | 22 |
| mysore pak | `besan` | 30 | 59 | 41 | 18 |
| nariyal laddu | `nariyal` | 30 | 43 | 15 | 28 |
| payasam | `doodh` | 200 | 108 | 46 | 62 |
| phirni | `doodh` | 200 | 98 | 68 | 30 |
| rabri | `doodh` | 200 | 81 | 40 | 41 |
| rasgulla | `doodh` | 200 | 80 | 47 | 33 |
| rasmalai | `doodh` | 200 | 81 | 54 | 27 |
| seviyan | `doodh` | 200 | 58 | 35 | 23 |
| shrikhand | `dahi` | 100 | 80 | 36 | 44 |
| sooji halwa | `sooji` | 20 | 96 | 58 | 38 |
| til laddu | `til` | 30 | 40 | 25 | 15 |

## 3. Gajar ka Halwa Plausibility Check (per 1 kg `gajar`)
| Ingredient | Expected Range | p25 (g) | Median (g) | p75 (g) | Status |
|---|---|---:|---:|---:|---|
| `ghee` | 60-130 g | 34.12 | 54.64 | 105.71 | **FLAGGED_OUT_OF_RANGE** |
| `cheeni` | 150-300 g | 149.99 | 200.31 | 254.17 | **OK** |
| `doodh` | 500-1000 g | 480.38 | 960.00 | 1058.22 | **OK** |

## 4. Final Stats Table Coverage (`n_recipes >= 5` after 1.5×IQR)
Total dish-ingredient rows exported: **179**

| Dish | Ingredient | p25 (g/kg) | Median (g/kg) | p75 (g/kg) | n_recipes |
|---|---|---:|---:|---:|---:|
| atta halwa | `cheeni` | 1666.60 | 1666.60 | 1666.60 | 11 |
| atta halwa | `elaichi` | 4.38 | 7.08 | 8.56 | 10 |
| atta halwa | `ghee` | 910.00 | 1175.42 | 1820.00 | 22 |
| atta halwa | `paani` | 3500.00 | 5500.00 | 6500.00 | 12 |
| atta pinni | `badam` | 108.00 | 166.67 | 200.00 | 13 |
| atta pinni | `cheeni` | 500.00 | 750.00 | 1016.65 | 11 |
| atta pinni | `elaichi` | 5.67 | 8.54 | 9.06 | 12 |
| atta pinni | `ghee` | 797.19 | 955.00 | 1000.00 | 18 |
| atta pinni | `kaju` | 100.00 | 150.00 | 200.00 | 13 |
| atta pinni | `khoya` | 500.00 | 600.00 | 850.00 | 9 |
| atta pinni | `kishmish` | 56.25 | 78.12 | 100.00 | 11 |
| badam halwa | `cheeni` | 520.81 | 800.00 | 1000.00 | 31 |
| badam halwa | `doodh` | 990.00 | 1188.24 | 1608.16 | 24 |
| badam halwa | `elaichi` | 3.65 | 5.87 | 7.29 | 14 |
| badam halwa | `ghee` | 177.73 | 502.78 | 758.33 | 34 |
| badam halwa | `paani` | 855.56 | 1105.00 | 1466.91 | 8 |
| balushahi | `cheeni` | 1071.41 | 1333.28 | 1602.50 | 39 |
| balushahi | `dahi` | 102.16 | 245.00 | 402.00 | 20 |
| balushahi | `elaichi` | 1.60 | 2.92 | 4.20 | 20 |
| balushahi | `ghee` | 306.00 | 364.00 | 437.50 | 31 |
| balushahi | `paani` | 608.97 | 875.00 | 961.54 | 23 |
| basundi | `badam` | 8.65 | 10.80 | 12.30 | 16 |
| basundi | `cheeni` | 20.31 | 35.42 | 50.00 | 26 |
| basundi | `elaichi` | 0.55 | 1.05 | 2.10 | 29 |
| basundi | `kaju` | 10.88 | 15.00 | 16.91 | 16 |
| basundi | `milk_powder` | 11.25 | 30.00 | 90.00 | 11 |
| basundi | `pista` | 3.40 | 4.20 | 6.65 | 7 |
| besan laddu | `badam` | 93.75 | 108.00 | 200.00 | 9 |
| besan laddu | `cheeni` | 833.30 | 833.30 | 833.30 | 20 |
| besan laddu | `elaichi` | 4.24 | 5.12 | 6.67 | 18 |
| besan laddu | `ghee` | 455.00 | 500.00 | 800.00 | 29 |
| besan laddu | `kaju` | 106.25 | 140.00 | 186.25 | 6 |
| besan laddu | `sooji` | 49.61 | 1000.05 | 1333.40 | 7 |
| chhena poda | `cheeni` | 193.74 | 399.98 | 467.63 | 6 |
| gajar ka halwa | `badam` | 13.20 | 16.03 | 21.01 | 23 |
| gajar ka halwa | `cheeni` | 149.99 | 200.31 | 254.17 | 52 |
| gajar ka halwa | `condensed_milk` | 191.25 | 235.33 | 306.49 | 8 |
| gajar ka halwa | `cream` | 120.00 | 120.00 | 400.00 | 5 |
| gajar ka halwa | `doodh` | 480.38 | 960.00 | 1058.22 | 47 |
| gajar ka halwa | `elaichi` | 1.05 | 2.00 | 2.10 | 52 |
| gajar ka halwa | `ghee` | 34.12 | 54.64 | 105.71 | 68 |
| gajar ka halwa | `kaju` | 15.00 | 17.40 | 30.00 | 29 |
| gajar ka halwa | `khoya` | 137.50 | 204.33 | 271.22 | 23 |
| gajar ka halwa | `kishmish` | 9.38 | 12.52 | 33.33 | 21 |
| gajar ka halwa | `pista` | 6.50 | 9.35 | 15.60 | 5 |
| ghevar | `besan` | 17.71 | 30.05 | 60.10 | 15 |
| ghevar | `cheeni` | 801.25 | 1001.56 | 1602.50 | 35 |
| ghevar | `doodh` | 480.19 | 680.51 | 2283.65 | 38 |
| ghevar | `elaichi` | 3.70 | 8.41 | 16.83 | 27 |
| ghevar | `ghee` | 145.83 | 240.00 | 437.50 | 41 |
| ghevar | `paani` | 961.54 | 2200.00 | 3201.28 | 32 |
| gulab jamun | `cheeni` | 1199.95 | 1960.71 | 2400.00 | 21 |
| gulab jamun | `elaichi` | 2.96 | 3.71 | 9.01 | 14 |
| gulab jamun | `ghee` | 66.91 | 66.91 | 68.25 | 5 |
| gulab jamun | `kaju` | 34.80 | 85.29 | 85.29 | 5 |
| gulab jamun | `maida` | 100.98 | 117.00 | 152.94 | 15 |
| gulab jamun | `paani` | 1424.63 | 2352.94 | 2941.18 | 16 |
| gulab jamun | `paneer` | 316.25 | 333.33 | 450.00 | 7 |
| jalebi | `cheeni` | 1602.50 | 2136.67 | 3205.00 | 33 |
| jalebi | `dahi` | 81.73 | 429.09 | 980.77 | 20 |
| jalebi | `elaichi` | 4.21 | 8.41 | 10.81 | 19 |
| jalebi | `ghee` | 36.46 | 109.38 | 218.75 | 15 |
| jalebi | `paani` | 1923.08 | 2163.46 | 2403.85 | 18 |
| kaju katli | `cheeni` | 599.99 | 718.36 | 718.36 | 36 |
| kaju katli | `doodh` | 296.34 | 911.03 | 960.00 | 6 |
| kaju katli | `elaichi` | 3.64 | 3.77 | 4.20 | 11 |
| kaju katli | `ghee` | 18.20 | 36.77 | 46.38 | 24 |
| kaju katli | `milk_powder` | 118.32 | 155.00 | 201.64 | 6 |
| kaju katli | `paani` | 400.00 | 431.03 | 431.03 | 17 |
| kalakand | `cheeni` | 50.00 | 80.00 | 100.00 | 17 |
| kalakand | `elaichi` | 0.25 | 0.43 | 0.81 | 16 |
| kalakand | `ghee` | 8.36 | 15.60 | 24.91 | 8 |
| kalakand | `paneer` | 500.00 | 555.56 | 833.33 | 5 |
| kalakand | `pista` | 3.15 | 4.38 | 5.85 | 5 |
| kheer | `badam` | 9.00 | 12.60 | 25.88 | 30 |
| kheer | `butter` | 4.66 | 4.66 | 7.12 | 5 |
| kheer | `chawal` | 28.88 | 49.06 | 57.96 | 10 |
| kheer | `cheeni` | 51.04 | 90.00 | 138.88 | 59 |
| kheer | `condensed_milk` | 88.97 | 131.29 | 278.91 | 8 |
| kheer | `elaichi` | 0.70 | 1.05 | 1.46 | 55 |
| kheer | `ghee` | 8.40 | 13.38 | 27.30 | 36 |
| kheer | `gud` | 67.50 | 90.00 | 92.81 | 6 |
| kheer | `kaju` | 8.70 | 16.50 | 20.83 | 29 |
| kheer | `kishmish` | 9.38 | 13.76 | 18.38 | 18 |
| kheer | `paani` | 166.67 | 333.33 | 500.00 | 9 |
| kheer | `pista` | 3.92 | 7.80 | 14.57 | 14 |
| kheer | `seviyan` | 37.50 | 46.67 | 100.00 | 5 |
| lauki ka halwa | `badam` | 12.82 | 19.12 | 27.00 | 16 |
| lauki ka halwa | `cheeni` | 183.33 | 249.99 | 387.48 | 35 |
| lauki ka halwa | `doodh` | 550.00 | 1000.00 | 1250.00 | 35 |
| lauki ka halwa | `elaichi` | 1.05 | 1.75 | 2.75 | 33 |
| lauki ka halwa | `ghee` | 13.32 | 22.75 | 53.44 | 43 |
| lauki ka halwa | `kaju` | 12.50 | 22.50 | 33.75 | 15 |
| lauki ka halwa | `khoya` | 162.50 | 227.00 | 386.88 | 16 |
| lauki ka halwa | `kishmish` | 17.50 | 28.12 | 31.25 | 6 |
| lauki ka halwa | `milk_powder` | 63.75 | 87.50 | 118.75 | 6 |
| mishti doi | `cheeni` | 36.46 | 100.00 | 187.49 | 26 |
| mishti doi | `dahi` | 12.11 | 19.12 | 21.25 | 20 |
| mishti doi | `elaichi` | 0.40 | 0.50 | 0.53 | 9 |
| mishti doi | `paani` | 6.94 | 20.83 | 80.00 | 5 |
| moong dal halwa | `badam` | 52.50 | 78.00 | 90.00 | 10 |
| moong dal halwa | `cheeni` | 1000.00 | 1000.00 | 1000.00 | 24 |
| moong dal halwa | `doodh` | 1200.05 | 2100.08 | 2400.10 | 16 |
| moong dal halwa | `elaichi` | 5.25 | 5.25 | 9.50 | 22 |
| moong dal halwa | `ghee` | 565.77 | 909.52 | 1092.04 | 34 |
| moong dal halwa | `kaju` | 78.00 | 118.50 | 156.14 | 6 |
| moong dal halwa | `khoya` | 460.00 | 510.02 | 817.51 | 8 |
| moong dal halwa | `paani` | 1425.01 | 2400.10 | 3750.15 | 12 |
| motichoor laddu | `cheeni` | 1249.95 | 1666.60 | 2083.25 | 39 |
| motichoor laddu | `elaichi` | 4.24 | 7.35 | 10.00 | 26 |
| motichoor laddu | `ghee` | 113.75 | 136.50 | 1697.92 | 11 |
| motichoor laddu | `kaju` | 72.50 | 72.50 | 145.00 | 9 |
| motichoor laddu | `paani` | 1500.00 | 2000.00 | 2000.00 | 24 |
| motichoor laddu | `pista` | 13.21 | 58.50 | 65.00 | 12 |
| mysore pak | `cheeni` | 1666.60 | 1666.60 | 2499.90 | 33 |
| mysore pak | `elaichi` | 8.40 | 10.00 | 14.00 | 5 |
| mysore pak | `ghee` | 1706.25 | 1820.00 | 1820.00 | 28 |
| mysore pak | `paani` | 666.67 | 1000.00 | 2000.00 | 28 |
| nariyal laddu | `badam` | 105.93 | 105.93 | 211.86 | 5 |
| nariyal laddu | `cheeni` | 765.04 | 1499.94 | 2648.20 | 7 |
| nariyal laddu | `condensed_milk` | 900.42 | 1600.75 | 1800.85 | 5 |
| nariyal laddu | `elaichi` | 3.09 | 5.50 | 6.18 | 7 |
| nariyal laddu | `ghee` | 36.82 | 53.01 | 100.41 | 8 |
| payasam | `badam` | 12.00 | 12.00 | 12.00 | 5 |
| payasam | `chawal` | 32.08 | 33.37 | 118.39 | 8 |
| payasam | `cheeni` | 75.00 | 100.00 | 138.88 | 27 |
| payasam | `condensed_milk` | 76.50 | 114.75 | 159.38 | 5 |
| payasam | `elaichi` | 0.73 | 1.05 | 1.25 | 37 |
| payasam | `ghee` | 6.32 | 18.96 | 37.92 | 32 |
| payasam | `gud` | 90.00 | 180.00 | 187.50 | 13 |
| payasam | `kaju` | 15.00 | 18.12 | 31.25 | 25 |
| payasam | `kishmish` | 10.85 | 15.62 | 18.75 | 11 |
| payasam | `paani` | 120.00 | 325.00 | 1275.00 | 12 |
| phirni | `badam` | 13.20 | 18.00 | 24.00 | 20 |
| phirni | `chawal` | 46.20 | 48.12 | 85.56 | 29 |
| phirni | `cheeni` | 52.08 | 100.00 | 115.32 | 46 |
| phirni | `elaichi` | 0.65 | 1.09 | 2.10 | 43 |
| phirni | `ghee` | 4.55 | 4.74 | 11.38 | 10 |
| phirni | `kaju` | 15.75 | 17.40 | 17.76 | 7 |
| phirni | `pista` | 4.73 | 7.51 | 15.60 | 16 |
| phirni | `sooji` | 40.00 | 51.25 | 135.63 | 6 |
| rabri | `badam` | 3.60 | 8.47 | 9.00 | 9 |
| rabri | `cheeni` | 36.11 | 50.00 | 51.04 | 19 |
| rabri | `elaichi` | 0.73 | 0.80 | 2.10 | 17 |
| rabri | `ghee` | 6.07 | 12.30 | 18.45 | 5 |
| rabri | `kaju` | 6.00 | 11.25 | 16.50 | 5 |
| rasgulla | `cheeni` | 149.99 | 199.99 | 254.16 | 32 |
| rasgulla | `elaichi` | 0.30 | 0.38 | 0.58 | 12 |
| rasgulla | `paani` | 720.00 | 750.00 | 960.00 | 25 |
| rasmalai | `badam` | 6.30 | 7.80 | 8.10 | 7 |
| rasmalai | `cheeni` | 100.00 | 165.62 | 322.17 | 40 |
| rasmalai | `elaichi` | 0.40 | 0.91 | 1.41 | 28 |
| rasmalai | `kaju` | 8.62 | 11.62 | 17.44 | 6 |
| rasmalai | `milk_powder` | 21.30 | 37.50 | 77.68 | 8 |
| rasmalai | `paani` | 574.64 | 600.00 | 660.00 | 15 |
| rasmalai | `pista` | 5.20 | 6.10 | 9.73 | 12 |
| seviyan | `badam` | 10.20 | 13.20 | 15.94 | 15 |
| seviyan | `cheeni` | 51.04 | 72.91 | 100.00 | 23 |
| seviyan | `elaichi` | 0.64 | 1.05 | 1.37 | 22 |
| seviyan | `ghee` | 14.08 | 27.30 | 38.67 | 24 |
| seviyan | `kaju` | 14.50 | 15.00 | 16.73 | 12 |
| seviyan | `kishmish` | 7.03 | 9.77 | 17.19 | 19 |
| seviyan | `pista` | 7.70 | 13.00 | 15.60 | 9 |
| seviyan | `seviyan` | 47.50 | 63.10 | 85.75 | 16 |
| shrikhand | `badam` | 11.35 | 18.38 | 22.60 | 6 |
| shrikhand | `cheeni` | 100.00 | 102.12 | 185.10 | 15 |
| shrikhand | `elaichi` | 1.05 | 1.13 | 2.10 | 21 |
| shrikhand | `pista` | 15.34 | 15.77 | 15.93 | 6 |
| sooji halwa | `badam` | 91.87 | 112.49 | 224.99 | 12 |
| sooji halwa | `cheeni` | 937.42 | 1249.89 | 1249.89 | 45 |
| sooji halwa | `doodh` | 1499.93 | 1499.93 | 2999.85 | 18 |
| sooji halwa | `elaichi` | 5.51 | 9.92 | 13.12 | 40 |
| sooji halwa | `ghee` | 554.50 | 682.47 | 1011.85 | 55 |
| sooji halwa | `kaju` | 93.75 | 108.74 | 137.50 | 24 |
| sooji halwa | `kishmish` | 51.17 | 117.18 | 117.18 | 19 |
| sooji halwa | `paani` | 2999.85 | 3374.83 | 4499.78 | 26 |
| til laddu | `elaichi` | 3.65 | 5.35 | 10.50 | 16 |
| til laddu | `ghee` | 31.60 | 46.45 | 64.46 | 12 |
| til laddu | `gud` | 625.00 | 833.33 | 1000.00 | 11 |

## 5. Flagged Outliers Removed (1.5 × IQR)
Total outlier recipe-ingredient points removed: **323**

| Dish | Ingredient | Recipe ID | Value (g/kg) | IQR Fence [Low, High] |
|---|---|---|---:|---:|
| atta halwa | `cheeni` | 2de0640c8a65e907f417a244c87c9573da3f8858 | 1249.95 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | 54dd66c75e91f4b14d7c6b3801c9ab1c7c5afa5a | 2499.90 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | 6d0845ca5203a0759eae5e6f66c87fab551be0a6 | 2499.90 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | 8208bba5ff93d98becb2c9173f8dadd7cd4f49c5 | 833.30 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | dbd9f185d0e9e9c1fa1afd0bf567207088868e1e | 2499.90 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | e098eae05521b4324c79326d679465ae1195cf6d | 399.98 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | e56c892c932f598001268feb629dac0500ecb85a | 2499.90 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | e619069ca3e090ecebef0d241ed98437112f5fef | 833.30 | [1406.17, 1822.89] |
| atta halwa | `cheeni` | ee4c72f5165084826e47664d5d00dee9b5269fba | 1111.07 | [1406.17, 1822.89] |
| atta halwa | `elaichi` | dbd9f185d0e9e9c1fa1afd0bf567207088868e1e | 17.50 | [-2.19, 15.31] |
| atta halwa | `elaichi` | e44ea865676c74a25cdca8ec8a58898f2991a20d | 17.50 | [-2.19, 15.31] |
| atta halwa | `elaichi` | e619069ca3e090ecebef0d241ed98437112f5fef | 17.50 | [-2.19, 15.31] |
| atta halwa | `kaju` | dbd9f185d0e9e9c1fa1afd0bf567207088868e1e | 290.00 | [95.00, 175.00] |
| atta halwa | `paani` | 6d0845ca5203a0759eae5e6f66c87fab551be0a6 | 22000.00 | [-2000.00, 14000.00] |
| atta pinni | `badam` | 637b5061609b970b9670f1721f047b353758b1f5 | 600.00 | [-156.00, 564.00] |
| atta pinni | `badam` | 83c018cb6c5b844aa7abf307cacbd4577b567a9b | 1428.57 | [-156.00, 564.00] |
| atta pinni | `cheeni` | 83c018cb6c5b844aa7abf307cacbd4577b567a9b | 4285.71 | [-600.00, 2333.33] |
| atta pinni | `elaichi` | 6a45b7a65de83a0a9f2762c8b1f0d7cc977eb530 | 17.50 | [0.06, 16.56] |
| atta pinni | `elaichi` | 83c018cb6c5b844aa7abf307cacbd4577b567a9b | 60.00 | [0.06, 16.56] |
| atta pinni | `ghee` | 247b644e102252c851127d91d291a60f3421474d | 400.00 | [490.63, 1305.62] |
| atta pinni | `ghee` | 6a45b7a65de83a0a9f2762c8b1f0d7cc977eb530 | 1365.00 | [490.63, 1305.62] |
| atta pinni | `ghee` | 83c018cb6c5b844aa7abf307cacbd4577b567a9b | 2857.14 | [490.63, 1305.62] |
| atta pinni | `ghee` | 9770aa776dd6d8c08fca1a976ab52bb88d3a9a72 | 1820.00 | [490.63, 1305.62] |
| atta pinni | `ghee` | a40b994dd254d29500411d07f5fea69cbfd7f4a9 | 284.38 | [490.63, 1305.62] |
| atta pinni | `ghee` | bf93ed59d7ec57ea090d5804e01a756766e234ac | 1333.33 | [490.63, 1305.62] |
| atta pinni | `ghee` | eb0a20fceb4d3a42873cfc80a32abb319a421894 | 2083.33 | [490.63, 1305.62] |
| atta pinni | `kaju` | 637b5061609b970b9670f1721f047b353758b1f5 | 580.00 | [-141.95, 535.25] |
| atta pinni | `kaju` | 83c018cb6c5b844aa7abf307cacbd4577b567a9b | 1428.57 | [-141.95, 535.25] |
| atta pinni | `kaju` | 8431c3e9bf586ea31cf6aa00434ffd1ed4466486 | 580.00 | [-141.95, 535.25] |
| atta pinni | `kishmish` | 0dc9bcd7e69d051d3b2c53973657b39b1df57ce0 | 312.50 | [-0.00, 166.67] |
| atta pinni | `kishmish` | 6a45b7a65de83a0a9f2762c8b1f0d7cc977eb530 | 312.50 | [-0.00, 166.67] |
| badam halwa | `cheeni` | 156b777f4f133536a64f51cb757b255d9bddd6be | 2083.33 | [-260.41, 1822.84] |
| badam halwa | `cheeni` | 1815db0dc8244d5a4477bda5b42e9894c728b26d | 1937.91 | [-260.41, 1822.84] |
| badam halwa | `cheeni` | c24b40dfdb9824f729018d241ab8a34cf54695c0 | 2000.00 | [-260.41, 1822.84] |
| badam halwa | `doodh` | 1815db0dc8244d5a4477bda5b42e9894c728b26d | 3100.78 | [12.76, 2645.41] |
| badam halwa | `doodh` | a9bf52bd2a3c74bb5eb3181c9f65dd1892d2c803 | 3200.00 | [12.76, 2645.41] |
| badam halwa | `elaichi` | 156b777f4f133536a64f51cb757b255d9bddd6be | 29.17 | [-2.89, 14.55] |
| badam halwa | `elaichi` | 54f791551004c0b6b7e41148a633064eed8736e9 | 42.00 | [-2.89, 14.55] |
| badam halwa | `ghee` | 156b777f4f133536a64f51cb757b255d9bddd6be | 6066.67 | [-604.30, 1575.91] |
| badam halwa | `paani` | 156b777f4f133536a64f51cb757b255d9bddd6be | 6666.67 | [-345.57, 2928.90] |
| balushahi | `cheeni` | 873ed823ea6cbeb1b07800d24d5c9f715a905cad | 4807.50 | [364.02, 2345.59] |
| balushahi | `elaichi` | 19a733d6147e6fd4c1de14a76f78f872d683717f | 16.83 | [-3.88, 10.74] |
| balushahi | `elaichi` | c60e0939a67837f3d522618b0f4d61d94d7b5a8e | 12.00 | [-3.88, 10.74] |
| balushahi | `ghee` | 015253db69f148b18dae76c650e4eaa4274ea88e | 1092.00 | [108.75, 634.75] |
| balushahi | `ghee` | 33c41c25c4b7dd225d077dc1fef2b68aaa0d5c49 | 36.46 | [108.75, 634.75] |
| balushahi | `ghee` | 77267ac1647bdac4a7a1311d7a9c6635edb536bf | 1387.50 | [108.75, 634.75] |
| balushahi | `ghee` | df5b1b3efa1b05d07e8d802807dc050e2ca6873f | 1000.00 | [108.75, 634.75] |
| balushahi | `paani` | 873ed823ea6cbeb1b07800d24d5c9f715a905cad | 3365.38 | [120.19, 1466.35] |
| basundi | `badam` | 2aa221674ee2445ec62200f3c2f71624bdf7ee55 | 24.00 | [0.23, 23.86] |
| basundi | `badam` | 4f82403f819de7d494c724f4bcec4553bde96ed4 | 48.00 | [0.23, 23.86] |
| basundi | `cheeni` | 93b059ad37c4c541daf4598913844c00093475a3 | 250.00 | [-37.50, 129.16] |
| basundi | `cheeni` | 97770708254c1239370165528fc8e464b85d4326 | 149.99 | [-37.50, 129.16] |
| basundi | `cheeni` | ff350eec5b4b198b912ab208fb7b4c66a257a9a2 | 199.99 | [-37.50, 129.16] |
| basundi | `kaju` | 196857fb01a20926fc6d01aea8d55c1cf0f58171 | 39.06 | [2.30, 28.37] |
| basundi | `kaju` | 4f82403f819de7d494c724f4bcec4553bde96ed4 | 46.40 | [2.30, 28.37] |
| basundi | `pista` | 2aa221674ee2445ec62200f3c2f71624bdf7ee55 | 20.80 | [-2.07, 13.72] |
| basundi | `pista` | 4f82403f819de7d494c724f4bcec4553bde96ed4 | 41.60 | [-2.07, 13.72] |
| besan laddu | `cheeni` | 60fac999f2fca8eaad877acb4e095ceff1e34598 | 2250.00 | [416.65, 1527.72] |
| besan laddu | `cheeni` | 6365e140e1a27ab845755936a0e45dc488b2efd1 | 1666.60 | [416.65, 1527.72] |
| besan laddu | `cheeni` | 677e1fad60f762784d1a2feef355e1f0afb4f52b | 1666.60 | [416.65, 1527.72] |
| besan laddu | `cheeni` | 7555fd78f30c1a2da5599c3b9ec9800b2af90746 | 1600.00 | [416.65, 1527.72] |
| besan laddu | `cheeni` | cd60afc34684dea491030486fa94d4cb83af42c1 | 1666.60 | [416.65, 1527.72] |
| besan laddu | `elaichi` | 677e1fad60f762784d1a2feef355e1f0afb4f52b | 35.00 | [-2.19, 15.31] |
| besan laddu | `elaichi` | d2b82d6f42cd2e28a8a0fd810912ce887abf44c4 | 17.50 | [-2.19, 15.31] |
| besan laddu | `elaichi` | d6f9415b3e14df581dd85142bc16f53eeca2870c | 17.50 | [-2.19, 15.31] |
| besan laddu | `elaichi` | e6b2c1e1018454d1c7df5983fad7f958f0682ec2 | 35.00 | [-2.19, 15.31] |
| besan laddu | `ghee` | 3e887474f884397dc9ffd620a8a3b368acf48df9 | 2730.00 | [-227.50, 1592.50] |
| besan laddu | `ghee` | 60fac999f2fca8eaad877acb4e095ceff1e34598 | 2000.00 | [-227.50, 1592.50] |
| besan laddu | `ghee` | b82023c4aa8b037b7cb290768fc1fdaeb307c18d | 1820.00 | [-227.50, 1592.50] |
| besan laddu | `ghee` | fc529a8f0502f6ed4d1312aa9766d0e61f2f1941 | 1820.00 | [-227.50, 1592.50] |
| chhena poda | `ghee` | b245e73825fb77ec24a1c9a453ebb7e7c7b734c2 | 136.50 | [1.34, 70.57] |
| chhena poda | `sooji` | 414f4c379d7b0b537e68cd2288e3505734a9b789 | 392.18 | [-61.53, 289.79] |
| gajar ka halwa | `badam` | 051368d18a2f6c1c5f6f008e8b5cab592b5dbf09 | 171.96 | [-3.06, 40.30] |
| gajar ka halwa | `badam` | bcc2aa35d025aa29879647a80f8b1966d8e8f98d | 48.08 | [-3.06, 40.30] |
| gajar ka halwa | `cheeni` | 1775dbdeeced383326d84d5448686f79287b5be3 | 801.25 | [-19.22, 452.03] |
| gajar ka halwa | `cheeni` | R08 | 750.00 | [-19.22, 452.03] |
| gajar ka halwa | `cheeni` | R16 | 881.41 | [-19.22, 452.03] |
| gajar ka halwa | `cheeni` | R20 | 615.36 | [-19.22, 452.03] |
| gajar ka halwa | `doodh` | bcba36473632b5bb17cc3e15dcd749b3cf838438 | 4000.00 | [-439.05, 2013.30] |
| gajar ka halwa | `elaichi` | 31184a4af97907887a4eca027d8529864e9aa1be | 4.21 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | 85c385499664472e4c152e0cd8032d108f3c096a | 5.25 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | 9b817c0507f11e568a9cc15d3798d91d638c815e | 4.20 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | R10 | 4.20 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | R11 | 4.20 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | R16 | 4.21 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | R24 | 4.00 | [-0.70, 3.97] |
| gajar ka halwa | `elaichi` | f8640ae46d22f430e4849d59fbeddb9a9117c7b9 | 4.20 | [-0.70, 3.97] |
| gajar ka halwa | `ghee` | 3a575adf53908424a2c72b834bb8c2ca0ed478e2 | 227.50 | [-78.49, 221.81] |
| gajar ka halwa | `kaju` | 3a575adf53908424a2c72b834bb8c2ca0ed478e2 | 54.38 | [-6.62, 52.03] |
| gajar ka halwa | `kishmish` | R23 | 120.00 | [-31.25, 77.08] |
| gajar ka halwa | `milk_powder` | R12 | 210.00 | [21.41, 191.35] |
| gajar ka halwa | `pista` | R16 | 280.45 | [-7.17, 31.17] |
| ghevar | `cheeni` | 4146cf5ac327035ba43f82a2ef0695c1fff5904e | 3205.00 | [-400.62, 2804.38] |
| ghevar | `cheeni` | e7fe87f81a3f07678899b28efe3d5de731e101ab | 3205.00 | [-400.62, 2804.38] |
| ghevar | `cheeni` | ec4f4fce54a88479287db189a4f41b8d72a81c2e | 4000.00 | [-400.62, 2804.38] |
| ghevar | `doodh` | 2f7e96fa5e2ddbda73395a4f6d5bf39b098e3994 | 8052.88 | [-3268.75, 6729.46] |
| ghevar | `doodh` | 500d7e3dad241554def33ab70a2d7cdf805617b9 | 20000.00 | [-3268.75, 6729.46] |
| ghevar | `ghee` | 04e9ef62d5c83343f72c76cb2c17057f5521cdfc | 3750.00 | [-291.67, 875.00] |
| ghevar | `ghee` | 4e8fb97c781ab8de8c92a350ee29a79671b033b4 | 5833.33 | [-291.67, 875.00] |
| ghevar | `ghee` | 628499e4d6f498959c6259b4328334b4ffe84485 | 1312.50 | [-291.67, 875.00] |
| ghevar | `khoya` | e7fe87f81a3f07678899b28efe3d5de731e101ab | 3269.23 | [548.08, 2286.54] |
| ghevar | `paani` | 4e8fb97c781ab8de8c92a350ee29a79671b033b4 | 6891.03 | [-2403.85, 6570.51] |
| gulab jamun | `badam` | ec55b536475bb9bf7e6b5c697184482ba31e9f14 | 240.00 | [-11.64, 208.86] |
| gulab jamun | `cheeni` | 7f3789878192fabea4e6bb4118f3a28ef298592d | 4901.76 | [-516.79, 4150.07] |
| gulab jamun | `doodh` | ec55b536475bb9bf7e6b5c697184482ba31e9f14 | 1600.00 | [-132.35, 1020.59] |
| gulab jamun | `ghee` | d4d96d987e586162fe532d5ec07c3e700b05d7c7 | 109.20 | [47.84, 98.69] |
| gulab jamun | `ghee` | d57e06a2355bce635475dc8e4cd105ee1c9c679a | 22.30 | [47.84, 98.69] |
| gulab jamun | `kaju` | 70009a9e155fcc65d565f2a78748d94517dbde17 | 200.00 | [-9.38, 142.10] |
| gulab jamun | `maida` | 1367a559da2c199f1751c69745f8640012681d34 | 305.88 | [18.82, 241.88] |
| gulab jamun | `maida` | 7817728d94479ec28f45d58f79a629a82250dbbb | 305.88 | [18.82, 241.88] |
| gulab jamun | `maida` | d57e06a2355bce635475dc8e4cd105ee1c9c679a | 573.53 | [18.82, 241.88] |
| gulab jamun | `paneer` | 5432c675778d816e6f01cb8bdb4c5e5aa19d56d4 | 1000.00 | [45.31, 772.81] |
| jalebi | `cheeni` | 3877bbc52c1c56add55fdb340c292b363d9c1c81 | 8813.75 | [-801.25, 5608.75] |
| jalebi | `cheeni` | bb9a426f3fbf7bd32d93c40ab89c58b6d23db46f | 8813.75 | [-801.25, 5608.75] |
| jalebi | `cheeni` | ce4d7214ad98d0aa5f4718b0ee6426993e6b8a99 | 9615.38 | [-801.25, 5608.75] |
| jalebi | `cheeni` | df09920ac46b95267bda436cc0c6351a58723a69 | 9615.38 | [-801.25, 5608.75] |
| jalebi | `cheeni` | e310abec3efed7fe535f41c58b0ffe8ca6dae40e | 8813.75 | [-801.25, 5608.75] |
| jalebi | `paani` | 05d81ff7448c7b47fa22750812b6494f1a9c9adc | 961.54 | [989.82, 3252.26] |
| jalebi | `paani` | 23549bab26bf2bbd91967d6e3ac511a055a1b54e | 240.38 | [989.82, 3252.26] |
| jalebi | `paani` | 2ad8a5cf852b0b17e10fd58a807302dddd6fe50f | 961.54 | [989.82, 3252.26] |
| jalebi | `paani` | 47abbc1ccdb8b2da23585ae282bb6f9d528564c0 | 3846.15 | [989.82, 3252.26] |
| jalebi | `paani` | 55513c9fa51d17a452712ed8d256eb1bf85910bd | 3846.15 | [989.82, 3252.26] |
| jalebi | `paani` | aac4c2e4c48c1774b859896896ee9e41b2fb8b3a | 961.54 | [989.82, 3252.26] |
| jalebi | `paani` | ab02690d66be4db347ff9b18f078b91b7b1265af | 3365.38 | [989.82, 3252.26] |
| jalebi | `paani` | e8df232c6398ef6e0a6ba7bb914372de1e061b4b | 480.77 | [989.82, 3252.26] |
| kaju katli | `cheeni` | 313c69697aff757e46d5fd5eccd74d8a7ee78648 | 1436.72 | [300.05, 1099.92] |
| kaju katli | `cheeni` | 7a96510a68766a23008a63459684e8104d214c8f | 4310.17 | [300.05, 1099.92] |
| kaju katli | `cheeni` | f06c3e2e76da7dfed4bb18d852380b32df42876b | 2873.45 | [300.05, 1099.92] |
| kaju katli | `elaichi` | 7a96510a68766a23008a63459684e8104d214c8f | 12.93 | [1.55, 7.47] |
| kaju katli | `elaichi` | a4f9a686099e65e7f38d90c90ab64da2cb8b6b3c | 8.40 | [1.55, 7.47] |
| kaju katli | `elaichi` | f2aadcf48975a35873e6bd516df0f622353f447a | 7.54 | [1.55, 7.47] |
| kaju katli | `ghee` | 6f2af79bff024be76988ddbfe841f95c7a24e0dc | 272.39 | [-34.31, 105.72] |
| kaju katli | `ghee` | 97a0e969f2867b6362eb3e0dd10e4597f5af4e3d | 109.20 | [-34.31, 105.72] |
| kaju katli | `paani` | 313c69697aff757e46d5fd5eccd74d8a7ee78648 | 862.07 | [160.00, 800.00] |
| kaju katli | `paani` | 86a0f6d95b1e6d122a0d691eb925497035f5991d | 862.07 | [160.00, 800.00] |
| kaju katli | `paani` | c9e2dd2322b023f3437ea9cb6965654edc591934 | 862.07 | [160.00, 800.00] |
| kalakand | `cheeni` | 262b44b7ecdd5a84e2752d41c46aefc960a98a53 | 416.67 | [-8.86, 170.31] |
| kalakand | `cheeni` | 388b171833ba1e554891bc8eead3bc95db65d591 | 416.65 | [-8.86, 170.31] |
| kalakand | `cheeni` | 3daabf8c1c99576f53f6bace8306c77e986e1b3d | 277.78 | [-8.86, 170.31] |
| kalakand | `cheeni` | 7dfc5211fea3e2992672d54ce5c707e6efee436b | 199.99 | [-8.86, 170.31] |
| kalakand | `cheeni` | ddbd1e4ea3954b88d1a4271e1c92ec540ad95bb1 | 833.33 | [-8.86, 170.31] |
| kalakand | `elaichi` | 388b171833ba1e554891bc8eead3bc95db65d591 | 8.75 | [-0.76, 2.10] |
| kalakand | `elaichi` | 3daabf8c1c99576f53f6bace8306c77e986e1b3d | 2.92 | [-0.76, 2.10] |
| kalakand | `elaichi` | 7dfc5211fea3e2992672d54ce5c707e6efee436b | 4.20 | [-0.76, 2.10] |
| kalakand | `pista` | 8bbcf38bd05e62a92f86f9a8d8793bb4e37a751f | 16.04 | [-0.64, 10.28] |
| kheer | `badam` | 1347cfb596ee7f01392837c390f4e43cde07f0e7 | 85.71 | [-31.50, 76.50] |
| kheer | `badam` | 9977854342ba021588e4f4b6a0186ad36664f2c2 | 150.00 | [-31.50, 76.50] |
| kheer | `badam` | b3e9f2caebd7542403020556390b250cf8a1aeac | 200.00 | [-31.50, 76.50] |
| kheer | `butter` | 01bbdfbf9f5bf9a975756626bd0cfbd715405f4b | 59.38 | [-5.34, 21.32] |
| kheer | `elaichi` | 3ff481474ddb08cf0aba894ff4825d9172aef310 | 8.40 | [-0.57, 2.86] |
| kheer | `elaichi` | A03345 | 3.28 | [-0.57, 2.86] |
| kheer | `elaichi` | A06919 | 3.75 | [-0.57, 2.86] |
| kheer | `elaichi` | A11913 | 3.15 | [-0.57, 2.86] |
| kheer | `ghee` | 17e3ecc3b2d1ac82cd7303405ba32cb8dde73c12 | 75.83 | [-19.91, 57.44] |
| kheer | `ghee` | 53990a0c2b45f4f695403a4809ca9da437c06348 | 85.31 | [-19.91, 57.44] |
| kheer | `ghee` | A05254 | 85.31 | [-19.91, 57.44] |
| kheer | `gud` | A05254 | 328.12 | [-32.81, 254.69] |
| kheer | `kaju` | 01bbdfbf9f5bf9a975756626bd0cfbd715405f4b | 46.88 | [-8.82, 38.63] |
| kheer | `kaju` | A00167 | 58.00 | [-8.82, 38.63] |
| kheer | `kaju` | A01637 | 52.20 | [-8.82, 38.63] |
| kheer | `kishmish` | A00167 | 62.50 | [-8.30, 38.83] |
| kheer | `kishmish` | A01637 | 56.25 | [-8.30, 38.83] |
| kheer | `nariyal` | A11913 | 84.96 | [3.32, 51.11] |
| kheer | `paani` | A07421 | 1000.00 | [-241.67, 945.00] |
| kheer | `paani` | e4f0e8eb882b6df333ba7c9330457588b960c29d | 1000.00 | [-241.67, 945.00] |
| kheer | `seviyan` | A05510 | 216.00 | [-59.52, 205.31] |
| lauki ka halwa | `badam` | ac9bb2ca7d01c3e457eb86a0e57c3a616ef103ff | 57.60 | [-6.75, 47.25] |
| lauki ka halwa | `cheeni` | 32e221fd1414d9ca668118672853744c39df3667 | 800.00 | [-100.01, 699.99] |
| lauki ka halwa | `cheeni` | 772e376c97f800eee094d87e8bc048dcde3d1932 | 749.97 | [-100.01, 699.99] |
| lauki ka halwa | `cheeni` | 9e5cc2faaf1425d879d82ac70ea112a7521ad96d | 999.96 | [-100.01, 699.99] |
| lauki ka halwa | `cheeni` | c510d998177a6892afa0b894707b7437aaf5816f | 1250.00 | [-100.01, 699.99] |
| lauki ka halwa | `doodh` | 84f64bb1dc26728c0f731ed3d3e5ae94fcef1fc4 | 5000.00 | [-375.00, 2225.00] |
| lauki ka halwa | `doodh` | 946a2eabe68ce9c0c2a36187451d47d35a7b7275 | 2500.00 | [-375.00, 2225.00] |
| lauki ka halwa | `doodh` | c29a003466d66e321de05db0b570b6a3c015341b | 3000.00 | [-375.00, 2225.00] |
| lauki ka halwa | `elaichi` | d2912e20cb560e4babc8c1018ca4764261081837 | 10.50 | [-1.78, 5.77] |
| lauki ka halwa | `ghee` | 245cb216e94d642a770b42f95fc831e192a524b4 | 199.06 | [-67.30, 149.58] |
| lauki ka halwa | `ghee` | 9e5cc2faaf1425d879d82ac70ea112a7521ad96d | 273.00 | [-67.30, 149.58] |
| lauki ka halwa | `ghee` | e19549b8863bb8a050ec01493bb518c4f7ecf842 | 170.62 | [-67.30, 149.58] |
| lauki ka halwa | `kaju` | 9b87a89811be839d4bee5f0bcbc7d175398b0193 | 103.12 | [-24.72, 74.53] |
| lauki ka halwa | `khoya` | 6d6c23821cbad3cca6a9d2fcfa21eff1c0307e7e | 1000.00 | [-183.33, 750.00] |
| lauki ka halwa | `kishmish` | 32e221fd1414d9ca668118672853744c39df3667 | 200.00 | [0.78, 52.03] |
| mishti doi | `dahi` | 06b9f135722c3ad20c139f7ca7f3fa1b9bf7d75e | 100.00 | [-36.30, 98.28] |
| mishti doi | `dahi` | 33ee3b50e5d8c52b3d9230eae1354af084d3b6e2 | 510.00 | [-36.30, 98.28] |
| mishti doi | `dahi` | 4af63f2d056ecf379a128e76b55930834e25c791 | 255.00 | [-36.30, 98.28] |
| mishti doi | `dahi` | 634007d59fa7abc7cc3be1999c94d8b1d514cc12 | 163.20 | [-36.30, 98.28] |
| mishti doi | `dahi` | 7acef17c37910a11fa1162b96a697eb998b01d5e | 367.20 | [-36.30, 98.28] |
| mishti doi | `dahi` | d45fdaa4ed1ea4fe6726afaa473ea45417cba183 | 122.40 | [-36.30, 98.28] |
| mishti doi | `elaichi` | 409a4864cb260fb5fd9db851bcd4d30d2e7e1dd9 | 4.20 | [-0.35, 1.65] |
| mishti doi | `elaichi` | 7acef17c37910a11fa1162b96a697eb998b01d5e | 2.10 | [-0.35, 1.65] |
| moong dal halwa | `badam` | 08fc3c678aea2de6590f47ec129df832bd436d9e | 360.01 | [-28.38, 200.63] |
| moong dal halwa | `badam` | 2f31f59094431bebd992c75befdb22f744375942 | 720.03 | [-28.38, 200.63] |
| moong dal halwa | `besan` | be17a290da82ac1b6d5317fec8192efd1118a021 | 75.00 | [15.63, 65.63] |
| moong dal halwa | `cheeni` | 120ac54ea5adef1787d26acfc497e82117bfa7dd | 1250.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | 3a22d5fe8430be48e278d776a03af4cb2c4a463d | 1500.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | 7850b10f69e80939cfbbfe82269a57f6791102f0 | 500.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | 9357835dcf15805178d9c95e450d7a6074246806 | 800.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | a3013f8e28734d829e33770753887cd3b1fbbbd4 | 1500.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | be17a290da82ac1b6d5317fec8192efd1118a021 | 1250.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | c2a922571721c37f8ddec1b5dc8871d6c14238db | 750.00 | [1000.00, 1000.00] |
| moong dal halwa | `cheeni` | de1e857eb07ee7b0e4b3f92c1b4b57e0b026e6e4 | 666.67 | [1000.00, 1000.00] |
| moong dal halwa | `doodh` | b25487ec13e857771185b2cbeb48adf18ae38740 | 4363.64 | [-600.02, 4200.17] |
| moong dal halwa | `elaichi` | de1e857eb07ee7b0e4b3f92c1b4b57e0b026e6e4 | 21.00 | [-2.63, 18.38] |
| moong dal halwa | `sooji` | b25487ec13e857771185b2cbeb48adf18ae38740 | 227.27 | [-25.00, 175.02] |
| motichoor laddu | `ghee` | b3dba1d5f7c1fef173bf594ec638152f7cef8dd6 | 5460.00 | [-2559.38, 4568.96] |
| motichoor laddu | `paani` | 4bae2afd84fc197f0a9f885160465f6235fa00e0 | 4000.00 | [400.00, 3860.00] |
| motichoor laddu | `paani` | 4c3530c90544e142edd84d87ece126f74f6c1339 | 8400.00 | [400.00, 3860.00] |
| motichoor laddu | `paani` | 54fe00714e36062831302b788ce3e3fd9cadf484 | 4000.00 | [400.00, 3860.00] |
| motichoor laddu | `paani` | a7711c5c742b75ea7bdf5bd665a3eab7637f112d | 4000.00 | [400.00, 3860.00] |
| motichoor laddu | `paani` | b3dba1d5f7c1fef173bf594ec638152f7cef8dd6 | 4000.00 | [400.00, 3860.00] |
| motichoor laddu | `paani` | e6acdc1ab576663277a825674d746d2e5422c602 | 4000.00 | [400.00, 3860.00] |
| motichoor laddu | `sooji` | dbd7c4a20b6a0159e2620d0f47ccf9441be80ddb | 333.35 | [-10.42, 239.60] |
| mysore pak | `cheeni` | 5ea830e1ff4649ee748630b949641a8905550394 | 4999.80 | [-208.33, 4791.48] |
| mysore pak | `cheeni` | 71bd0961aa78cd6a01973949bb6290dba79bafea | 6666.40 | [-208.33, 4791.48] |
| mysore pak | `ghee` | 39e5f70146c93dd5f947e7e52589c43a5cdab421 | 3640.00 | [844.18, 3143.03] |
| mysore pak | `ghee` | 417146b02f441d117316a48b8738e4fa2f20234a | 3640.00 | [844.18, 3143.03] |
| mysore pak | `ghee` | 5ea830e1ff4649ee748630b949641a8905550394 | 3640.00 | [844.18, 3143.03] |
| mysore pak | `ghee` | 71bd0961aa78cd6a01973949bb6290dba79bafea | 3640.00 | [844.18, 3143.03] |
| mysore pak | `ghee` | 9de93e685b0ec582fbe3727d7c7c16bedf5d861f | 606.67 | [844.18, 3143.03] |
| mysore pak | `ghee` | d8bb046caabe388b427989f42ae30491d912ffd8 | 5460.00 | [844.18, 3143.03] |
| mysore pak | `ghee` | ea9621a8f8909d46fa4e5ea67a9150730169be37 | 833.33 | [844.18, 3143.03] |
| mysore pak | `ghee` | fc7d68675b300aa3b0f8b6be9177b0dde52d2819 | 7280.00 | [844.18, 3143.03] |
| mysore pak | `paani` | fc7d68675b300aa3b0f8b6be9177b0dde52d2819 | 8000.00 | [-1333.33, 4000.00] |
| nariyal laddu | `elaichi` | a046bcd72b631e75e3525302b6bb005eaadc5f8d | 12.36 | [-2.39, 12.22] |
| nariyal laddu | `elaichi` | eb5936aaafd33c16562b5b79d4cb9a91e6b13109 | 49.44 | [-2.39, 12.22] |
| nariyal laddu | `ghee` | eb5936aaafd33c16562b5b79d4cb9a91e6b13109 | 1285.31 | [-140.58, 341.41] |
| nariyal laddu | `kaju` | 249d3ef0aac5e1d7e552d27030ac9e47d7ef4a23 | 51.20 | [70.40, 326.40] |
| payasam | `badam` | 47297e30342db24e044d16abc2723d6fd3866d28 | 9.38 | [11.62, 12.62] |
| payasam | `badam` | f5cff755f378bc65500dc954d975c1b97029fb41 | 13.75 | [11.62, 12.62] |
| payasam | `condensed_milk` | a1c205903cff8124169deb9cce14fb7b703ffa9f | 500.00 | [-69.61, 345.52] |
| payasam | `elaichi` | 3234845eda84041cb985c608ae32a5359144c6ec | 4.20 | [-0.23, 2.47] |
| payasam | `elaichi` | a7380f76785e79a3244785345adc18f47d5e3eeb | 5.83 | [-0.23, 2.47] |
| payasam | `ghee` | 6d94ec5739bba6e508fe0364e3441647b6a604ba | 170.62 | [-44.00, 90.86] |
| payasam | `ghee` | A00473 | 113.75 | [-44.00, 90.86] |
| payasam | `ghee` | c884a7beb299b6e3cf7e6bd363493f021707b3a8 | 113.75 | [-44.00, 90.86] |
| payasam | `gud` | adf5df85c4a365b83fddccf12c761a446b6fab0c | 562.50 | [-106.64, 420.23] |
| payasam | `kaju` | A00473 | 62.50 | [-9.38, 55.62] |
| payasam | `kaju` | c884a7beb299b6e3cf7e6bd363493f021707b3a8 | 62.50 | [-9.38, 55.62] |
| payasam | `kishmish` | 2303a8232c03d6a74a2c2ff6d1065f40cedd3602 | 39.06 | [3.26, 29.30] |
| payasam | `kishmish` | f5cff755f378bc65500dc954d975c1b97029fb41 | 39.06 | [3.26, 29.30] |
| phirni | `badam` | A03295 | 48.00 | [-1.88, 39.53] |
| phirni | `badam` | A06749 | 72.00 | [-1.88, 39.53] |
| phirni | `chawal` | 63e1c2f581304a18244953077cc70c1adf3bf6ad | 184.80 | [-23.10, 161.70] |
| phirni | `chawal` | A03815 | 184.80 | [-23.10, 161.70] |
| phirni | `chawal` | A06749 | 369.60 | [-23.10, 161.70] |
| phirni | `chawal` | eac46cbd2b17bd82db7a57552f0bf4dd54b69360 | 500.00 | [-23.10, 161.70] |
| phirni | `chawal` | ead41977078242b3ce604e1a4e704d5c6ded5080 | 184.80 | [-23.10, 161.70] |
| phirni | `cheeni` | A06749 | 799.97 | [-52.83, 226.93] |
| phirni | `condensed_milk` | 0f10576810dd004c677b5fb41c2df1a9cd36b6c7 | 6.38 | [187.50, 367.50] |
| phirni | `ghee` | 3105649b96f16ab895471694533454fede06d7bf | 28.44 | [-9.10, 27.30] |
| phirni | `ghee` | A00731 | 54.60 | [-9.10, 27.30] |
| phirni | `ghee` | c52b2fc3b119779f5753f2206831bce3a4cc08d0 | 54.60 | [-9.10, 27.30] |
| phirni | `kaju` | 21a8cee430a6598f3800737cfd2eeaf77b7d1160 | 33.00 | [9.38, 24.38] |
| phirni | `kaju` | 90c5c3cea75319ddbcd82a4b70c96c29d2efac9f | 30.00 | [9.38, 24.38] |
| phirni | `kaju` | A03739 | 9.00 | [9.38, 24.38] |
| phirni | `kaju` | a918eed0f09b6646a602f7381731995bda1e116d | 1.20 | [9.38, 24.38] |
| phirni | `kaju` | c8bd790c15203369d297e339782d89b922cca9c9 | 4.17 | [9.38, 24.38] |
| phirni | `kaju` | da3f0dedb74fd443861cea9b8899d8f8b989f4c5 | 25.00 | [9.38, 24.38] |
| rabri | `cheeni` | 5cf1fe38e762a3a61b2e6dbbe04b4a9bd9f349fe | 149.99 | [-26.70, 144.50] |
| rabri | `cheeni` | a824ade1f97ae021f4d9c4e353760fc5c73f1f61 | 1071.43 | [-26.70, 144.50] |
| rabri | `cheeni` | ac47f2b1deae6402d534a0de8a85bae085635d60 | 199.99 | [-26.70, 144.50] |
| rabri | `pista` | 7e58cd8369e71839468b554e27edfd13cc76d2a4 | 1.27 | [1.96, 7.46] |
| rasgulla | `cheeni` | a28904ef90c4e959e2ab600d249b2403e61d3b48 | 533.33 | [-25.00, 441.65] |
| rasgulla | `elaichi` | b827c1d70284cd03f801eef1a012bf8e9d09a240 | 2.10 | [-0.75, 2.04] |
| rasgulla | `elaichi` | d382a624d01991b3213764b6cfff74768ca4cda8 | 2.10 | [-0.75, 2.04] |
| rasgulla | `paani` | 0b1e78a71e6986d4f1b62f8a30224595af8ee6c7 | 10.00 | [341.08, 1351.53] |
| rasgulla | `paani` | e80e301ad84919fe4025de5ade35a829a0730d6a | 1440.00 | [341.08, 1351.53] |
| rasmalai | `badam` | 44f7b6c56ace41b780729f07c8518adb497ecd2b | 1.53 | [2.67, 11.94] |
| rasmalai | `badam` | f806661c617bd74407b80ad2df68bee3acd40f30 | 13.33 | [2.67, 11.94] |
| rasmalai | `badam` | ff79728ca5e77eb6ebdfd011335408e1bb9c40bd | 30.00 | [2.67, 11.94] |
| rasmalai | `elaichi` | 8f383e7f698a23ba1299c89337b747539fd6859b | 4.20 | [-1.14, 3.14] |
| rasmalai | `elaichi` | b5eaa6f4b54ff1610256acde50cd9051e8ddbf7b | 13.55 | [-1.14, 3.14] |
| rasmalai | `elaichi` | ff79728ca5e77eb6ebdfd011335408e1bb9c40bd | 7.29 | [-1.14, 3.14] |
| rasmalai | `paani` | 37d645d1e1a7425e2a3be14bdf76bb8a789c95fc | 2000.00 | [33.21, 1516.07] |
| rasmalai | `paani` | 9f96c751fba053714c889762df0d6760272d3c35 | 2000.00 | [33.21, 1516.07] |
| rasmalai | `pista` | ff79728ca5e77eb6ebdfd011335408e1bb9c40bd | 17.50 | [-1.62, 16.57] |
| seviyan | `badam` | a23797bcf7fd1371cdabbcfb28842d7d056bd39a | 60.00 | [0.52, 27.14] |
| seviyan | `cheeni` | 3c23d320942aed1dcd8409916d3694ca5330a18a | 199.99 | [-24.48, 179.69] |
| seviyan | `cheeni` | 4c0e1f25510d9cef7b64a433c2631a230a4f8ccb | 199.99 | [-24.48, 179.69] |
| seviyan | `cheeni` | 7f0f126a85cb0fe0d7db639da5f25c7f87b58ecb | 208.32 | [-24.48, 179.69] |
| seviyan | `elaichi` | 763f110bb2a6f369873f7585a99f398453a6fba2 | 4.20 | [-0.64, 2.83] |
| seviyan | `kaju` | 1b702fa1029f879baf93930931050c77c94dd9e7 | 7.81 | [10.15, 21.75] |
| seviyan | `kaju` | 3c23d320942aed1dcd8409916d3694ca5330a18a | 6.00 | [10.15, 21.75] |
| seviyan | `kaju` | 4a2fc2707d07fc81154df3a25fe0d2906cbe63de | 7.81 | [10.15, 21.75] |
| seviyan | `kaju` | 7d373f6562c2ab62e2c649ab3e5c9ddaac01e4d2 | 34.80 | [10.15, 21.75] |
| seviyan | `kaju` | a23797bcf7fd1371cdabbcfb28842d7d056bd39a | 58.00 | [10.15, 21.75] |
| seviyan | `kishmish` | 7d373f6562c2ab62e2c649ab3e5c9ddaac01e4d2 | 37.50 | [-9.57, 35.74] |
| seviyan | `paani` | f004e7a8491250d700e8178b9fb1d23a5ea23801 | 166.67 | [276.67, 610.00] |
| seviyan | `seviyan` | 1e02164c0bdcad4dc0358d1c981c2c6ab8caf57a | 200.00 | [-26.00, 182.00] |
| seviyan | `seviyan` | 2853b6ceb075867d9c9690b505c45f00f55d0eca | 900.00 | [-26.00, 182.00] |
| seviyan | `seviyan` | 7f0f126a85cb0fe0d7db639da5f25c7f87b58ecb | 225.00 | [-26.00, 182.00] |
| shrikhand | `badam` | 3a042a3b9d0cf993d4b1ba127565b32984d16422 | 141.18 | [-28.66, 90.53] |
| shrikhand | `badam` | f6bfb505ece823af3d14b77eb39a3fe94fc9b8d9 | 109.80 | [-28.66, 90.53] |
| shrikhand | `cheeni` | 40a5afe21cd88fd5d699bca7158963b07b5ce4ac | 816.96 | [-50.01, 350.01] |
| shrikhand | `cheeni` | eab2864f090a1b2e8da5dda4a3e65368d8b3b23b | 408.48 | [-50.01, 350.01] |
| shrikhand | `doodh` | a0c82938b52119f1e53e34e378e16fa399fd578a | 3901.25 | [13.73, 57.12] |
| shrikhand | `elaichi` | 3a042a3b9d0cf993d4b1ba127565b32984d16422 | 4.12 | [-0.56, 3.73] |
| shrikhand | `elaichi` | 59b318d63f47608f46952add63f74b7a276e0d38 | 4.20 | [-0.56, 3.73] |
| shrikhand | `pista` | 3eb4d2bb6ad8486cd63a829edfcfed5435ae177d | 7.70 | [13.59, 17.34] |
| shrikhand | `pista` | 9ea51be3cfb2d34756fc5ccb929aec1b31d8387b | 21.00 | [13.59, 17.34] |
| sooji halwa | `cheeni` | 0811cffd3a5f20c287d84a424da804a97eb80e9e | 2499.78 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | 39153e63c4c8c1495ad4c0a902169c6532b29a7d | 2499.78 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | 8f42db2e57ccfa5e82724190a13ed48e8526c7ec | 78.12 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | 8f7f7631e836ff7cf657ccb2ac39a2290cc47d63 | 1874.83 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | 9cc938e0b584332f2388b4792ec57df9ad51a2db | 2499.78 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | A00099 | 1874.83 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | aa382aa5c897589794dcb7b3f9b0ca4d3ab36c69 | 2499.78 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | b80bb220c2132a0f371af0250494f9c4d9e8e139 | 1874.83 | [468.71, 1718.60] |
| sooji halwa | `cheeni` | ff448c7a6dcfe4a7a93a9fce24a30499410bf037 | 1874.83 | [468.71, 1718.60] |
| sooji halwa | `doodh` | 77cda77d3d1b0dc7d4df6537c661cf5d365cc0be | 7499.63 | [-1031.20, 5718.46] |
| sooji halwa | `doodh` | A00099 | 8999.55 | [-1031.20, 5718.46] |
| sooji halwa | `kaju` | 59b8fb5cb09be4e33c1336966129924cdceddb98 | 235.71 | [16.87, 221.86] |
| sooji halwa | `kishmish` | 6ef11614ee9f1b3661851f59a8b04e81a589ab4a | 234.36 | [-26.85, 203.60] |
| sooji halwa | `kishmish` | 956f160da8cea45f0c3f82a490c85e5d482a1fc7 | 234.36 | [-26.85, 203.60] |
| sooji halwa | `kishmish` | cbafbfb25c404c0e13b510b52b6ab75727bfeec5 | 234.36 | [-26.85, 203.60] |
| sooji halwa | `paani` | 0bf7beec9f351801bb14e63d113c2bdd3e5f186b | 749.96 | [749.96, 6749.66] |
| sooji halwa | `paani` | 9cc938e0b584332f2388b4792ec57df9ad51a2db | 16499.18 | [749.96, 6749.66] |
| sooji halwa | `paani` | A10043 | 749.96 | [749.96, 6749.66] |
| sooji halwa | `paani` | b8cab15c7a4c105e34adba047a4d11b802db47ec | 7499.63 | [749.96, 6749.66] |
| til laddu | `elaichi` | 7ff413ac14eacf87d9a6317ac2a73094f2d391f6 | 21.00 | [-6.64, 20.78] |
| til laddu | `ghee` | de90a8080330855a20f6fe12bca664dfef03f738 | 189.58 | [-31.91, 137.45] |
| til laddu | `ghee` | e0be3c017a9fbbbee69244ca15a8194048a39bbc | 182.00 | [-31.91, 137.45] |
| til laddu | `gud` | 1045d036171393ac77fcfa3fe5061db8be3f2437 | 2500.00 | [-312.50, 2187.50] |
| til laddu | `gud` | 25b051bd19767de7cecbf20832f3eb1f36afd6c1 | 2500.00 | [-312.50, 2187.50] |
