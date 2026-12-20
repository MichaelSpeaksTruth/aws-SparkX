# Local Setup and Testing Guide

This guide explains how to clone the Pinch-to-Gram (SparkX) repository, run each component locally, and verify the deployed AWS pipeline. Commands use POSIX shell syntax (bash or zsh) unless a Windows PowerShell equivalent is shown.

## 1. Prerequisites

Install the following tools before you begin:

| Tool | Required Version | Purpose |
|---|---|---|
| Python | 3.12 | Matches the AWS Lambda runtime so compiled `rpds-py` binaries load cleanly. |
| Node.js | 20.x or 22.x (LTS) | Builds and runs the Next.js 15 / React 19 frontend (`@types/node` is `^22.15.29`). |
| npm | Bundled with Node.js | Installs packages from `frontend/package-lock.json`. |
| AWS CLI | v2 | Uploads test videos to S3 and inspects CloudWatch logs and DynamoDB items. |
| Git | 2.x or newer | Clones the repository and checks branch state. |
| Groq API key | Valid key (`gsk_example_key` format) | Used by `andaaz-transcribe` (`whisper-large-v3`), frame-sampler Vision cues, and frontend `/api/refine-recipe`. |
| ffmpeg | Optional | Required only when testing local frame extraction in `data_cleaning/src/frame_sampler/handler.py`. |

## 2. Repository Clone and Directory Setup

Clone the repository and move into the root folder:

```bash
git clone https://github.com/MichaelSpeaksTruth/aws-SparkX.git
cd aws-SparkX
```

Confirm the top-level folders exist:

- `NLP_pipeline/`
- `data_cleaning/`
- `frontend/`

Copy the canonical ingredient alias CSV into `NLP_pipeline/` before running NLP tests or building the Lambda zip. This file is listed in `.gitignore`, so it is absent in a fresh clone:

```bash
cp data_cleaning/data/ingredient_aliases.csv NLP_pipeline/ingredient_aliases.csv
```

On Windows PowerShell:

```powershell
Copy-Item data_cleaning\data\ingredient_aliases.csv NLP_pipeline\ingredient_aliases.csv
```

Optional cleanup: earlier commits tracked Python bytecode files under `data_cleaning/` `__pycache__/` folders. Remove them from the git index without deleting local files:

```bash
git rm -r --cached "**/__pycache__"
```

## 3. Testing `data_cleaning/` Offline (No AWS Account Required)

The imputation handler reads local CSV files when `USE_LOCAL_CSV=true`. No AWS credentials are required.

### 3.1 Create a Virtual Environment and Install Dependencies

```bash
cd data_cleaning
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install boto3 pandas numpy matplotlib pytest jsonschema
```

On Windows PowerShell:

```powershell
cd data_cleaning
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install boto3 pandas numpy matplotlib pytest jsonschema
```

Note: `src/lambda_impute/handler.py` imports `boto3` at module load time, so `boto3` must be installed even in offline CSV mode.

### 3.2 Run the Built-in Offline Demo

Run from the `data_cleaning/` directory so relative paths `out/dish_ingredient_stats.csv` and `out/vague_word_lookup.csv` resolve correctly:

```bash
USE_LOCAL_CSV=true python -m src.lambda_impute.local_demo
```

The command prints a table with `Ingredient`, `Vague Word`, `Category`, `low_g`, `best_g`, `high_g`, `Conf`, and `Review?`.

### 3.3 Test Contract C and NLP `ml_request` Payloads

Run this Python command from `data_cleaning/`:

