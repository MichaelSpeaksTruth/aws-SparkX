# Pinch-to-Gram

Pinch-to-Gram converts Hinglish cooking videos into structured recipes with statistically imputed gram ranges. Spoken cooking instructions often use vague phrases such as "thoda sa", "andaaz se", "chutki bhar", and "bahut sara". The system transcribes the audio, detects dish and ingredient mentions, scales vague quantities against a reference ingredient weight, adds optional visual cues from sampled video frames, and publishes a JSON recipe for the web interface.

Built by team SparkX. HTTP requests use the header `User-Agent: pinch-to-gram/1.0`, and the web interface uses the browser title `SparkX : Pinch-to-Gram`.

| Property | Value |
|---|---|
| Product name | Pinch-to-Gram (`pinch-to-gram/1.0`) |
| Team | SparkX |
| Live frontend URL | https://aws-sparkx.amplify.app |
| Frontend framework | Next.js 15 (App Router, `output: "standalone"` on AWS Amplify) |
| AWS Region | `ap-southeast-2` |
| S3 media bucket | `andaaz-se-media` |
| Step Functions state machine | `andaaz-pipeline` (IAM role: `andaaz-se-sfn-role`) |
| State machine ARN pattern | `arn:aws:states:ap-southeast-2:<account-id>:stateMachine:andaaz-pipeline` |
| Primary DynamoDB tables | `RecipesAndJobs`, `DishIngredientStats`, `VagueWordLookup` |

## System Architecture and Pipeline Flow

The application uses an event-driven serverless workflow on AWS. A user uploads a video or audio file directly to Amazon S3 via a presigned URL. The upload starts the `andaaz-pipeline` Step Functions state machine, which updates job status in DynamoDB table `RecipesAndJobs` as each stage runs.

```text
Browser (Next.js on AWS Amplify)
    |
    | 1. POST /upload-url  -> receives { jobId, uploadUrl }
    | 2. PUT uploadUrl     -> uploads raw-videos/<jobId>/<filename>.mp4 to S3
    | 3. GET /recipe/:id   -> polls DynamoDB status every 3 seconds
    v
Amazon S3 (andaaz-se-media)
    |  Object created: raw-videos/<jobId>/<filename>.mp4
    v
AWS Step Functions: andaaz-pipeline (role: andaaz-se-sfn-role)
    |
    +--> [1] Transcribe (Lambda: andaaz-transcribe)
    |        Calls Groq Whisper (whisper-large-v3-turbo, verbose_json)
    |        Writes s3://andaaz-se-media/transcripts/<jobId>.json
    |        ResultPath: $.transcribe | Catch -> MarkFailed
    |
    +--> [2] DetectAgent (Lambda: andaaz-detect-agent)
    |        Reads inline transcript/segments or S3 transcript JSON
    |        Extracts ml_request via AWS Bedrock (regex fallback)
    |        Writes transcripts/<jobId>.ml_request.json
    |        ResultPath: $.ml_request | Catch -> MarkFailed
    |
    +--> [3] Impute (Lambda: andaaz-impute)
    |        Reads DishIngredientStats and VagueWordLookup in DynamoDB
    |        Computes interpolated gram ranges and confidence scores
    |        ResultPath: $.ml_response | Catch -> MarkFailed
    |
    +--> [4] FrameSampler (Lambda: andaaz-frame-sampler)
    |        Samples frames with ffmpeg and describes cues via Bedrock
    |        ResultPath: $.visual | Catch -> $.visual (continue)
    |
    +--> [5] ComposeAgent (Lambda: andaaz-compose-agent)
    |        Validates final recipe, writes final-recipes/<jobId>.json
    |        Updates RecipesAndJobs status to COMPLETED
    |        End: true | Catch -> MarkFailed
    |
    +--> [6] MarkFailed (DynamoDB updateItem on RecipesAndJobs)
             Sets status = FAILED using jobId parsed from $.detail.object.key
```

### Internal Decision and Fallback Flow

```text
Step Functions Input (raw-videos/<jobId>/<file>.mp4)
    |
    v
[andaaz-transcribe]
    |-- Downloads media from S3 to /tmp
    |-- POST https://api.groq.com/openai/v1/audio/transcriptions
    |   (User-Agent: pinch-to-gram/1.0, timeout=120s, Hinglish prompt)
    |-- Writes s3://<bucket>/transcripts/<jobId>.json
    |-- Returns { jobId, bucket, key, transcript, segments, language }
    v
[andaaz-detect-agent]
    |-- Inline transcript/segments present?
    |     |-- YES --> Parse segments (start/end or t_start/t_end)
    |     |-- NO  --> Fallback: GetObject s3://<bucket>/transcripts/<jobId>.json
    |-- Bedrock LLM extraction (EXTRACTOR=auto|llm)
    |     |-- Valid model response --> Structured ml_request
    |     |-- ValidationException / error --> Regex fallback (build_ml_request)
    |-- Payload < 200 KB? --> Write transcripts/<jobId>.ml_request.json
    v
[andaaz-impute]
    |-- Unwrap nested Step Functions payload
    |-- anchor.quantity_g > 0?
    |     |-- YES --> Use stated anchor weight
    |     |-- NO  --> Default anchor to 500.0 g (log warning)
    |-- Lookup DishIngredientStats + VagueWordLookup in DynamoDB
    v
[andaaz-frame-sampler] --(on error)--> Catch to $.visual and continue
    |
    v
[andaaz-compose-agent]
    |-- Map $.transcribe.jobId, $.transcribe.bucket, $.transcribe.key
    |-- Write final-recipes/<jobId>.json and set RecipesAndJobs status=COMPLETED
```

### Step Functions States (`andaaz-pipeline`)

| Order | State Name | Resource / Lambda | Handler and Runtime | ResultPath | Error Handling |
|---|---|---|---|---|---|
| 1 | `Transcribe` | `andaaz-transcribe` | Python 3.12, zero external dependencies (not committed in this repo) | `$.transcribe` | Catch to `MarkFailed` |
| 2 | `DetectAgent` | `andaaz-detect-agent` | `handlers/detect_handler.py` (`handlers.detect_handler.lambda_handler`), Python 3.12 | `$.ml_request` | Catch to `MarkFailed` |
| 3 | `Impute` | `andaaz-impute` | `impute_handler.py` (repo source: `data_cleaning/src/lambda_impute/handler.py`), Python 3.12. Deployed `impute_handler.py` applies a `500.0` g fallback on missing or non-positive `anchor.quantity_g` values, whereas the repository copy raises `ValueError` on Contract C `anchor.quantity_g <= 0`. | `$.ml_response` | Catch to `MarkFailed` |
| 4 | `FrameSampler` | `andaaz-frame-sampler` | Repo source: `data_cleaning/src/frame_sampler/handler.py`, Python 3.12 | `$.visual` | Catch to `$.visual`, then continue to `ComposeAgent` |
| 5 | `ComposeAgent` | `andaaz-compose-agent` | `handlers/compose_handler.py` (`handlers.compose_handler.lambda_handler`), Python 3.12 | Default (`End: true`) | Catch to `MarkFailed` |
| 6 | `MarkFailed` | DynamoDB `updateItem` | Targets `RecipesAndJobs` (`status = FAILED`) using `jobId` parsed from `$.detail.object.key` | Terminal | None |

