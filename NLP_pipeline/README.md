# Pinch-to-Gram NLP Pipeline

> **Final deployment note:** In the live Winter Hacks deployment (`ap-southeast-2`), Amazon Transcribe and Amazon Bedrock were replaced by **Groq** (`whisper-large-v3` for audio transcription, Groq Vision for frame cues, and Groq chat models for frontend refinement). The handlers in this folder are deployed as `andaaz-detect-agent` and `andaaz-compose-agent`.

See [featureUpdate.md](featureUpdate.md) for the current capability and safety summary.

Deterministic, AWS-Lambda-friendly transcript-to-recipe pipeline for the
gajar ka halwa prototype and other dishes.

## Public functions

```python
from andaaz_nlp import build_ml_request, build_recipe
from mock_ml import mock_ml_response

request = build_ml_request(transcript, dish_hint=None)
response = mock_ml_response(request)
recipe = build_recipe(request, response)
```

`build_ml_request()` accepts a transcript string or timestamped sentence objects:
`{"text": "...", "timestamp_sec": 42.5}`. JSON Schema validation is automatic.
Every vague item includes its ingredient, raw transcript phrase, ML `vague_word`,
category, and unique occurrence ID. Repeated additions of the same ingredient
remain separate, and each prediction is matched back to its own transcript line
and phrase. The final recipe keeps the transcript's original step lines and
replaces grounded vague phrases with compact predicted ranges when available.

An optional legacy structured extractor adapter is kept in the repository (replaced by Groq in the live deployment):

```python
from llm_extractor import bedrock_call_model, build_ml_request_llm

call_model = bedrock_call_model(model_id="your-bedrock-model-id", region="us-east-1")
request = build_ml_request_llm(transcript, call_model)
```

It validates model output, preserves transcript-grounded phrases and timestamps,
and falls back to the regex extractor with a warning if extraction fails. The
Bedrock adapter imports `boto3` only when used; install it with
`python3 -m pip install -e ".[bedrock]"`.

## Setup

Requires Python 3.10+.

```bash
python3 -m pip install -e .
python3 -m pytest -q
python3 evaluation/run_evaluation.py
```

## AWS NLP handlers (deployed as `andaaz-detect-agent` and `andaaz-compose-agent`)

The NLP package starts with the **Groq Whisper transcript JSON output** written by `andaaz-transcribe` (Amazon Transcribe did not work for our Hinglish audio and was replaced by Groq `whisper-large-v3`). It does
not upload videos, create AWS resources, or deploy Lambdas. The `andaaz-transcribe`
Lambda writes `transcripts/{jobId}.json` (and passes transcript fields in state)
before `detect-agent` runs.

| Workflow task | Handler string | Environment | Suggested timeout / memory |
|---|---|---|---|
| Detect agent | `handlers.detect_handler.lambda_handler` | `S3_BUCKET`, `JOBS_TABLE` (default `RecipesAndJobs`), `EXTRACTOR=regex` | 120 sec / 1024 MB |
| Compose agent | `handlers.compose_handler.lambda_handler` | `S3_BUCKET`, `JOBS_TABLE` (default `RecipesAndJobs`) | 30 sec / 512 MB |
| Transcribe | Owned outside this NLP package (`andaaz-transcribe`) | Uses Groq `whisper-large-v3` and writes `transcripts/{jobId}.json` | 120–150 sec / 512 MB |

The Lambda execution role must provide the required S3 and DynamoDB permissions. Build the Python 3.12 x86_64 deployment zip with:

```bash
python3 build_lambda.py
```

The handlers keep the ML contract unchanged: impute must return
`{request_id, results:[{id, grams:{low,mid,high}|null, confidence, method,
n_recipes}], warnings}` with exactly one result per vague-item ID. The real
response shape was confirmed by the ML teammate; no response normalizer is
used. Request occurrence annotation fields are optional additions intended for
ML budget-sharing support.

Run the local mock pipeline with:

```bash
python3 tools/run_local.py path/to/transcript.txt
```

Deployment handoff details and open confirmations are in
[docs/requests_to_others.md](docs/requests_to_others.md); the persisted recipe
contract example is [docs/final_recipe_example.json](docs/final_recipe_example.json).

## Contracts

The agreed contracts are stored in `schemas/`:

- `ml_request.schema.json`
- `ml_response.schema.json`
- `final_recipe.schema.json`

Shared ingredient names and the existing fields must not change without agreement
with the ML and backend teammates. Canonical names include `gajar`, `ghee`,
`doodh`, `cheeni`, `namak`, `aloo`, `pyaaz`, `tamatar`, `paneer`, `atta`, and
`besan`.