```bash
USE_LOCAL_CSV=true python - <<'EOF'
import json
from src.lambda_impute.handler import lambda_handler

contract_c_event = {
    "dish": "gajar ka halwa",
    "anchor": {"ingredient": "gajar", "quantity_g": 1000},
    "items": [
        {"ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 10.0},
        {"ingredient": "cheeni", "vague_word": "andaaz se", "category": "range", "t_start": 20.0},
        {"ingredient": "elaichi", "vague_word": "chutki bhar", "category": "fixed", "t_start": 30.0}
    ]
}
print("Contract C output:")
print(json.dumps(lambda_handler(contract_c_event), indent=2))

nlp_event = {
    "request_id": "req-local-1",
    "dish": {"name": "gajar ka halwa", "family": "halwa", "confidence": 0.95},
    "anchor": {"ingredient": "gajar", "grams": 1000.0, "source": "stated"},
    "to_quantify": [
        {"id": "q1", "name": "ghee", "vague_level": "low"},
        {"id": "q2", "name": "elaichi", "vague_level": "pinch"}
    ]
}
print("NLP ml_request output:")
print(json.dumps(lambda_handler(nlp_event), indent=2))

zero_anchor_event = {
    "dish": "gajar ka halwa",
    "anchor": {"ingredient": "gajar", "quantity_g": 0.0},
    "items": [{"ingredient": "ghee", "vague_word": "thoda sa", "category": "range"}]
}
try:
    res = lambda_handler(zero_anchor_event)
    print("Zero-anchor output (500.0 g fallback active):", json.dumps(res, indent=2))
except ValueError as exc:
    print("Zero-anchor raised ValueError (repo version):", exc)
EOF
```

Expected output fields:

- Contract C returns `{"quantities": [...]}` where each row includes `ingredient`, `low_g`, `best_g`, `high_g`, `confidence`, `flag_for_review`, `t_start`, and `category`.
- NLP `ml_request` returns `{"request_id": "req-local-1", "results": [...], "warnings": []}` where each row includes `id`, `grams` (`low`, `mid`, `high`), `confidence`, `method`, and `n_recipes`.
- For `anchor.quantity_g = 0.0`: the repository copy of `src/lambda_impute/handler.py` raises `ValueError: anchor.quantity_g must be positive, got 0.0`. The deployed AWS copy of `impute_handler.py` applies a `500.0` g fallback instead.

### 3.4 Run `data_cleaning/` Unit Tests

```bash
pytest -q
```

Deactivate the virtual environment before switching modules:

```bash
deactivate
cd ..
```

## 4. Testing `NLP_pipeline/` Locally

### 4.1 Install Pinned Python 3.12 Dependencies

Use these pinned versions to avoid the `referencing` `TypeVar` `default=` error on Python 3.12 while keeping compiled `rpds-py` binaries compatible with Python 3.12:

```bash
cd NLP_pipeline
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install jsonschema==4.23.0 referencing==0.35.1 rpds-py==0.20.1 pytest
```

On Windows PowerShell:

```powershell
cd NLP_pipeline
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install jsonschema==4.23.0 referencing==0.35.1 rpds-py==0.20.1 pytest
```

Confirm `ingredient_aliases.csv` is present inside `NLP_pipeline/` (copied in Section 2).

### 4.2 Run `detect_handler.py` with Inline Groq Whisper Segments

This test uses regex extraction (`EXTRACTOR=regex`) and fakes DynamoDB and S3 clients so no AWS credentials are needed. It also validates the `ml_request` schema and confirms the payload stays below 200 KB (`200000` bytes).

```bash
EXTRACTOR=regex JOBS_TABLE=RecipesAndJobs S3_BUCKET=andaaz-se-media python - <<'EOF'
import json
from andaaz_nlp import validate_model
from handlers import common
from handlers.detect_handler import lambda_handler as detect_handler

class FakeTable:
    def update_item(self, **kwargs):
        return {}

class FakeDynamo:
    def Table(self, name):
        return FakeTable()

class FakeS3:
    def put_object(self, **kwargs):
        return {}

common.DDB_RESOURCE = FakeDynamo()
common.S3_CLIENT = FakeS3()

groq_event = {
    "jobId": "local-job-001",
    "text": "Aaj hum ek kilo gajar ka halwa banayenge. Thoda sa ghee daaliye. Chutki bhar elaichi daaliye.",
    "segments": [
        {"t_start": 0.0, "t_end": 3.5, "text": "Aaj hum ek kilo gajar ka halwa banayenge."},
        {"t_start": 3.6, "t_end": 6.2, "text": "Thoda sa ghee daaliye."},
        {"t_start": 6.3, "t_end": 8.4, "text": "Chutki bhar elaichi daaliye."}
    ]
}

ml_request = detect_handler(groq_event)
errors = validate_model(ml_request, "ml_request")
size_bytes = len(json.dumps(ml_request, ensure_ascii=False).encode("utf-8"))

print("Schema errors:", errors)
print("Payload size (bytes):", size_bytes)
print("Under 200 KB limit:", size_bytes < 200_000)
print(json.dumps(ml_request, ensure_ascii=False, indent=2))
EOF
```