In `ComposeAgent`, the Step Functions `Parameters` block maps fields from prior states as follows:

- `job.jobId.$`: `$.transcribe.jobId`
- `job.bucket.$`: `$.transcribe.bucket`
- `job.key.$`: `$.transcribe.key`
- `ml_request.$`: `$.ml_request`
- `ml_response.$`: `$.ml_response`
- `visual.$`: `$.visual`

### S3 Prefixes (`andaaz-se-media`)

| Prefix | Producer | Purpose |
|---|---|---|
| `raw-videos/<jobId>/<filename>.mp4` | Frontend presigned PUT | Stores uploaded cooking video or audio media. |
| `transcripts/<jobId>.json` | `andaaz-transcribe` | Stores Groq Whisper verbose JSON transcript and segments. |
| `transcripts/<jobId>.ml_request.json` | `andaaz-detect-agent` | Persists validated NLP `ml_request` payload. |
| `frames/<jobId>/frame_XX.jpg` | `andaaz-frame-sampler` | Stores extracted JPEG frames when ffmpeg and S3 succeed. |
| `final-recipes/<jobId>.json` | `andaaz-compose-agent` | Persists the final validated recipe JSON document. |

### DynamoDB Tables

| Table Name | Primary Key | Stored Attributes |
|---|---|---|
| `RecipesAndJobs` | `jobId` (partition key) | Job status (`TRANSCRIBING`, `DETECTING`, `IMPUTING`, `SAMPLING_FRAMES`, `COMPOSING`, `COMPLETED`, `FAILED`), `updatedAt`, `completedAt`, `error`, and final recipe fields (`title`, `dish`, `anchor`, `ingredients`, `ingredient_totals`, `steps`, `notes`, `warnings`). |
| `DishIngredientStats` | `dish` (partition key), `ingredient` (sort key) | `p25_per_kg`, `median_per_kg`, `p75_per_kg`, `n_recipes`. |
| `VagueWordLookup` | `vague_word` (partition key) | `category`, `percentile_position`, `fixed_amount`, `fixed_unit`. |

## Repository Structure