The NLP dish catalogue and anchors are aligned to the ML branch's 29 statistical
dishes:

| ML dish | Anchor ingredient |
|---|---|
| `atta halwa` | `atta` |
| `atta pinni` | `atta` |
| `badam halwa` | `badam` |
| `balushahi` | `maida` |
| `basundi` | `doodh` |
| `besan laddu` | `besan` |
| `chhena poda` | `paneer` |
| `gajar ka halwa` | `gajar` |
| `ghevar` | `maida` |
| `gulab jamun` | `khoya` |
| `jalebi` | `maida` |
| `kaju katli` | `kaju` |
| `kalakand` | `doodh` |
| `kheer` | `doodh` |
| `lauki ka halwa` | `lauki` |
| `mishti doi` | `doodh` |
| `moong dal halwa` | `moong_dal` |
| `motichoor laddu` | `besan` |
| `mysore pak` | `besan` |
| `nariyal laddu` | `nariyal` |
| `payasam` | `doodh` |
| `phirni` | `doodh` |
| `rabri` | `doodh` |
| `rasgulla` | `doodh` |
| `rasmalai` | `doodh` |
| `seviyan` | `doodh` |
| `shrikhand` | `dahi` |
| `sooji halwa` | `sooji` |
| `til laddu` | `til` |

Specific dish names are matched before generic `halwa` or `dal` wording. The
ML branch's `data_cleaning/data/ingredient_aliases.csv` is an ingredient alias
table (`canonical,alias`), not a dish-alias table. Those ingredient spellings
are represented in `INGREDIENT_ALIASES`; dish-name variants are maintained
separately in `DISH_HINTS`. The NLP package uses a vendored snapshot in
[ingredient_aliases.csv](ingredient_aliases.csv); refresh it when the ML branch
updates its alias table.

The request is occurrence-level: the same ingredient name may appear multiple
times. Consumers must correlate ML results by each item's unique `id`, not by
ingredient name. `occurrence_id` links known or vague additions to the matching
recipe ingredient and transcript span. The ML and backend adapters must support
these fields before this contract change is used end to end.

### Vague phrases currently recognized

The ML branch's `data_cleaning/out/vague_word_lookup.csv` defines the quantitative
labels below. Percentiles are positions in dish-and-ingredient statistics per
1 kg of the configured anchor, not fixed gram amounts.

| ML lookup phrase(s) | Label / category | ML quantity mapping |
|---|---|---|
| `thoda sa`, `zara sa` | low / range | p25 (0.25), scaled by anchor |
| `andaaz se`, `theek-thaak` | mid / range | p50 (0.50), scaled by anchor |
| `bahut sara`, `khub` | high / range | p75 (0.75), scaled by anchor |
| `chutki bhar` | pinch / fixed | 0.5 g |
| `barik sa`, `gul jaaye` | texture / texture | No numeric amount |

The NLP also recognizes aliases such as `thoda`, `jitna chahiye`, `zyada`, and
Devanagari equivalents, and maps the low/mid/high aliases through their matching
percentile levels. `ek mutthi` and `swaad anusaar` have no numeric rule in the
ML lookup and remain unresolved. The NLP Lambda contract path maps by
`vague_level`, so exact wording variants at the same level share a percentile.

## Mock ML

`mock_ml.py` provides fixed dish-independent ranges for local tests. Replace
calls to `mock_ml_response()` with the real ML function once it is available.
No recipe number is generated by an LLM: it is inserted only from a validated
ML response or from the transcript's exact quantity.

## Evaluation

Labelled cases live in `evaluation/labelled.json`.

| Test transcript | Dish | Extraction | Request valid | Recipe fidelity |
|---|---|---|---|---|
| gajar-halwa | True | True | True | True |
| dal | True | True | True | True |
| aloo-sabzi | True | True | True | True |

- Dish accuracy: 100%
- Exact/vague extraction split: 100%
- Request schema first try: 100%
- Recipe fidelity: 100%

These are small hand-labelled demo cases, not a production accuracy claim.

## Known limits

- Transcript extraction is rule-based; ambiguous Hindi/Roman variants and new
  ingredients need lexicon additions.
- Plain transcripts without timestamps use `0.0`; timestamped sentence input is
  required for useful cook-along timing.
- Unit conversion uses the brief's approximate densities.
- The request now preserves each ingredient addition separately. The real ML
  adapter must return one result per `to_quantify` item ID, including when
  several items have the same ingredient name.
- The structured extractor adapter for Amazon Bedrock is legacy code only; the live deployment replaced Bedrock with Groq. The regex path runs without AWS model access.
- Dish-specific ML statistics are limited to the supported dishes and
  ingredient combinations available in the ML branch.
