from __future__ import annotations

import json
import logging
import re
from typing import Any

from andaaz_nlp import build_ml_request, validate_model
from handlers.common import (
    bedrock_runtime,
    env,
    job_id_from,
    log_event,
    mark_failed,
    s3_client,
    s3_location,
    set_status,
    unwrap,
)
from llm_extractor import annotate_occurrences, build_ml_request_llm


def _transcribe_chunks(document: dict) -> list[dict]:
    results = document.get("results") or {}
    items = results.get("items") or []
    chunks: list[dict] = []
    words: list[str] = []
    first_start: float | None = None
    last_end = 0.0

    def flush() -> None:
        nonlocal words, first_start, last_end
        text = " ".join(words).strip()
        if text:
            chunks.append({
                "text": text,
                "timestamp_sec": first_start or 0.0,
                "end_sec": last_end,
            })
        words = []
        first_start = None
        last_end = 0.0

    for item in items:
        alternatives = item.get("alternatives") or []
        if not alternatives:
            continue
        content = str(alternatives[0].get("content", ""))
        item_type = item.get("type")
        if item_type == "punctuation":
            if words:
                words[-1] += content
            if content and re.search(r"[.!?।॥]", content):
                flush()
            continue
        if not content:
            continue
        if first_start is None and item.get("start_time") is not None:
            first_start = float(item["start_time"])
        if item.get("end_time") is not None:
            last_end = float(item["end_time"])
        words.append(content)
    flush()
    if not chunks:
        transcript_text = (results.get("transcripts") or [{}])[0].get("transcript", "")
        if transcript_text.strip():
            return [{"text": transcript_text.strip(), "timestamp_sec": 0.0, "end_sec": 0.0}]
        raise ValueError("Transcribe output contains no usable transcript items.")
    return chunks


def _load_transcript(event: dict, job: dict) -> tuple[Any, str]:
    if isinstance(event.get("segments"), list) and event.get("text"):
        chunks = []
        for segment in event["segments"]:
            if not isinstance(segment, dict):
                continue
            text = str(segment.get("text") or "").strip()
            if not text:
                continue
            try:
                timestamp = float(segment.get("t_start", 0.0))
                end = float(segment.get("t_end", timestamp))
            except (TypeError, ValueError):
                timestamp = 0.0
                end = 0.0
            chunks.append({
                "text": text,
                "timestamp_sec": timestamp,
                "end_sec": end,
            })
        if chunks:
            return chunks, str(event.get("transcript_s3_uri") or "")
    if isinstance(event.get("text"), str) and event["text"].strip():
        return [{
            "text": event["text"].strip(),
            "timestamp_sec": 0.0,
            "end_sec": 0.0,
        }], str(event.get("transcript_s3_uri") or "")
    if "transcript" in event:
        transcript = event["transcript"]
        if isinstance(transcript, dict) and "results" in transcript:
            return _transcribe_chunks(transcript), str(event.get("transcript_s3_uri", ""))
        return transcript, str(event.get("transcript_s3_uri", ""))
    if isinstance(event.get("chunks"), list):
        return event["chunks"], ""
    uri = job.get("transcript_s3_uri") or event.get("transcript_s3_uri")
    if uri:
        bucket, key = s3_location(str(uri))
    else:
        bucket = str(job.get("bucket") or env("S3_BUCKET", required=True))
        job_id = job_id_from(event, job)
        key = f"transcripts/{job_id}.json"
    response = s3_client().get_object(Bucket=bucket, Key=key)
    payload = json.loads(response["Body"].read().decode("utf-8"))
    if isinstance(payload, dict) and "results" in payload:
        return _transcribe_chunks(payload), f"s3://{bucket}/{key}"
    if isinstance(payload, dict) and "transcript" in payload:
        return payload["transcript"], f"s3://{bucket}/{key}"
    raise ValueError("Transcript S3 object is not a supported Transcribe JSON document.")


def _llm_caller(model_id: str):
    def call(system: str, user: str, schema: dict) -> dict:
        client = bedrock_runtime()
        # Reuse the existing model adapter's request contract with this lazy client.
        from llm_extractor import _bedrock_call_with_client

        return _bedrock_call_with_client(client, model_id, system, user, schema)

    return call


def lambda_handler(event: dict, context: Any = None) -> dict:
    job = event.get("job") if isinstance(event, dict) else None
    job = job if isinstance(job, dict) else {}
    job_id = job_id_from(event, job)
    try:
        if job_id:
            try:
                set_status(job_id, "DETECTING")
            except Exception as status_exc:
                log_event(
                    logging.WARNING,
                    "Failed to write intermediate DETECTING status",
                    job_id,
                    error=str(status_exc),
                )
        transcript, transcript_uri = _load_transcript(event, job)
        extractor = str(env("EXTRACTOR", "auto")).lower()
        model_id = env("BEDROCK_MODEL_ID")
        use_llm = extractor == "llm" or (extractor == "auto" and bool(model_id))
        if extractor not in {"auto", "llm", "regex"}:
            raise ValueError("EXTRACTOR must be one of: auto, llm, regex.")
        if use_llm:
            if not model_id:
                raise RuntimeError("EXTRACTOR=llm requires BEDROCK_MODEL_ID.")
            request = build_ml_request_llm(
                transcript,
                _llm_caller(model_id),
                dish_hint=event.get("dish_hint"),
                fallback=build_ml_request,
            )
        else:
            request = build_ml_request(transcript, dish_hint=event.get("dish_hint"))

        validation_errors = validate_model(request, "ml_request")
        if validation_errors:
            raise ValueError("ML request validation failed: " + "; ".join(validation_errors))
        request = annotate_occurrences(request)
        validation_errors = validate_model(request, "ml_request")
        if validation_errors:
            raise ValueError("Annotated ML request validation failed: " + "; ".join(validation_errors))
        if len(json.dumps(request, ensure_ascii=False).encode("utf-8")) >= 200_000:
            raise ValueError("ML request exceeds the 200 KB Step Functions payload limit.")
        if job_id:
            bucket = str(job.get("bucket") or env("S3_BUCKET", required=True))
            s3_client().put_object(
                Bucket=bucket,
                Key=f"transcripts/{job_id}.ml_request.json",
                Body=json.dumps(request, ensure_ascii=False).encode("utf-8"),
                ContentType="application/json",
            )
        log_event(
            logging.INFO,
            "ML request extracted",
            job_id,
            extractor="llm" if use_llm else "regex",
            transcript_s3_uri=transcript_uri,
            vague_items=len(request.get("to_quantify", [])),
        )
        return request
    except Exception as exc:
        log_event(logging.ERROR, "Transcript detection failed", job_id, error=str(exc))
        try:
            mark_failed(job_id, exc)
        except Exception as status_exc:
            log_event(logging.ERROR, "Failed to write job failure status", job_id, error=str(status_exc))
        raise
