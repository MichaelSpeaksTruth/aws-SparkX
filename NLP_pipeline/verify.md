# Verification

## 1. Implemented

- Added JSON Schema contracts for ML request, ML response, and final recipe.
- Added canonical lexicon and unit/density conversion rules.
- Added `build_ml_request()` and `build_recipe()` as stateless public functions.
- Added transcript cleaning, dish hint/keyword identification, exact/vague
  extraction, anchor selection, warnings, and timestamp preservation.
- Added `mock_ml_response()` and 3 hand-labelled evaluation cases.
- Added README setup, interfaces, metrics, and limits.

## 2. Validation

Commands run:

- `python3 evaluation/run_evaluation.py`
- `python3 -m pytest -q`

Measured:

- 3/3 dish labels correct (100%)
- 3/3 exact-vague split cases correct (100%)
- 3/3 ML requests passed the schema on the first try (100%)
- 3/3 recipe outputs preserved cook wording and remained traceable (100%)
- Focused tests cover Gajar ka Halwa end-to-end, unresolved values, and mismatched
  response IDs.

## 3. Known remaining risks

- Regex extraction may miss unseen Hinglish/Devanagari variants.
- Plain-text timestamps default to `0.0`.
- Mock ranges are fixed placeholders until the ML teammate provides the real
  function or endpoint.
