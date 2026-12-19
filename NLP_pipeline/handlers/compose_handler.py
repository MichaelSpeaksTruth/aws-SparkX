from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from andaaz_nlp import build_recipe, validate_model
from handlers.common import (
    DecimalJSONEncoder,
    env,
    job_id_from,
    jobs_table,
    log_event,
    mark_failed,
    s3_client,
    set_status,
    to_dynamo,
)
from llm_extractor import summarize_ingredients


def _result_ids_match(ml_request: dict, ml_response: dict) -> None:
    if ml_response.get("request_id") != ml_request.get("request_id"):
        raise ValueError("ML response request_id does not match ML request.")
    expected = [item["id"] for item in ml_request.get("to_quantify", [])]
    actual = [item.get("id") for item in ml_response.get("results", [])]
    if len(actual) != len(set(actual)):
        raise ValueError("ML response contains duplicate result IDs.")
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))
        unexpected = sorted(set(actual) - set(expected))
        raise ValueError(f"ML response result IDs differ; missing={missing}, unexpected={unexpected}.")


def _attach_visuals(recipe: dict, ml_request: dict, visual: Any, job_id: str) -> list[str]:
    if visual is None:
        return []
    warnings = []
    try:
        if not isinstance(visual, dict) or not isinstance(visual.get("items", []), list):
            raise ValueError("visual must be an object containing an items array.")

        request_items = ml_request.get("to_quantify", [])
        by_id = {item["id"]: item for item in request_items}
        rows_by_occurrence = {item["occurrence_id"]: item for item in recipe["ingredients"]}
        request_by_occurrence = {
            item["occurrence_id"]: item
            for item in [
                *ml_request.get("known_ingredients", []),
                *request_items,
            ]
        }
        steps_by_chunk: dict[int, list[dict]] = {}
        for step in recipe["steps"]:
            if isinstance(step.get("chunk_index"), int):
                steps_by_chunk.setdefault(step["chunk_index"], []).append(step)

        for visual_item in visual["items"]:
            if not isinstance(visual_item, dict):
                warnings.append("Ignored a visual item that was not an object.")
                continue
            cue = visual_item.get("visual_cue")
            frame_uri = visual_item.get("frame_s3_uri")
            if cue is None and frame_uri is None:
                continue
            source = by_id.get(str(visual_item.get("id", "")))
            if source:
                target_rows = [rows_by_occurrence[source["occurrence_id"]]]
                chunk_index = source.get("chunk_index")
            else:
                ingredient = visual_item.get("ingredient") or visual_item.get("name")
                if not ingredient:
                    warnings.append("Ignored a visual item without a matching id or ingredient.")
                    continue
                target_rows = [
                    row for row in recipe["ingredients"]
                    if row["name"] == ingredient
                ]
                chunk_index = visual_item.get("chunk_index")
                if not target_rows:
                    warnings.append(f"Ignored visual item for unmatched ingredient {ingredient!r}.")
                    continue
            for row in target_rows:
                if cue is not None:
                    row["visual_cue"] = str(cue)
                if frame_uri is not None:
                    row["frame_s3_uri"] = str(frame_uri)
            target_chunks = {int(chunk_index)} if chunk_index is not None else set()
            for row in target_rows:
                occurrence = request_by_occurrence.get(row["occurrence_id"])
                if occurrence and occurrence.get("chunk_index") is not None:
                    target_chunks.add(int(occurrence["chunk_index"]))
            for target_chunk in target_chunks:
                for step in steps_by_chunk.get(target_chunk, []):
                    if cue is not None:
                        step["visual_cue"] = str(cue)
                    if frame_uri is not None:
                        step["frame_s3_uri"] = str(frame_uri)
    except Exception as exc:
        warnings.append(f"Visual attachment skipped: {exc}")
        log_event(logging.WARNING, "Visual attachment failed; continuing without some cues", job_id, error=str(exc))
    return warnings