```text
aws-SparkX/
├── .gitignore                              Excludes virtualenvs, secrets, build output, node_modules, and NLP_pipeline/ingredient_aliases.csv.
├── LICENSE                                 MIT License for Pinch-to-Gram (SparkX).
├── README.md                               Primary project and architecture documentation.
├── LOCAL_SETUP_AND_TESTING.md              Offline and AWS verification guide.
│
├── NLP_pipeline/
│   ├── README.md                           NLP module documentation and 29-dish catalog.
│   ├── featureUpdate.md                    Summary of NLP extraction capabilities and limits.
│   ├── verify.md                           Verification notes for the NLP module.
│   ├── pyproject.toml                      Package metadata (Python 3.10+, jsonschema>=4.20, optional boto3).
│   ├── requirements.txt                    Lambda runtime dependency list (jsonschema>=4.20).
│   ├── build_lambda.py                     Builds Python 3.12 manylinux2014_x86_64 zip (dist/andaaz-nlp.zip).
│   ├── andaaz_nlp.py                       Deterministic Hinglish regex parser, unit conversion, schema validation, and recipe builder.
│   ├── llm_extractor.py                    Grounded Bedrock extraction wrapper with regex fallback and occurrence annotation.
│   ├── lexicon.json                        Base lexicon rules for NLP parsing.
│   ├── mock_ml.py                          Local mock implementation of ml_response for offline tests.
│   ├── handlers/
│   │   ├── __init__.py                     Package marker.
│   │   ├── common.py                       Shared env, S3, DynamoDB, Bedrock, Decimal encoding, and logging helpers.
│   │   ├── detect_handler.py               Lambda handler for DetectAgent (transcript load, extraction, 200 KB check, S3 write).
│   │   └── compose_handler.py              Lambda handler for ComposeAgent (ID matching, visual cue attach, S3 and DynamoDB write).
│   ├── prompts/
│   │   └── extract_recipe.md               System prompt template for structured Bedrock extraction.
│   ├── schemas/
│   │   ├── ml_request.schema.json          JSON Schema Draft 2020-12 contract for DetectAgent output.
│   │   ├── ml_response.schema.json         JSON Schema Draft 2020-12 contract for Impute output.
│   │   └── final_recipe.schema.json        JSON Schema Draft 2020-12 contract for final composed recipe.
│   ├── evaluation/
│   │   ├── __init__.py                     Package marker.
│   │   ├── labelled.json                   Hand-labelled evaluation cases (gajar ka halwa, dal, aloo sabzi).
│   │   └── run_evaluation.py               CLI runner for labelled NLP evaluation.
│   ├── tests/
│   │   ├── test_pipeline.py                Unit tests for NLP parsing and recipe composition.
│   │   └── test_aws_handlers.py            Unit tests for DetectAgent and ComposeAgent with fake AWS clients.
│   ├── tools/
│   │   ├── run_local.py                    Runs mock transcript-to-recipe conversion from a local text file.
│   │   └── run_lambda_contract.py          Runs local detect-to-compose contract check with fake S3 and DynamoDB.
│   └── docs/
│       ├── final_recipe_example.json       Example persisted recipe output.
│       └── requests_to_others.md           Team integration notes across backend, ML, and frontend.
│
├── data_cleaning/
│   ├── readme.md                           Placeholder module readme.
│   ├── data/
│   │   ├── ingredient_aliases.csv          244 canonical-to-alias ingredient mappings (canonical, alias).
│   │   ├── raw/
│   │   │   ├── archanas_kitchen_sweets_over5_by_dish.csv   Raw scraped sweet recipe records.
│   │   │   ├── gajar_halwa_plus_other_sweets.csv           Raw multi-dish sweet recipe dataset.
│   │   │   ├── gajar_halwa_starter_raw.csv                 Starter subset of 24 gajar ka halwa recipes.
│   │   │   └── recipes_all.csv                             Combined raw recipe dataset.
│   │   └── real/
│   │       └── measured_amounts_template.csv               Template CSV for real-cook evaluation measurements.
│   ├── out/
│   │   ├── andaaz_se_data_pipeline_report.md               Methodology report for Phases 0 to 2.
│   │   ├── data_quality_report.md                          Phase 2 cleaning and anchor coverage report (29 dishes).
│   │   ├── dish_ingredient_stats.csv                       179 per-kg stat rows across 29 sweet dishes.
│   │   └── vague_word_lookup.csv                           9 vague-phrase rules (range, fixed, texture).
│   ├── src/
│   │   ├── __init__.py                     Package marker.
│   │   ├── units.py                        Unit parsing and density-based conversion to grams.
│   │   ├── clean.py                        Savory exclusion filter, alias mapping, and cleaning pipeline.
│   │   ├── stats.py                        Per-1-kg anchor normalization and Tukey 1.5x IQR percentile stats.
│   │   ├── vague_words.py                  Generator for out/vague_word_lookup.csv.
│   │   ├── calibrate.py                    Personal EMA multiplier update (clamped to [0.3, 3.0]).
│   │   ├── evaluate.py                     Accuracy evaluation script against measured real-cook amounts.
│   │   ├── lambda_impute/
│   │   │   ├── __init__.py                 Package marker.
│   │   │   ├── handler.py                  Imputation Lambda supporting Contract C and NLP ml_request schemas.
│   │   │   └── local_demo.py               Offline demo runner reading out/ CSV lookup files.
│   │   └── frame_sampler/
│   │       ├── __init__.py                 Package marker.
│   │       └── handler.py                  Frame extraction via ffmpeg and Bedrock Converse visual cues.
│   └── tests/
│       ├── test_phase1_units_clean.py      Tests for unit conversion and cleaning.
│       ├── test_phase2_stats.py            Tests for anchor normalization and percentile output.
│       ├── test_phase3_impute.py           Tests for imputation logic and lookup stores.
│       ├── test_phase5_calibrate.py        Tests for EMA calibration math.
│       ├── test_phase6_frame_sampler.py    Tests for frame sampling and fallback behavior.
│       ├── test_phase7_eval.py             Tests for accuracy evaluation utilities.
│       └── test_nlp_integration.py         End-to-end compatibility test with NLP schema payloads.
│
└── frontend/
    ├── README.md                           Frontend development and deployment notes.
    ├── .env.example                        Template defining NEXT_PUBLIC_API_URL and Groq refinement variables.
    ├── next.config.ts                      Sets output: "standalone" for AWS Amplify OpenNext.
    ├── package.json                        Next.js 15, React 19, Tailwind CSS v4, lucide-react, TypeScript 5.8.
    ├── package-lock.json                   Locked npm dependency tree.
    ├── postcss.config.mjs                  PostCSS configuration for Tailwind CSS v4.
    ├── tsconfig.json                       TypeScript compiler configuration.
    ├── public/fonts/                       Local Instrument Sans font (latin.woff2, font.css, OFL.txt).
    └── src/
        ├── app/
        │   ├── api/refine-recipe/route.ts  Server POST /api/refine-recipe handler calling Groq with fallback models.
        │   ├── globals.css                 Design tokens, font-face declaration, Devanagari print and motion rules.
        │   ├── layout.tsx                  Root layout, page title metadata, and Noto Sans Devanagari font link.
        │   └── page.tsx                    Main page hosting workspace and AWS pipeline summary.
        ├── components/
        │   ├── AndaazWorkspace.tsx         Two-column workspace, polling, Groq refinement state, and cache/abort control.
        │   ├── UploadPanel.tsx             Media picker, 25-minute guard, presigned upload, 6-stage tracker.
        │   ├── RecipeOutput.tsx            Refined multi-lingual recipe card, AI refinements drawer, copy/share/JSON modal.
        │   └── RecipePrintCard.tsx         Print layout for PDF export via window.print() (with Devanagari support).
        ├── data/
        │   └── demoRecipe.ts               Gajar ka Halwa raw sample, curated refined sample, and stage definitions.
        ├── lib/
        │   ├── api.ts                      Presigned upload, polling client, and normalizeRecipeResponse() schema adapter.
        │   ├── format.ts                   Null-safe scaling, MM:SS timestamps, weight formatting, provenance, and JSON export.
        │   ├── formatRecipeExport.ts       Refined gram scaling, servings, Copy/WhatsApp exporters, and raw aggregation.
        │   ├── refineRecipe.ts             localStorage cache (andaaz_refined_v3:*), API route caller, and raw fallback adapter.
        │   └── refineRecipePrompt.ts       Groq prompt, compact payload builder, model fallback, and visual-cue backfill.
        └── types/
            └── recipe.ts                   TypeScript interfaces for raw backend and Groq-refined multi-lingual schemas.
```

Note: `data_cleaning/` currently has tracked `.pyc` files under `__pycache__/` from earlier commits. Add no new bytecode files to commits; `.gitignore` already excludes them.

## Module Documentation

### 1. Transcription Service (`andaaz-transcribe`, Deployed Outside This Repository)

The `andaaz-transcribe` Lambda runs first in `andaaz-pipeline`. It is deployed directly in AWS Lambda on Python 3.12 with zero external dependencies and is not stored in this repository.

- Calls the Groq Whisper API using model `whisper-large-v3-turbo` and `response_format=verbose_json`.
- Sends a Hinglish domain prompt containing terms such as `gajar`, `halwa`, `ghee`, `elaichi`, `chutki`, `thoda sa`, `swaad anusaar`, `katori`, `tadka`, `jeera`, `haldi`, and `namak`.
- Sends `User-Agent: pinch-to-gram/1.0` to avoid Cloudflare HTTP 403 blocks on default Python HTTP client headers.
- Auto-detection note: Groq Whisper (`whisper-large-v3-turbo`) can auto-detect `language: "Urdu"` and output mixed Devanagari, Nastaliq, and Latin scripts on Hinglish cooking audio.
- Uploads the transcript JSON to `s3://<bucket>/transcripts/<jobId>.json`.
- Returns `jobId`, `bucket`, `key`, `transcript`, `transcript_s3_uri`, `segments`, and `language` under `ResultPath: $.transcribe`.

#### Why Groq Whisper (`whisper-large-v3-turbo`) Replaced Amazon Transcribe

