# Integration requests

> **Historical note:** This is an early team handoff document. In the final Winter Hacks deployment, Amazon Transcribe was replaced by Groq Whisper (`whisper-large-v3`), and Amazon Bedrock was replaced by Groq. See the root [README.md](../../README.md) for the active architecture.

## Souraneel — backend and workflow

- The NLP package starts **after Transcribe**; it does not start Transcribe jobs.
  Please provide `job.transcript_s3_uri` (or `transcripts/{jobId}.json`) and the
  bucket in `job.bucket` to `handlers.detect_handler.lambda_handler`.
- Add these task handlers to the workflow: `handlers.detect_handler.lambda_handler`
  and `handlers.compose_handler.lambda_handler`. Detect accepts the accumulated
  state and returns the request object for `ResultPath: $.ml_request`; compose
  accepts the accumulated state and returns `{jobId, status}`.
- Please keep the existing Transcribe task timeout at 10 minutes and share the
  Step Functions definition / ResultPath wiring with the NLP owner. The
  Transcribe handler string remains yours because this package consumes its
  output rather than creating the transcription job.
- Compose expects `visual` to be absent/null on frame-sampler failure, or
  `{ "items": [{ "id": "<to_quantify id>", "visual_cue": "...",
  "frame_s3_uri": "s3://..." }] }`. It stores S3 URIs, not expiring URLs.
- Suggested starting Lambda settings: detect 120 seconds / 1024 MB; compose
  30 seconds / 512 MB. Set `S3_BUCKET` and `JOBS_TABLE=RecipesAndJobs` on both.
  Detect also accepts `EXTRACTOR=auto|regex|llm`; Bedrock use needs
  `BEDROCK_MODEL_ID` and model permissions. Please confirm these settings against
  the workflow timeout and role.
- The backend GET handler should convert DynamoDB `Decimal` values to JSON
  numbers and replace each stored `frame_s3_uri` with a short-lived
  `frame_url` when returning a recipe. The GET handler itself is Souraneel's
  scope and is not included here.
- Please confirm the actual Transcribe output object location/shape and ensure
  the transcript producer writes `job.transcript_s3_uri` before detect runs.

## Rudransh Omar — ML imputation and frame sampling

- The NLP path consumes this exact impute result shape:
  `{"request_id":"...", "results":[{"id":"q1","grams":{"low":1,"mid":2,"high":3},"confidence":0.8,"method":"dish_stats","n_recipes":20}],"warnings":[]}`.
  Return one result per `to_quantify[].id`, echo `request_id`, and keep unresolved
  results as `"grams": null`, `"method": "unresolved"`.
- Every vague item now optionally includes `occurrence`, `occurrences`, and
  `stated_other_grams`. Occurrence is one-based among all mentions of that
  canonical ingredient; `occurrences` is the count of all its known and vague
  additions; `stated_other_grams` is the sum of its exact known additions.
  These fields let imputation share one ingredient budget across repeated adds.
  Please confirm whether your Lambda consumes these fields and how it splits a
  predicted total between repeated vague occurrences.
- Please share one sanitized real frame-sampler result. The expected fields are
  `visual.items[]` with an `id` matching a vague request item (or an
  `ingredient` name), plus optional `visual_cue`, `frame_s3_uri`, and
  `chunk_index`.
- The request currently supports the 29 dish/anchor pairs from the branch
  statistics; please flag any unsupported dish/ingredient combinations.

## Anurag — frontend

- See [final_recipe_example.json](final_recipe_example.json) for the persisted
  GET response shape.
- Read `steps[].text` for the transcript-preserving recipe instructions;
  `ingredients[]` contains one row per addition and `ingredient_totals[]`
  combines repeated ingredient amounts. Display `flag_for_user` and
  `warnings[]` for unresolved/low-confidence quantities.
- `frame_s3_uri` is stored for traceability. The backend GET handler should
  provide a temporary `frame_url`; use that URL for image rendering.
