# Pinch-to-Gram

Pinch-to-Gram (Team SparkX, S8344B, Winter Hacks) turns spoken Hinglish family cooking videos into measured recipe cards.

- **Repository:** https://github.com/MichaelSpeaksTruth/aws-SparkX
- **Live app:** https://aws-sparkx.amplify.app
- **Video demo:** https://www.youtube.com/watch?v=Lc7kQyhCaCw

## The Problem

- Family recipes exist only in a cook's voice.
- Cooks say phrases like `"thoda sa ghee"`, `"andaaz se cheeni"`, `"chutki bhar elaichi"`, and `"bahut sara doodh"`.
- New cooks cannot copy these amounts accurately.
- Families have no written record of old recipes.

## What It Does

1. The user uploads a video or audio file (`.mp4`, `.webm`, `.mp3`, `.wav`, or `.m4a`, up to 25 minutes).
2. The system transcribes the Hinglish audio with Groq Whisper (`whisper-large-v3`).
3. The system finds the dish name and main ingredient (the "anchor", for example `1 kg gajar`).
4. The system separates exact amounts from vague phrases.
5. The system converts each vague phrase into a gram range with a confidence score.
6. The system flags low-confidence items for the user to check.
7. The system shows the recipe with visual cues from sampled video frames.

On short clips, the pipeline finishes in about 15 seconds.

This app helps first-time cooks, home cooks, and families who want to save spoken recipes.

## How We Calculate Amounts (Honest Math)

We do not let a language model invent ingredient weights.

- Numbers come only from exact amounts spoken by the cook or from recipe statistics.
- We built the statistics from 179 per-kg recipe rows across 29 sweet dishes.
- The data pipeline converts units to grams and removes outliers (`1.5 * IQR`).
- Vague words map to positions in each ingredient's distribution:
  - `thoda sa` and `zara sa` map to the 25th percentile (`p25`).
  - `andaaz se` and `theek-thaak` map to the median (`p50`).
  - `bahut sara` and `khub` map to the 75th percentile (`p75`).
  - `chutki bhar` maps to a fixed `0.5 g`.
  - Texture words (`barik sa`, `gul jaaye`) have no numeric weight.
- If the cook adds an ingredient multiple times, the system tracks each addition and sums the amounts.

## Features for the User

- Switch between **Hinglish**, **English**, and **Hindi** views without losing your active scale.
- Scale ingredient amounts with presets (`0.5x`, `1x`, `1.5x`, or `2x`).
- Open **Customize by anchor** (or click any ingredient weight pill) to scale the whole recipe by a chosen gram value (`0.1x` to `20x`).
- Scaling updates ingredient ranges, servings, mass values in step text, exports, JSON, and the PDF print card.
- Click **Reset** to return to `1x`.
- See a cooking tip when you scale down (`<= 0.5x`) or scale up (`>= 2x`).
- View the statistics behind each estimate.
- Copy a shopping list.
- Share the recipe to WhatsApp.
- Export the recipe as JSON.
- Print or download a PDF recipe card.
- Use the frontend Groq refinement route (`/api/refine-recipe`) to:
  - Clean transcript errors.
  - Merge repeat mentions of the same ingredient.
  - Create all three language views in one call.
  - Save results in `localStorage`.

## Architecture & Services Used (`ap-southeast-2`)

> **Replaced services:** Amazon Transcribe did not work for our Hinglish audio, so we replaced it with Groq Whisper (`whisper-large-v3`). We also replaced Amazon Bedrock with Groq.

```text
Browser (Next.js 15 on AWS Amplify)
  | 1. POST /upload-url       -> API Gateway returns { jobId, uploadUrl }
  | 2. PUT uploadUrl          -> uploads raw-videos/<jobId>/<file> to S3
  | 3. GET /recipe/{jobId}    -> polls DynamoDB every 3 seconds
  v
Amazon S3 (andaaz-se-media)
  | EventBridge rule: Object Created on raw-videos/
  v
AWS Step Functions (andaaz-pipeline)
  | 1. transcribe      (Lambda -> Groq whisper-large-v3)         -> $.transcribe
  | 2. detect-agent    (Lambda -> dish, anchor, ingredients)     -> $.ml_request
  | 3. impute          (Lambda -> DynamoDB stats to gram ranges) -> $.ml_response
  | 4. frame-sampler   (Lambda + ffmpeg layer + Groq Vision)     -> $.visual (catch and continue)
  | 5. compose-agent   (Lambda -> merge, check schema, 200 KB)   -> final-recipes/<jobId>.json
  | Errors in steps 1, 2, 3, or 5 -> MarkFailed (sets status = FAILED in DynamoDB)
```

### AWS Services

- **Amazon S3 (`andaaz-se-media`):**
  - The browser uploads files directly to `raw-videos/<jobId>/` with a presigned `PUT` URL.
  - The pipeline writes outputs to `transcripts/`, `frames/`, and `final-recipes/`.
- **Amazon API Gateway (HTTP API):**
  - Provides `POST /upload-url` and `GET /recipe/{jobId}`.
  - The frontend polls `GET /recipe/{jobId}` every 3 seconds.
- **AWS Lambda (Python 3.12):**
  - Runs 7 functions:
    1. `upload-url`: creates a presigned S3 `PUT` URL and job ID.
    2. `get-recipe`: reads job state and recipe data from DynamoDB.
    3. `transcribe`: calls Groq `whisper-large-v3` and saves the transcript JSON to S3.
    4. `detect-agent`: finds the dish, anchor, ingredients, and steps.
    5. `impute`: calculates gram ranges from DynamoDB statistics.
    6. `frame-sampler`: uses an `ffmpeg` Lambda layer to capture frames and Groq Vision for visual cues.
    7. `compose-agent`: combines results, checks the schema, and guards the 200 KB Step Functions payload limit.