- **Code-switching and script handling:** Standard monolingual speech recognition treats Hindi and English as separate languages. Hinglish cooking audio switches mid-sentence between Hindi, English, and culinary loanwords (for example: "half cup chini", "gajar ko cover karein", "dhimi aach pe"). Whisper `whisper-large-v3-turbo` handles multilingual code-switching in a single pass and accepts a custom Hinglish domain prompt (`gajar, halwa, ghee, elaichi, chutki, thoda sa, swaad anusaar, katori, tadka, jeera, haldi, namak`).
- **Synchronous latency vs. async batch jobs:** Amazon Transcribe batch jobs require creating an asynchronous job, polling for completion, and downloading output JSON from S3. Groq Whisper returns `verbose_json` with segment timestamps synchronously in a single HTTP POST call, allowing `andaaz-pipeline` to complete end-to-end in about 15 seconds on short clips.
- **Free-tier budget and cost:** Eligible new AWS accounts receive 60 minutes per month of Amazon Transcribe for the first 12 months (15-second minimum per request). Groq Whisper provides a recurring rate-limited free tier for prototyping and costs $0.04 per audio hour on the paid Developer plan for `whisper-large-v3-turbo`.

### 2. NLP Pipeline (`NLP_pipeline/`)

The NLP module converts Hindi, Hinglish, and English transcript lines into a validated `ml_request` object and later combines `ml_request`, `ml_response`, and optional `visual` cues into a validated `final_recipe`.

- **Dish and anchor detection (`andaaz_nlp.py`):** Recognizes all 29 dishes from the statistical dataset before generic terms such as `halwa` or `dal`. Loads canonical ingredient aliases from `NLP_pipeline/ingredient_aliases.csv` (which is ignored by `.gitignore` and must be copied from `data_cleaning/data/ingredient_aliases.csv` before running locally or packaging).
- **Occurrence-level extraction:** Preserves every addition of an ingredient as a separate occurrence with its own `occurrence_id`, `chunk_index`, `source_span`, and `ingredient_span`. Each vague addition receives a unique `id` in `to_quantify[]` along with normalized `vague_level`, `vague_word`, `category`, and optional `occurrence`, `occurrences`, and `stated_other_grams` fields.
- **Structured LLM extraction (`llm_extractor.py`):** Uses AWS Bedrock via `boto3` when `EXTRACTOR=llm`, or when `EXTRACTOR=auto` and `BEDROCK_MODEL_ID` is set. Validates model output against `EXTRACTION_SCHEMA`, verifies phrases against the original transcript text, and falls back to `build_ml_request` (regex mode) if extraction fails.
- **DetectAgent (`handlers/detect_handler.py`):** Updates job status to `DETECTING`, loads transcript text and timestamps inline or from S3, validates the `ml_request` against `schemas/ml_request.schema.json`, enforces the 200 KB Step Functions payload limit, writes `transcripts/<jobId>.ml_request.json` to S3, and returns the request JSON. The deployed Lambda also supports both `start`/`end` and `t_start`/`t_end` segment keys and unwraps nested Step Functions keys (`Payload`, `transcribe`, `transcript_result`, `transcribeResult`).
- **ComposeAgent (`handlers/compose_handler.py`):** Updates job status to `COMPOSING`, checks that `ml_response.request_id` and result IDs match `ml_request.to_quantify`, validates `ml_response` and `final_recipe`, attaches optional `visual_cue` and `frame_s3_uri` values, summarizes `ingredient_totals`, enforces the 200 KB limit, writes `final-recipes/<jobId>.json` to S3, updates `RecipesAndJobs` to `COMPLETED`, and returns `{"jobId": job_id, "status": "COMPLETED"}`.
- **No LLM-invented weights:** Numeric gram values come only from explicit transcript quantities or validated ML responses.
- **Input format and timestamp rule:** `build_ml_request()` accepts either a plain transcript string or timestamped sentence objects (`{"text": "...", "timestamp_sec": 42.5}`). Plain transcripts without timestamps default to `0.0`, so timestamped input is required for cook-along timing.
- **Correlation rule:** Consumers must correlate `ml_response` results by each item's unique `id`, never by ingredient name, because repeated additions of the same ingredient remain separate occurrences.
- **Alias vs. dish hint separation:** `INGREDIENT_ALIASES` (loaded from the vendored snapshot `NLP_pipeline/ingredient_aliases.csv`, originally from `data_cleaning/data/ingredient_aliases.csv`) maps ingredient spellings (`canonical,alias`). Dish-name variants are maintained separately in `DISH_HINTS`.

#### Supported Dishes and Anchor Ingredients (29 Statistical Dishes)

| ML Dish | Anchor Ingredient |
| --- | --- |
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

#### Hand-Labelled NLP Evaluation (Demo Cases)

| Test Transcript | Dish | Extraction | Request Valid | Recipe Fidelity |
| --- | --- | --- | --- | --- |
| gajar-halwa | True | True | True | True |
| dal | True | True | True | True |
| aloo-sabzi | True | True | True | True |

These results come from three small hand-labelled demo cases in `NLP_pipeline/evaluation/labelled.json` (100 percent across dish accuracy, exact/vague split, schema validity, and recipe fidelity). They are not a production accuracy claim.

### 3. Data Cleaning and Imputation (`data_cleaning/`)

This module builds statistical reference tables from raw sweet recipe CSVs and provides the runtime imputation and frame-sampling Lambda code.

- **Unit normalization (`src/units.py`):** Converts mass units (`g`, `kg`, `oz`, `lb`), volume units (`ml`, `l`, `cup` = 240 ml, `tbsp` = 15 ml, `tsp` = 5 ml) via ingredient densities, and supported piece counts into grams.
- **Cleaning (`src/clean.py`):** Removes savory false positives matched by keyword scraping, strips leading prep adjectives, maps ingredient spellings using `data/ingredient_aliases.csv`, and drops rows with unmapped ingredients or unsupported units.
- **Anchor scaling and statistics (`src/stats.py`):** Normalizes each ingredient per 1 kg (1000 g) of the dish anchor ingredient, applies Tukey `1.5 * IQR` outlier filtering, and outputs `p25_per_kg`, `median_per_kg`, `p75_per_kg`, and `n_recipes` for combinations with `n_recipes >= 5`. The exported `out/dish_ingredient_stats.csv` contains 179 rows across 29 dishes.
- **Vague word rules (`out/vague_word_lookup.csv`):** Contains 9 lookup rules:
  - Range (percentile positions): `thoda sa` (0.25), `zara sa` (0.25), `andaaz se` (0.50), `theek-thaak` (0.50), `bahut sara` (0.75), `khub` (0.75).
  - Fixed: `chutki bhar` (0.5 g).
  - Texture (no numeric weight): `barik sa`, `gul jaaye`.