Second test payload (native `andaaz-transcribe` output shape using `"transcript"` and `"start"`/`"end"` segment keys):

```json
{
  "jobId": "local-job-002",
  "bucket": "andaaz-se-media",
  "key": "raw-videos/local-job-002/sample.mp4",
  "transcript_s3_uri": "s3://andaaz-se-media/transcripts/local-job-002.json",
  "language": "hi",
  "transcript": "Aaj hum ek kilo gajar ka halwa banayenge. Thoda sa ghee daaliye. Chutki bhar elaichi daaliye.",
  "segments": [
    {"start": 0.0, "end": 3.5, "text": "Aaj hum ek kilo gajar ka halwa banayenge."},
    {"start": 3.6, "end": 6.2, "text": "Thoda sa ghee daaliye."},
    {"start": 6.3, "end": 8.4, "text": "Chutki bhar elaichi daaliye."}
  ]
}
```

Note on segment keys: The repository copy of `handlers/detect_handler.py` reads `t_start` and `t_end` from each segment. The deployed AWS Lambda supports both the `t_start`/`t_end` shape and the native `andaaz-transcribe` shape (`"transcript"` with `start`/`end`), as well as nested Step Functions wrappers (`Payload`, `transcribe`, `transcript_result`, `transcribeResult`).

### 4.3 Run Existing Contract Check and Tests

```bash
python tools/run_lambda_contract.py
python -m pytest -q
python evaluation/run_evaluation.py
```

Run the local mock transcript-to-recipe script with a UTF-8 text file:

```bash
python3 tools/run_local.py path/to/transcript.txt
```

Note: The live deployment replaced Amazon Bedrock with Groq. The repository keeps an optional legacy adapter (`boto3`) only for old local LLM tests:

```bash
python3 -m pip install -e ".[bedrock]"
```

Deactivate the virtual environment before moving on:

```bash
deactivate
cd ..
```

## 5. Testing `andaaz-transcribe` Locally

The `andaaz-transcribe` Lambda runs on Python 3.12 with zero external dependencies and is not stored in this repository. Use the standalone script below to test Groq Whisper transcription directly with a short `.mp4` clip.

Quota note: The Groq free tier enforces a 25 MB maximum upload file size and a 10-second minimum billed duration per request. Compress larger test videos or extract audio before calling the API.

### 5.1 Set `GROQ_API_KEY`

```bash
export GROQ_API_KEY=gsk_example_key
```

On Windows PowerShell:

```powershell
$env:GROQ_API_KEY = "gsk_example_key"
```

Replace `gsk_example_key` with your real Groq API key. Do not commit real keys to git.

### 5.2 Run a Quick Groq Whisper Check

Save a short `.mp4` clip (for example, 10 to 20 seconds) as `sample.mp4` and run:

```bash
python3.12 - <<'EOF'
import json
import os
import urllib.request
import uuid
from pathlib import Path

api_key = os.environ["GROQ_API_KEY"]
media_path = Path("sample.mp4")
boundary = f"----andaaz-{uuid.uuid4().hex}"

parts = []
def add_field(name, value):
    parts.append(f"--{boundary}\r\n".encode())
    parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())

add_field("model", "whisper-large-v3")
add_field("response_format", "verbose_json")
parts.append(f"--{boundary}\r\n".encode())
parts.append(f'Content-Disposition: form-data; name="file"; filename="{media_path.name}"\r\n'.encode())
parts.append(b"Content-Type: video/mp4\r\n\r\n")
parts.append(media_path.read_bytes())
parts.append(f"\r\n--{boundary}--\r\n".encode())

body = b"".join(parts)
req = urllib.request.Request(
    "https://api.groq.com/openai/v1/audio/transcriptions",
    data=body,
    method="POST",
    headers={
        "Authorization": f"Bearer {api_key}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "pinch-to-gram/1.0",
    },
)

with urllib.request.urlopen(req, timeout=120) as resp:
    data = json.loads(resp.read().decode("utf-8"))

print("Language:", data.get("language"))
print("Segments:", len(data.get("segments", [])))
print("Text:", data.get("text", "")[:300])
EOF
```

Header requirement: Always send `"User-Agent": "pinch-to-gram/1.0"`. Groq sits behind Cloudflare, which can reject default Python `urllib` User-Agent headers with HTTP 403.

## 6. Running and Building the Frontend Locally

### 6.1 Install Packages and Configure Environment Variables

```bash
cd frontend
npm install
cp .env.example .env.local
```

Edit `frontend/.env.local` and set your Amazon API Gateway base URL (no trailing slash) and Groq refinement key:

```env
NEXT_PUBLIC_API_URL=https://<api-id>.execute-api.ap-southeast-2.amazonaws.com
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL_ID=openai/gpt-oss-120b
```

Set `NEXT_PUBLIC_GROQ_API_KEY` and `NEXT_PUBLIC_GROQ_MODEL_ID` only if you deploy as a static site without Next.js API routes. Leave `NEXT_PUBLIC_API_URL` empty if you only want to inspect the built-in Gajar ka Halwa demo via the Load Demo Data button. Do not commit `.env.local` (it is ignored by `.gitignore`).

### 6.2 Typecheck, Develop, and Build

```bash
npm run typecheck
npm run dev
```

Open `http://localhost:3000` in a browser. Click **Load Demo Data** to inspect the structured recipe view without calling AWS.

Verify a production standalone build (matching AWS Amplify OpenNext):

```bash
npm run build
```

Confirm `.next/standalone/.next` is created with zero TypeScript or Next.js build errors.

### 6.3 Verify Null-Safety Handling

To verify the UI handles incomplete backend responses without crashing:

1. Return or inject a mock JSON payload matching `frontend/src/types/recipe.ts` where `anchor` is `null`, `ingredients` is omitted, and `steps` contains one step without `filled_items`.
2. Confirm the header shows `Unresolved` or `N/A` instead of throwing `Cannot read properties of null (reading 'weight_g')`.
3. Confirm missing arrays render empty states cleanly instead of throwing `Cannot read properties of undefined (reading 'map')`.

## 7. AWS Deployment Verification Checklist

Use AWS CLI configured for region `ap-southeast-2` and the target account (`<account-id>`).

### 7.1 Lambda Configuration Checklist

- [ ] `andaaz-transcribe`: Runtime is Python 3.12, timeout is at least `120` to `150` seconds (because the Lambda code calls `urllib.request.urlopen(req, timeout=120)`), memory is at least `512` MB, `GROQ_API_KEY` is set, and S3 write access to `transcripts/*` on `andaaz-se-media` is enabled.
- [ ] `andaaz-detect-agent`: Runtime is Python 3.12, handler is `handlers.detect_handler.lambda_handler`, recommended timeout `120` seconds / `1024` MB, `S3_BUCKET=andaaz-se-media`, `JOBS_TABLE=RecipesAndJobs`, and `EXTRACTOR=regex` (Amazon Bedrock was replaced by Groq in the live deployment).
- [ ] `andaaz-impute`: Runtime is Python 3.12, handler matches packaged file (`impute_handler.lambda_handler` or `src.lambda_impute.handler.lambda_handler`), `USE_LOCAL_CSV` is unset or `false`, `STATS_TABLE=DishIngredientStats`, `VAGUE_TABLE=VagueWordLookup`, and `JOBS_TABLE=RecipesAndJobs`.
- [ ] `andaaz-frame-sampler`: Runtime is Python 3.12, `S3_BUCKET=andaaz-se-media`, `JOBS_TABLE=RecipesAndJobs`, `GROQ_API_KEY` for Groq Vision cues (the older repo file still has a legacy `BEDROCK_MODEL_ID` path), and `ffmpeg` layer attached at `/opt/bin/ffmpeg` (or `FFMPEG_BIN` configured).
- [ ] `andaaz-compose-agent`: Runtime is Python 3.12, handler is `handlers.compose_handler.lambda_handler`, recommended timeout `30` seconds / `512` MB, `S3_BUCKET=andaaz-se-media`, and `JOBS_TABLE=RecipesAndJobs`.
- [ ] All packaged zips keep Python 3.12 compatible `rpds-py` binaries and `referencing` without `TypeVar(..., default=...)`.