- **Amazon EventBridge & AWS Step Functions:**
  - S3 `Object Created` on `raw-videos/` starts the `andaaz-pipeline` state machine.
  - The state machine chains stages with `ResultPath`.
  - It catches errors into `MarkFailed`, which writes `FAILED` to DynamoDB.
  - It continues to `compose-agent` if `frame-sampler` fails.
- **Amazon DynamoDB:**
  - `RecipesAndJobs` stores job status and final recipes.
  - `DishIngredientStats` stores per-kg ingredient percentiles.
  - `VagueWordLookup` stores vague-word lookup rules.
- **AWS Amplify Hosting:**
  - Hosts the Next.js 15 frontend in standalone / OpenNext-compatible mode.
- **IAM & CloudWatch Logs:**
  - Manage execution roles and store logs for debugging.

### External AI & Open-Source Tools

- **Groq API (External AI):**
  - Runs `whisper-large-v3` for audio transcription.
  - Runs Vision cues for sampled video frames.
  - Runs frontend recipe refinement (`openai/gpt-oss-120b`, with fallback to `qwen/qwen3.8-27b` and `openai/gpt-oss-20b`).
- **Open-source AWS tools:**
  - `boto3` (AWS SDK for Python).
  - AWS CLI v2.
  - Amazon States Language (ASL).

## Honest Limits

- Statistical coverage is **29 sweet dishes**.
- Other dishes return `"unresolved"` amounts.
- Phrases like `"ek mutthi"` and `"swaad anusaar"` do not have numeric rules yet.
- We checked the NLP on three small hand-labelled demo cases, not a production accuracy benchmark.
- Some older source files in `NLP_pipeline/` and `data_cleaning/src/frame_sampler/` still keep unused legacy adapter code. The live app uses Groq.

## Local Setup & Environment Variables

### Environment Variables (`frontend/.env.local`)

Copy `frontend/.env.example` to `frontend/.env.local`. Set these values to match your environment. Do not commit real API keys.

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Yes (for live API) | Empty (demo mode) | Base URL of Amazon API Gateway (no trailing slash). |
| `GROQ_API_KEY` | Yes (for `/api/refine-recipe`) | None | Server-side Groq API key for recipe refinement. |
| `GROQ_MODEL_ID` | No | `openai/gpt-oss-120b` | Preferred Groq chat model for refinement. |
| `NEXT_PUBLIC_GROQ_API_KEY` | No | Empty | Optional browser-side fallback key for static deploys only. |
| `NEXT_PUBLIC_GROQ_MODEL_ID` | No | `openai/gpt-oss-120b` | Optional model override for static deploys only. |

### Run the Frontend Locally

1. Clone the repository and open the `frontend` folder:
   ```bash
   git clone https://github.com/MichaelSpeaksTruth/aws-SparkX.git
   cd aws-SparkX/frontend
   ```
2. Copy the example environment file and add your keys:
   ```bash
   cp .env.example .env.local
   ```
3. Install dependencies:
   ```bash
   npm install
   ```
4. Start the development server:
   ```bash
   npm run dev
   ```
5. Build the production bundle:
   ```bash
   npm run build
   ```

See [LOCAL_SETUP_AND_TESTING.md](./LOCAL_SETUP_AND_TESTING.md) for offline Python tests and AWS checks.

## Team & Contributions

| Member | Role | GitHub | Contributions |
| --- | --- | --- | --- |
| **Manish Kumar** | Team Leader | https://github.com/man-iishkr | Built the Hinglish NLP pipeline, dish and anchor extraction, per-addition tracking, JSON schema contract, and `DetectAgent` / `ComposeAgent` handlers. |
| **Rudransh Omar** | ML & Data | https://github.com/QuantumSprout2908 | Built the cleaning and statistics pipeline (29 sweet dishes, unit-to-gram conversion, vague-word rules), imputation Lambda, and frame sampler with `ffmpeg` layer. |
| **Anurag Kumar Verma** | Cloud & Integration | https://github.com/MichaelSpeaksTruth | Coordinated the team, orchestrated Step Functions and `ComposeAgent` mappings, debugged live Lambdas (Groq transcript storage, `DetectAgent` inputs, Python 3.12 packaging, imputation fallback), fixed frontend null-safety, and wrote documentation. |
| **Souraneel Roy** | AWS Foundation | https://github.com/SouraneelRoy | Built core wrappers and AWS foundation (S3 bucket, DynamoDB tables and seeding, IAM roles, API Gateway, Lambda dependencies). |

## Lessons Learned (AWS Free Tier)

- **Lambda Linux `x86_64` packaging:** A zip built on Windows failed with `No module named 'rpds.rpds'` on Python 3.12. Build dependencies with Linux `x86_64` wheel flags and pin compatible versions.
- **DynamoDB number types:** DynamoDB rejects Python `float` values. Convert all float numbers to `Decimal` before you write to DynamoDB.
- **Step Functions limits and events:** Step Functions has a 256 KB state limit, so we added a 200 KB guard. S3 events have no `jobId`, so we parsed `jobId` from the S3 object key.
- **Separate CORS settings:** S3 and API Gateway each need their own CORS configuration. Browser errors do not show which one failed.

## License

This project uses the MIT License. See [LICENSE](./LICENSE).