- **Alias and unresolved phrase note:** NLP also recognizes aliases such as `thoda`, `jitna chahiye`, `zyada`, and Devanagari equivalents, mapping low/mid/high aliases through the same `vague_level` percentile positions. `ek mutthi` and `swaad anusaar` have no numeric rule in `data_cleaning/out/vague_word_lookup.csv` and remain `unresolved`.
- **Imputation handler (`src/lambda_impute/handler.py`, deployed as `andaaz-impute` / `impute_handler.py`):** Supports both Contract C (`items`, `quantities`) and NLP `ml_request` (`to_quantify`, `results`) schemas. Uses DynamoDB (`DynamoLookupStore`) in production and local CSV files (`CsvLookupStore`) when `USE_LOCAL_CSV=true`. Performs piecewise linear interpolation across `[p25, median, p75]`, computes confidence from sample size and IQR spread, applies family fallback (`halwa` to `gajar ka halwa` when exact dish stats are missing), supports per-user calibration multipliers, and supports repeated-ingredient budget splitting (`split_repeated=true`). In the deployed runtime, it also unwraps nested payloads (`Payload`, `detect_result`, `ml_request`, `result`) and defaults missing or non-positive `anchor.quantity_g` to `500.0` g.
- **Frame sampler (`src/frame_sampler/handler.py`):** Downloads the video from S3, extracts up to 10 JPEG frames at `t_end + 0.5 s` using `ffmpeg`, uploads frames to `frames/<jobId>/frame_XX.jpg`, and requests a one-sentence visual cue from Bedrock Converse. Errors never abort the audio pipeline; failed items receive `null` frame fields.

### 4. Web Frontend (`frontend/`)

The frontend is a Next.js 15 App Router application deployed to AWS Amplify using `output: "standalone"` for OpenNext compatibility.

- **Upload and duration guard (`UploadPanel.tsx`):** Accepts `.mp4`, `.webm`, `.mp3`, `.wav`, and `.m4a` files up to 25 minutes (1500 seconds), verified locally via an off-DOM media metadata probe before upload. Shows a native preview and a 6-stage progress rail (`UPLOADED`, `TRANSCRIBING`, `DETECTING`, `IMPUTING`, `SAMPLING_FRAMES`, `COMPOSING`).
- **API client and schema normalization (`src/lib/api.ts`):** Calls `POST {NEXT_PUBLIC_API_URL}/upload-url` (with null-response guard), uploads media directly to S3 with `PUT uploadUrl`, and polls `GET {NEXT_PUBLIC_API_URL}/recipe/{jobId}` every 3 seconds until status is `COMPLETED` or `FAILED`. Runs `normalizeRecipeResponse()` on every API response to map live `andaaz-compose-agent` fields (`title`/`dish.name`/`dish_name`, `anchor.grams`, `ingredients[].grams.{low,mid,high}`, `cook_said`, `flag_for_user`, `steps[].{order,timestamp_sec,text}`) into the UI shape while preserving legacy/demo fields.
- **Null-safe rendering and deduplicated summaries (`src/types/recipe.ts`, `src/lib/format.ts`, `RecipeOutput.tsx`, `RecipePrintCard.tsx`, `formatRecipeExport.ts`):** Supports both schemas, treats `anchor` as nullable (`RecipeAnchor | null`), filters null/undefined entries out of `ingredients`, `steps`, and `filled_items`, formats `timestamp_sec` as `MM:SS`, and scales both normalized (`weight_g`, `low_g`, `best_g`, `high_g`) and raw `grams` fields in `getScaledRecipeJson()`. Shares `aggregateIngredients()` across the UI summary table, PDF print card, and shopping list export (preferring backend `ingredient_totals` when numeric entries exist, otherwise summing resolved occurrences, preserving review flags and highest valid confidence, joining unique phrases, and showing an `xN` badge for merged rows). Uses `formatUnresolvedLabel()` to reserve `"To taste"` for unresolved seasonings while showing `"As needed (check video)"` for other unresolved ingredients (and `N/A` / `-` for missing metadata) instead of throwing runtime errors.
- **Groq multi-lingual refinement layer (`src/app/api/refine-recipe/route.ts`, `src/lib/refineRecipe.ts`, `src/lib/refineRecipePrompt.ts`):** Runs once per completed `jobId` and caches the result in `localStorage` under `andaaz_refined_v3:${jobId}` (`version: 3`). Prefers the server-side `/api/refine-recipe` route (`GROQ_API_KEY`, `max_tokens: 4096`, `temperature: 0.15`, model fallback `openai/gpt-oss-120b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-20b`), with optional client-side fallback via `NEXT_PUBLIC_GROQ_API_KEY` for static hosting. Repairs Whisper ASR drift/hallucinations, drops non-recipe chatter, removes negated ingredients, merges duplicate ingredient mentions into realistic `grams: { low, mid, high }` ranges, extracts detailed chronological steps from prep to garnish (typically 8–14 steps for 3–5 min recipes), preserves localized `visual_cue` values via `source_order` / timestamp matching, and enforces strictly separated `hinglish`, `english`, and `hindi` arrays with no silent Hinglish fallback on steps or chef tips. Validates step counts, cross-language parity, Devanagari Hindi script on all Hindi steps and chef tips (`isMostlyDevanagari()`), and Hinglish leaks in English (`>= 4` steps when `raw_steps.length >= 4`), retrying once with a stricter reminder before trying the next fallback model. Gracefully falls back to normalized raw backend data (`Using raw output` pill) when keys are missing or Groq errors.
- **Controls and exports (`RecipeOutput.tsx`, `RecipePrintCard.tsx`, `formatRecipeExport.ts`):** Language toggle (`Hinglish`, `English`, `Hindi`) switches title, ingredient names/notes, steps, visual cue labels, and chef tips immediately with zero extra API calls. Measured gram ranges and servings display at the base recipe scale (`1x`) across UI, exports, and PDF print cards (`Noto Sans Devanagari` loaded for crisp Hindi rendering). Includes a collapsible **AI Refinements Applied** drawer (`corrections_made`), **Re-refine** (cache bypass), **Copy Ingredients**, **Copy Recipe**, **WhatsApp** share link, **JSON** modal (**Refined** / **Raw backend** tabs), and **Download PDF**.

## Contributors and Module Ownership

Attribution lists verified real names only (no usernames or handles). Git history was cross-checked across all branches.