### 7.2 Step Functions (`andaaz-pipeline`) JSONPath Checklist

- [ ] Execution role is `andaaz-se-sfn-role`.
- [ ] `Transcribe` uses `ResultPath: "$.transcribe"` and catches errors to `MarkFailed`.
- [ ] `DetectAgent` uses `ResultPath: "$.ml_request"` and catches errors to `MarkFailed`.
- [ ] `Impute` uses `ResultPath: "$.ml_response"` and catches errors to `MarkFailed`.
- [ ] `FrameSampler` uses `ResultPath: "$.visual"` and catches errors to `$.visual`, then continues to `ComposeAgent`.
- [ ] `ComposeAgent` `Parameters` map:
  - `"job.jobId.$": "$.transcribe.jobId"`
  - `"job.bucket.$": "$.transcribe.bucket"`
  - `"job.key.$": "$.transcribe.key"`
  - `"ml_request.$": "$.ml_request"`
  - `"ml_response.$": "$.ml_response"`
  - `"visual.$": "$.visual"`
- [ ] `MarkFailed` runs DynamoDB `updateItem` on `RecipesAndJobs` setting `status = FAILED` using `jobId` parsed from `$.detail.object.key`.

### 7.3 End-to-End Test Procedure

1. Upload a fresh short `.mp4` clip (15 to 30 seconds) to S3. Do not click Retry job on older jobs created before `andaaz-transcribe` started writing `transcripts/<jobId>.json` to S3:

```bash
JOB_ID="smoke-$(date +%s)"
aws s3 cp sample.mp4 "s3://<bucket-name>/raw-videos/${JOB_ID}/sample.mp4" --region ap-southeast-2
```

2. Monitor the execution in Step Functions (`andaaz-pipeline`) in `ap-southeast-2`.
3. Inspect CloudWatch logs for `andaaz-detect-agent` if you need to confirm transcript source resolution or S3 fallback behavior:

```bash
aws logs tail /aws/lambda/andaaz-detect-agent --since 10m --region ap-southeast-2
```

Look for `DETECT_EVENT` and `LOADING_TRANSCRIPT` log lines when verifying inline vs. S3 fallback resolution in the deployed Lambda.

4. Confirm the transcript, ML request, and final recipe objects exist in S3:

```bash
aws s3 ls "s3://<bucket-name>/transcripts/${JOB_ID}" --region ap-southeast-2
aws s3 ls "s3://<bucket-name>/final-recipes/${JOB_ID}.json" --region ap-southeast-2
```

5. Confirm the DynamoDB item in `RecipesAndJobs` reaches `status = COMPLETED`:

```bash
aws dynamodb get-item \
  --table-name RecipesAndJobs \
  --key "{\"jobId\":{\"S\":\"${JOB_ID}\"}}" \
  --region ap-southeast-2
```

## 8. Troubleshooting Table

