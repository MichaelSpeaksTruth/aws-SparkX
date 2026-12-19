from __future__ import annotations

import json
import logging
import math
import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

DDB_RESOURCE = None
S3_CLIENT = None
BEDROCK_RUNTIME = None
LOGGER = logging.getLogger("andaaz_nlp")
LOGGER.setLevel(logging.INFO)


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(f"Required environment variable {name} is not set.")
    return value


def _boto3():
    import boto3

    return boto3


def ddb_resource():
    global DDB_RESOURCE
    if DDB_RESOURCE is None:
        DDB_RESOURCE = _boto3().resource("dynamodb")
    return DDB_RESOURCE


def s3_client():
    global S3_CLIENT
    if S3_CLIENT is None:
        S3_CLIENT = _boto3().client("s3")
    return S3_CLIENT


def bedrock_runtime():
    global BEDROCK_RUNTIME
    if BEDROCK_RUNTIME is None:
        BEDROCK_RUNTIME = _boto3().client("bedrock-runtime")
    return BEDROCK_RUNTIME


def jobs_table():
    table_name = env("JOBS_TABLE", "RecipesAndJobs", required=True)
    return ddb_resource().Table(table_name)


def set_status(job_id: str, status: str, **extra: Any) -> None:
    if not job_id:
        raise ValueError("jobId is required to update job status.")
    names = {"#st": "status", "#updatedAt": "updatedAt"}
    values: dict[str, Any] = {
        ":status": status,
        ":updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    assignments = ["#st = :status", "#updatedAt = :updatedAt"]
    for index, (key, value) in enumerate(extra.items()):
        name_token = f"#field{index}"
        value_token = f":value{index}"
        names[name_token] = key
        values[value_token] = to_dynamo(value)
        assignments.append(f"{name_token} = {value_token}")
    jobs_table().update_item(
        Key={"jobId": job_id},
        UpdateExpression="SET " + ", ".join(assignments),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def to_dynamo(value: Any) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return Decimal(str(value))
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, dict):
        return {str(key): to_dynamo(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_dynamo(item) for item in value]
    return value


class DecimalJSONEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            if not obj.is_finite():
                return None
            return int(obj) if obj == obj.to_integral_value() else float(obj)
        return super().default(obj)


def dumps_json(value: Any, **kwargs: Any) -> str:
    return json.dumps(value, cls=DecimalJSONEncoder, ensure_ascii=False, **kwargs)


def unwrap(event: dict, key: str) -> dict:
    if not isinstance(event, dict):
        raise TypeError("Lambda event must be a JSON object.")
    nested = event.get(key)
    return nested if isinstance(nested, dict) else event


def job_id_from(event: dict, job: dict | None = None) -> str:
    selected_job = job if isinstance(job, dict) else event.get("job", {})
    job_id = selected_job.get("jobId") if isinstance(selected_job, dict) else None
    return str(job_id or event.get("jobId") or "")


def log_event(level: int, message: str, job_id: str | None = None, **fields: Any) -> None:
    payload = {"message": message, "jobId": job_id or "unknown", **fields}
    LOGGER.log(level, dumps_json(payload))


def s3_location(uri: str) -> tuple[str, str]:
    if not uri.startswith("s3://"):
        raise ValueError(f"Expected an S3 URI, got {uri!r}.")
    bucket, separator, key = uri[5:].partition("/")
    if not bucket or not separator or not key:
        raise ValueError(f"Invalid S3 URI: {uri!r}.")
    return bucket, key


def mark_failed(job_id: str, error: Exception) -> None:
    if not job_id:
        return
    set_status(job_id, "FAILED", error=str(error)[:1000])