| Contributor | Module / Area | Key Files | Responsibilities |
|---|---|---|---|
| Anurag Kumar Verma | Team coordination, Step Functions orchestration, AWS integration, debugging, frontend null safety, documentation | `andaaz-pipeline` state machine, `frontend/src/types/recipe.ts`, `frontend/src/lib/format.ts`, `frontend/src/components/RecipeOutput.tsx`, `README.md`, `LOCAL_SETUP_AND_TESTING.md` | Coordinated task alignment and cross-module integration across the team to maintain a consistent technical direction, orchestrated `andaaz-pipeline`, debugged `andaaz-transcribe` Groq Whisper S3 persistence, resolved `DetectAgent` inline/nested transcript handling and Python 3.12 `referencing` compatibility, integrated `Impute` 500.0 g anchor fallback and payload unwrapping, fixed `ComposeAgent` Step Functions JSONPath mappings, implemented Amplify frontend null-safety fixes, and wrote project documentation. |
| Manish Kumar | NLP pipeline | `NLP_pipeline/andaaz_nlp.py`, `NLP_pipeline/llm_extractor.py`, `NLP_pipeline/handlers/detect_handler.py`, `NLP_pipeline/handlers/compose_handler.py`, `NLP_pipeline/schemas/`, `NLP_pipeline/evaluation/`, `NLP_pipeline/tests/` | Built the full Hinglish NLP pipeline, structured Bedrock LLM extractor with regex fallback, AWS `DetectAgent` and `ComposeAgent` Lambda handlers, JSON Schema contracts, and evaluation suite. |
| Rudransh Omar | ML / Data cleaning and statistical imputation | `data_cleaning/src/units.py`, `data_cleaning/src/clean.py`, `data_cleaning/src/stats.py`, `data_cleaning/src/vague_words.py`, `data_cleaning/src/lambda_impute/handler.py`, `data_cleaning/src/frame_sampler/handler.py`, `data_cleaning/out/*.csv` | Built the data cleaning pipeline, unit-to-gram normalization, per-kg statistical imputation model, CSV lookup tables, imputation Lambda handler, and ffmpeg/Bedrock frame sampler. |
| Souraneel Roy | AWS cloud integration | DynamoDB tables and AWS Bedrock integration | Collaborated on AWS DynamoDB and AWS Bedrock (Amazon Nova Lite) cloud integration. |

## Configuration and Environment Variables

| Variable | Component | Required | Default | Description |
|---|---|---|---|---|
| `GROQ_API_KEY` | `andaaz-transcribe` & `frontend/` (`/api/refine-recipe`) | Yes (for Whisper & server-side refinement) | None | API key for Groq Whisper (`whisper-large-v3-turbo`) transcription and frontend recipe refinement API route. |
| `GROQ_MODEL_ID` | `frontend/` (`/api/refine-recipe`) | No | `openai/gpt-oss-120b` | Preferred Groq chat model for recipe refinement (falls back to `qwen/qwen3.8-27b`, then `openai/gpt-oss-20b`). |
| `NEXT_PUBLIC_GROQ_API_KEY` | `frontend/` | No (static fallback only) | Empty | Optional browser-side fallback key only when deploying without Next.js API routes. Leave unset on SSR/standalone Amplify. |
| `NEXT_PUBLIC_GROQ_MODEL_ID` | `frontend/` | No | `openai/gpt-oss-120b` | Optional model override for the client-side static fallback path. |
| `JOBS_TABLE` | `andaaz-detect-agent`, `andaaz-impute`, `andaaz-compose-agent`, `andaaz-frame-sampler` | Recommended | `RecipesAndJobs` (NLP); empty string (data cleaning) | DynamoDB table name for job status transitions and recipe persistence. |
| `S3_BUCKET` | `andaaz-detect-agent`, `andaaz-compose-agent`, `andaaz-frame-sampler` | Yes (if not in event) | None | S3 bucket name (`andaaz-se-media`). |
| `EXTRACTOR` | `andaaz-detect-agent` | No | `auto` | Extraction mode: `auto`, `llm`, or `regex`. |
| `BEDROCK_MODEL_ID` | `andaaz-detect-agent`, `andaaz-frame-sampler` | When `EXTRACTOR=llm` or for vision cues | None | AWS Bedrock model identifier (for example, Amazon Nova Lite). |
| `STATS_TABLE` | `andaaz-impute` | No | `DishIngredientStats` | DynamoDB table storing per-kg dish and ingredient percentiles. |
| `VAGUE_TABLE` | `andaaz-impute` | No | `VagueWordLookup` | DynamoDB table storing vague phrase lookup rules. |
| `USE_LOCAL_CSV` | `andaaz-impute` | No | `false` | Set to `true` for offline runs against local CSV files in `data_cleaning/out/`. |
| `FRAMES_BUCKET` | `andaaz-frame-sampler` | No | Falls back to `S3_BUCKET`, then video bucket | Target S3 bucket for sampled JPEG frames. |
| `FRAMES_PREFIX` | `andaaz-frame-sampler` | No | `frames` | S3 key prefix for uploaded frames. |
| `FFMPEG_BIN` | `andaaz-frame-sampler` | No | `ffmpeg` on `PATH` or `/opt/bin/ffmpeg` | Path to the `ffmpeg` binary. |
| `NEXT_PUBLIC_API_URL` | `frontend/` | Yes (for live API) | Empty (demo mode) | Base URL of Amazon API Gateway with no trailing slash. |
| `NEXT_PUBLIC_API_BASE_URL` | `frontend/` | No | Empty | Fallback variable read by `frontend/src/lib/api.ts` if `NEXT_PUBLIC_API_URL` is unset. |

## Deployment Summary

### Lambda Packaging (Python 3.12)

- Package `NLP_pipeline/` for `linux/x86_64` Python 3.12 using `python NLP_pipeline/build_lambda.py`, which produces `NLP_pipeline/dist/andaaz-nlp.zip` for both `andaaz-detect-agent` and `andaaz-compose-agent`.
- Copy `data_cleaning/data/ingredient_aliases.csv` to `NLP_pipeline/ingredient_aliases.csv` before running `build_lambda.py`.
- Keep the Lambda runtime on **Python 3.12** so compiled `rpds-py` (`.so`) binaries load cleanly without import errors.
- Compatibility fix for `referencing`: On Python 3.12, newer `referencing` releases can pass `default=...` to `TypeVar(...)`, which raises `TypeError` (because `default` on `TypeVar` was introduced in Python 3.13). Pin `jsonschema==4.23.0`, `referencing==0.35.1`, and `rpds-py==0.20.1`, or remove `default=...` from `TypeVar(...)` calls in `referencing/typing.py` (line 22) and `referencing/_core.py` (line 598) inside the packaged zip.
- Package `andaaz-transcribe` with zero third-party dependencies, timeout of at least 120 to 150 seconds (because the handler uses `timeout=120` on the Groq HTTP call), and 512 MB memory.
- Recommended starting settings from `NLP_pipeline/README.md`: `andaaz-detect-agent` at 120 seconds / 1024 MB and `andaaz-compose-agent` at 30 seconds / 512 MB.