| Symptom | Root Cause | Exact Fix |
|---|---|---|
| `TypeError: 'default' is an invalid keyword argument for typevar()` | A `referencing` version newer than Python 3.12 supports passes `default=...` to `TypeVar(...)` (introduced in Python 3.13). | Pin `jsonschema==4.23.0`, `referencing==0.35.1`, and `rpds-py==0.20.1` in Python 3.12. If editing an existing zip, remove `default=...` from `TypeVar(...)` calls in `referencing/typing.py` (line 22) and `referencing/_core.py` (line 598). |
| `No module named 'rpds.rpds'` | Lambda runtime version or CPU architecture does not match the compiled `.so` wheel inside the zip (for example, wheel built for Windows, macOS, arm64, or Python 3.13). | Keep the Lambda runtime on Python 3.12 (`x86_64`) and rebuild with `python NLP_pipeline/build_lambda.py` using `--platform manylinux2014_x86_64 --implementation cp --python-version 3.12 --only-binary=:all:`. |
| `No module named 'typing_extensions'` | Incomplete manual zip packaging omitted transitive dependencies required by `referencing` or `jsonschema`. | Reinstall dependencies cleanly into the build directory with `pip install --target <build-dir> jsonschema==4.23.0 referencing==0.35.1 rpds-py==0.20.1` and re-zip the full directory contents. |
| `NoSuchKey` on `transcripts/<jobId>.json` | `andaaz-transcribe` did not write the transcript JSON to S3 before `DetectAgent` fell back to S3, or the job was created before S3 persistence was enabled. | Upload a fresh short `.mp4` instead of clicking Retry job on older jobs created before `andaaz-transcribe` started writing `transcripts/<jobId>.json` to S3. Check `/aws/lambda/andaaz-transcribe` logs for API or S3 permission errors and confirm `jobId` matches across `Transcribe` and `DetectAgent`. |
| `ValueError: anchor.quantity_g must be positive, got 0.0` | A Contract C event passed `0.0` (or a negative number) for `anchor.quantity_g` to the strict repository version of `data_cleaning/src/lambda_impute/handler.py`. | Pass a positive `anchor.quantity_g` in test payloads, or deploy the fallback version of `impute_handler.py` that defaults missing or non-positive `anchor.quantity_g` to `500.0` g. |
| `States.Runtime: JSONPath '$.jobId' or '$.bucket' could not be found` | `ComposeAgent` `Parameters` referenced top-level `$.jobId` or `$.bucket` instead of the `ResultPath` object produced by `Transcribe`. | Update `ComposeAgent` `Parameters` in `andaaz-pipeline` to map `job.jobId.$` from `$.transcribe.jobId`, `job.bucket.$` from `$.transcribe.bucket`, and `job.key.$` from `$.transcribe.key`. |
| Groq API HTTP 403 | Cloudflare blocked the default Python HTTP client `User-Agent` header, or the `GROQ_API_KEY` is invalid/revoked. | Include `"User-Agent": "pinch-to-gram/1.0"` in request headers and verify `GROQ_API_KEY` is active and exported correctly. |
| Groq API HTTP 429 (Rate limit exceeded) | Exceeded the Groq free-tier quota (1,800 audio seconds/hour, 7,200 audio seconds/day, 10 RPM, or 100 RPD), shared across all API keys in the organization. | Wait for the `retry-after` header duration in seconds, compress or shorten test clips under 25 MB, or upgrade to the paid Developer plan. |
| Frontend crash: `Cannot read properties of null (reading 'weight_g')` or `Cannot read properties of undefined (reading 'map')` | The UI attempted to read `anchor.weight_g` when `anchor` was `null`, or called `.map()` on omitted `steps`, `ingredients`, or `filled_items` arrays. | Pull the latest `frontend/` code containing nullable types in `frontend/src/types/recipe.ts`, `scaleNullable()` and `Array.isArray()` guards in `frontend/src/lib/format.ts`, and null-safe rendering in `frontend/src/components/RecipeOutput.tsx`. Rebuild and redeploy to AWS Amplify. |
| `blob:https://aws-sparkx.amplify.app/... net::ERR_FILE_NOT_FOUND` after browser refresh | Local video and audio previews use browser `blob:` URLs bound to the current page session. Refreshing the page expires the local URL; this does not indicate a backend failure. | Re-select the local file if you need the media preview again. Job processing and recipe output remain accessible by `jobId` in DynamoDB and S3. |