def _persist(job_id: str, bucket: str, recipe: dict) -> None:
    now = datetime.now(timezone.utc).isoformat()
    document = {**recipe, "jobId": job_id, "status": "COMPLETED", "completedAt": now}
    encoded = json.dumps(document, cls=DecimalJSONEncoder, ensure_ascii=False).encode("utf-8")
    if len(encoded) >= 200_000:
        raise ValueError("Final recipe exceeds the 200 KB Step Functions payload limit.")

    s3_client().put_object(
        Bucket=bucket,
        Key=f"final-recipes/{job_id}.json",
        Body=encoded,
        ContentType="application/json",
    )

    fields = {
        "title": recipe["title"],
        "dish": recipe["dish"],
        "anchor": recipe["anchor"],
        "ingredients": recipe["ingredients"],
        "ingredient_totals": recipe["ingredient_totals"],
        "steps": recipe["steps"],
        "notes": recipe["notes"],
        "warnings": recipe["warnings"],
        "status": "COMPLETED",
        "completedAt": now,
        "updatedAt": now,
    }
    names = {
        "#st": "status",
        **{
            f"#field{index}": key
            for index, key in enumerate(fields)
            if key != "status"
        },
    }
    assignments = []
    for index, key in enumerate(fields):
        if key == "status":
            assignments.append(f"#st = :value{index}")
        else:
            assignments.append(f"#field{index} = :value{index}")
    jobs_table().update_item(
        Key={"jobId": job_id},
        UpdateExpression=f"SET {', '.join(assignments)}",
        ExpressionAttributeNames=names,
        ExpressionAttributeValues={
            f":value{index}": to_dynamo(value)
            for index, value in enumerate(fields.values())
        },
    )


def lambda_handler(event: dict, context: Any = None) -> dict:
    state = event if isinstance(event, dict) else {}
    job_id = job_id_from(state)
    try:
        if job_id:
            try:
                set_status(job_id, "COMPOSING")
            except Exception as status_exc:
                log_event(
                    logging.WARNING,
                    "Failed to write intermediate COMPOSING status",
                    job_id,
                    error=str(status_exc),
                )
        ml_request = state.get("ml_request")
        ml_response = state.get("ml_response")
        if ml_request is None and "request_id" in state and "to_quantify" in state:
            ml_request = state
        if ml_response is None and "results" in state and "request_id" in state:
            ml_response = state
        if not isinstance(ml_request, dict) or not isinstance(ml_response, dict):
            raise ValueError("Compose requires ml_request and ml_response objects.")
        if not job_id:
            job_id = str(state.get("jobId") or "")
        if not job_id:
            raise ValueError("Compose event must include job.jobId or jobId.")

        _result_ids_match(ml_request, ml_response)
        response_errors = validate_model(ml_response, "ml_response")
        if response_errors:
            raise ValueError("ML response validation failed: " + "; ".join(response_errors))
        recipe = build_recipe(ml_request, ml_response)

        source_steps = ml_request.get("steps", [])
        for index, step in enumerate(recipe["steps"]):
            if index < len(source_steps):
                step["chunk_index"] = source_steps[index].get("chunk_index", index)
            else:
                step["chunk_index"] = index

        visual_warnings = _attach_visuals(recipe, ml_request, state.get("visual"), job_id)
        recipe.update({
            "dish": ml_request.get("dish"),
            "anchor": ml_request.get("anchor"),
            "ingredient_totals": summarize_ingredients(recipe["ingredients"]),
            "warnings": [
                *ml_request.get("warnings", []),
                *ml_response.get("warnings", []),
                *visual_warnings,
            ],
        })
        errors = validate_model(recipe, "final_recipe")
        if errors:
            raise ValueError("Final recipe validation failed: " + "; ".join(errors))
        if len(json.dumps(recipe, ensure_ascii=False).encode("utf-8")) >= 200_000:
            raise ValueError("Composed recipe exceeds the 200 KB Step Functions payload limit.")

        bucket = str((state.get("job") or {}).get("bucket") or env("S3_BUCKET", required=True))
        _persist(job_id, bucket, recipe)
        log_event(logging.INFO, "Recipe composed", job_id, ingredient_rows=len(recipe["ingredients"]))
        return {"jobId": job_id, "status": "COMPLETED"}
    except Exception as exc:
        log_event(logging.ERROR, "Recipe composition failed", job_id, error=str(exc))
        try:
            mark_failed(job_id, exc)
        except Exception as status_exc:
            log_event(logging.ERROR, "Failed to write job failure status", job_id, error=str(status_exc))
        raise