### Step Functions (`andaaz-pipeline`)

- Deploy the state machine in `ap-southeast-2` with execution role `andaaz-se-sfn-role`.
- Ensure `Transcribe` writes to `ResultPath: $.transcribe`, `DetectAgent` to `$.ml_request`, `Impute` to `$.ml_response`, and `FrameSampler` to `$.visual` with a `Catch` that preserves flow to `ComposeAgent`.
- Map `ComposeAgent` `Parameters` from `$.transcribe.jobId`, `$.transcribe.bucket`, `$.transcribe.key`, `$.ml_request`, `$.ml_response`, and `$.visual`.
- Route failures from `Transcribe`, `DetectAgent`, `Impute`, and `ComposeAgent` to `MarkFailed`.

The following Amazon States Language (ASL) snippet defines the `ComposeAgent` and `MarkFailed` states of `andaaz-pipeline`:

```json
{
  "ComposeAgent": {
    "Type": "Task",
    "Resource": "arn:aws:lambda:ap-southeast-2:<account-id>:function:andaaz-compose-agent",
    "Parameters": {
      "job": {
        "jobId.$": "$.transcribe.jobId",
        "bucket.$": "$.transcribe.bucket",
        "key.$": "$.transcribe.key"
      },
      "ml_request.$": "$.ml_request",
      "ml_response.$": "$.ml_response",
      "visual.$": "$.visual"
    },
    "Catch": [
      {
        "ErrorEquals": ["States.ALL"],
        "ResultPath": "$.error",
        "Next": "MarkFailed"
      }
    ],
    "End": true
  },
  "MarkFailed": {
    "Type": "Task",
    "Resource": "arn:aws:states:::dynamodb:updateItem",
    "Parameters": {
      "TableName": "RecipesAndJobs",
      "Key": {
        "jobId": {
          "S.$": "States.ArrayGetItem(States.StringSplit($.detail.object.key, '/'), 1)"
        }
      },
      "UpdateExpression": "SET #st = :status",
      "ExpressionAttributeNames": {
        "#st": "status"
      },
      "ExpressionAttributeValues": {
        ":status": {
          "S": "FAILED"
        }
      }
    },
    "End": true
  }
}
```

### AWS Amplify Frontend

- Connect `frontend/` to AWS Amplify Hosting with OpenNext adapter.
- Keep `output: "standalone"` in `frontend/next.config.ts` so `.next/standalone/.next` is generated.
- Set `NEXT_PUBLIC_API_URL`, `GROQ_API_KEY`, and optionally `GROQ_MODEL_ID` (`openai/gpt-oss-120b`) in Amplify App settings under Environment variables. Only add `NEXT_PUBLIC_GROQ_API_KEY` if deploying statically without API routes.
- Run `npm ci` and `npm run build` as the build step.

## Input and Output Data Contracts

- **Canonical ingredient names:** The shared contract across NLP and ML uses canonical names including `gajar`, `ghee`, `doodh`, `cheeni`, `namak`, `aloo`, `pyaaz`, `tamatar`, `paneer`, `atta`, and `besan`.

### Step Functions State Input (S3 EventBridge Trigger)

```json
{
  "detail": {
    "bucket": { "name": "andaaz-se-media" },
    "object": { "key": "raw-videos/job-001/halwa.mp4" }
  }
}
```

### `ml_request` (Output of `DetectAgent`)

```json
{
  "request_id": "req-001",
  "dish": { "name": "gajar ka halwa", "family": "halwa", "confidence": 0.95 },
  "anchor": { "ingredient": "gajar", "grams": 1000.0, "source": "stated" },
  "known_ingredients": [
    {
      "name": "gajar",
      "grams": 1000.0,
      "raw_phrase": "1 kg gajar",
      "timestamp_sec": 0.0,
      "occurrence_id": "occ-1",
      "chunk_index": 0,
      "source_span": { "start": 0, "end": 10 },
      "ingredient_span": { "start": 5, "end": 10 },
      "source": "stated"
    }
  ],
  "to_quantify": [
    {
      "id": "q1",
      "occurrence_id": "occ-2",
      "name": "ghee",
      "raw_phrase": "thoda sa ghee",
      "vague_level": "low",
      "vague_word": "thoda sa",
      "category": "range",
      "timestamp_sec": 4.3,
      "context": "Thoda sa ghee daalo.",
      "chunk_index": 1,
      "source_span": { "start": 0, "end": 13 },
      "ingredient_span": { "start": 9, "end": 13 }
    }
  ],
  "steps": [
    { "order": 1, "timestamp_sec": 0.0, "text": "1 kg gajar lo.", "chunk_index": 0 },
    { "order": 2, "timestamp_sec": 4.3, "text": "Thoda sa ghee daalo.", "chunk_index": 1 }
  ],
  "warnings": []
}
```

### `ml_response` (Output of `Impute`)

```json
{
  "request_id": "req-001",
  "results": [
    {
      "id": "q1",
      "grams": { "low": 34.12, "mid": 34.12, "high": 105.71 },
      "confidence": 0.3446,
      "method": "dish_stats",
      "n_recipes": 68
    }
  ],
  "warnings": []
}
```

### Final Composed Recipe (Output Persisted by `ComposeAgent`)

```json
{
  "jobId": "job-001",
  "status": "COMPLETED",
  "completedAt": "2026-12-20T05:00:00+00:00",
  "title": "Gajar Ka Halwa",
  "dish": { "name": "gajar ka halwa", "family": "halwa", "confidence": 0.95 },
  "anchor": { "ingredient": "gajar", "grams": 1000.0, "source": "stated" },
  "ingredients": [
    {
      "name": "gajar",
      "occurrence_id": "occ-1",
      "display": "1 kg",
      "grams": { "low": 1000.0, "mid": 1000.0, "high": 1000.0 },
      "cook_said": "1 kg gajar",
      "confidence": 1.0,
      "flag_for_user": false
    },
    {
      "name": "ghee",
      "occurrence_id": "occ-2",
      "display": "34-106 g",
      "grams": { "low": 34.12, "mid": 34.12, "high": 105.71 },
      "cook_said": "thoda sa ghee",
      "confidence": 0.3446,
      "flag_for_user": true
    }
  ],
  "ingredient_totals": [
    {
      "name": "gajar",
      "occurrences": 1,
      "grams": { "low": 1000.0, "mid": 1000.0, "high": 1000.0 },
      "resolved_occurrences": 1,
      "unresolved_occurrences": 0,
      "complete": true
    },
    {
      "name": "ghee",
      "occurrences": 1,
      "grams": { "low": 34.12, "mid": 34.12, "high": 105.71 },
      "resolved_occurrences": 1,
      "unresolved_occurrences": 0,
      "complete": true
    }
  ],
  "steps": [
    { "order": 1, "timestamp_sec": 0.0, "chunk_index": 0, "text": "1 kg gajar lo." },
    { "order": 2, "timestamp_sec": 4.3, "chunk_index": 1, "text": "Thoda sa ghee daalo." }
  ],
  "notes": [],
  "warnings": []
}
```

## Operational Notes and Known Limitations

- **Schema normalization between `ComposeAgent` and the frontend (resolved):** `normalizeRecipeResponse()` in `frontend/src/lib/api.ts` maps live `ComposeAgent` fields (`anchor.grams`, `grams: {low, mid, high}`, `cook_said`, `flag_for_user`, `steps[].order`, `steps[].timestamp_sec`, `steps[].text`, and non-empty `visual_cue`/`cue`/`frame_url`/`frame_s3_uri`) into the UI shape (`anchor.weight_g`, `low_g`, `best_g`, `high_g`, `original_phrase`, `flag_for_review`, `step_number`, `timestamp`, `text_hinglish`, `visual_cue`) while preserving legacy/demo payloads and filtering null/undefined array entries. For dish titles, `resolveDishTitle()` uses `raw.title` when present and not `"Untitled Recipe"`, otherwise falls back to `raw.dish?.name` or `raw.dish_name` in Title Case (keeping string `raw.dish` values as-is, and `"Untitled Recipe"` only as the final fallback). Repeated ingredient occurrences are merged via `aggregateIngredients()` in the UI table, PDF print card, and shopping list export (preferring numeric backend `ingredient_totals`), unresolved weights use `formatUnresolvedLabel()` (`"To taste"` only for seasonings, `"As needed (check video)"` otherwise), and the language toggle labels untranslated `English`/`Hindi` fallbacks with `Original transcript`.
- **Default 500.0 g anchor fallback:** In the deployed `andaaz-impute` Lambda, missing or non-positive `anchor.quantity_g` values fall back to `500.0` g so jobs complete without failing on videos that omit a starting weight. In the repository copy (`data_cleaning/src/lambda_impute/handler.py`), Contract C still raises `ValueError` when `anchor.quantity_g <= 0`, while the NLP `ml_request` path leaves range items `unresolved` when `anchor` is null or non-positive.
- **Regex fallback on invalid Bedrock model ID:** If `BEDROCK_MODEL_ID` is invalid, missing access, or returns malformed output, `DetectAgent` logs a warning and falls back to deterministic regex extraction (`build_ml_request`).
- **200 KB Step Functions payload limit:** Both `detect_handler.py` and `compose_handler.py` reject serialized payloads at or above `200000` bytes to stay under the Step Functions state size limit (256 KB).
- **FrameSampler catch-and-continue:** Errors in `ffmpeg` extraction, S3 frame upload, or Bedrock vision calls are caught so `andaaz-pipeline` continues to `ComposeAgent` without visual cues.
- **Expired blob preview URLs on refresh:** The frontend video/audio preview uses a browser `blob:` URL created from the selected local file. Refreshing the page invalidates that preview URL even if the job output remains accessible by `jobId`.
- **Repository vs. live Lambda parity:** Hotfixes applied in AWS Lambda (`andaaz-transcribe` source, `detect_handler.py` support for `start`/`end` and nested keys `Payload`/`transcribe`/`transcript_result`/`transcribeResult`, and `impute_handler.py` payload unwrapping plus 500.0 g fallback) should be backported into git if teams redeploy from scratch.
- **Ignored alias table:** `NLP_pipeline/ingredient_aliases.csv` is excluded in `.gitignore`. Copy it from `data_cleaning/data/ingredient_aliases.csv` before local NLP runs or Lambda builds.
- **Dish coverage:** Statistical imputation covers 29 sweet dishes with `n_recipes >= 5` in `data_cleaning/out/dish_ingredient_stats.csv`. Other dishes return `unresolved` unless matched by the `halwa` to `gajar ka halwa` family fallback.

### Groq Whisper Free-Tier Limits (`whisper-large-v3-turbo`, Effective Dec 14, 2026)

Limits apply per Groq organization and are shared across all API keys in the organization.

| Limit Type | Free Tier Cap | Notes |
| --- | --- | --- |
| Audio Seconds per Hour (ASH) | 1,800 sec (30 min/hour) | Reduced from 2 hours/hour prior to Dec 14, 2026. |
| Audio Seconds per Day (ASD) | 7,200 sec (2 hours/day) | Reduced from 8 hours/day prior to Dec 14, 2026. |
| Requests per Minute (RPM) | 10 | Shared across the organization. |
| Requests per Day (RPD) | 100 | Tight cap for frequent short-clip testing. |
| Token Limits (TPM / TPD) | Not applicable | Whisper models are rate-limited by audio seconds and requests, not tokens. |
| Max Upload File Size | 25 MB (Free) / 100 MB (Paid) | Large raw videos must be compressed or audio-only before upload. |
| Minimum Billed Duration | 10 seconds per request | Very short clips still count as 10 seconds against audio quotas. |
| Rate Limit Response | HTTP 429 | Includes a retry-after header in seconds. |

Paid Developer plan reference: `whisper-large-v3-turbo` costs $0.04 per audio hour with higher throughput limits (400 RPM and 400,000 audio seconds/hour).

## Local Setup and Testing Guide

For step-by-step instructions to run and verify each module locally and on AWS, see [LOCAL_SETUP_AND_TESTING.md](./LOCAL_SETUP_AND_TESTING.md).

## License and Maintenance

This repository is licensed under the MIT License. See [LICENSE](./LICENSE).

Maintenance updates should preserve the JSON Schema contracts under `NLP_pipeline/schemas/` and keep `data_cleaning/out/dish_ingredient_stats.csv` and `data_cleaning/out/vague_word_lookup.csv` synchronized with DynamoDB tables `DishIngredientStats` and `VagueWordLookup`.
