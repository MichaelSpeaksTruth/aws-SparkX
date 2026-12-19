"""Local end-to-end contract check for the detect and compose Lambda handlers."""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from handlers import common
from handlers.compose_handler import lambda_handler as compose_handler
from handlers.detect_handler import lambda_handler as detect_handler
from mock_ml import mock_ml_response


class FakeTable:
    def __init__(self) -> None:
        self.updates = []

    def update_item(self, **kwargs):
        self.updates.append(kwargs)
        return {}


class FakeDynamo:
    def __init__(self, table: FakeTable) -> None:
        self.table = table

    def Table(self, name: str):
        if name != "RecipesAndJobs":
            raise AssertionError(f"Unexpected table: {name}")
        return self.table


class FakeS3:
    def __init__(self) -> None:
        self.objects = {}
        self.puts = []

    def get_object(self, Bucket: str, Key: str):
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, **kwargs):
        self.puts.append(kwargs)
        self.objects[(kwargs["Bucket"], kwargs["Key"])] = kwargs["Body"]
        return {}


def main() -> None:
    table = FakeTable()
    s3 = FakeS3()
    common.DDB_RESOURCE = FakeDynamo(table)
    common.S3_CLIENT = s3
    os.environ["JOBS_TABLE"] = "RecipesAndJobs"
    os.environ["S3_BUCKET"] = "andaaz-se-bucket"
    os.environ["EXTRACTOR"] = "regex"

    detect_event = {
        "jobId": "job-123",
        "video_s3_uri": "s3://andaaz-se-bucket/raw-videos/job-123/halwa.mp4",
        "transcript_s3_uri": "s3://andaaz-se-bucket/transcripts/job-123.json",
        "language": "hi-IN",
        "text": "Aaj hum ek kilo gajar ka halwa banayenge. Thoda sa ghee daaliye...",
        "segments": [
            {"t_start": 0.0, "t_end": 4.2, "text": "Aaj hum ek kilo gajar ka halwa banayenge."},
            {"t_start": 4.3, "t_end": 7.8, "text": "Thoda sa ghee daaliye..."},
        ],
    }

    ml_request = detect_handler(detect_event)
    ml_response = mock_ml_response(ml_request)
    compose_result = compose_handler({
        "job": {"jobId": "job-123", "bucket": "andaaz-se-bucket"},
        "ml_request": ml_request,
        "ml_response": ml_response,
        "visual": {
            "items": [
                {
                    "id": ml_request["to_quantify"][0]["id"],
                    "visual_cue": "ghee added to the pan",
                    "frame_s3_uri": "s3://andaaz-se-bucket/sampled-frames/job-123/frame-001.jpg",
                }
            ]
        },
    })

    final_key = ("andaaz-se-bucket", "final-recipes/job-123.json")
    final_recipe = json.loads(s3.objects[final_key])
    assert ml_request["dish"]["name"] == "gajar ka halwa"
    assert ml_request["anchor"]["grams"] == 1000.0
    assert compose_result == {"jobId": "job-123", "status": "COMPLETED"}
    assert final_recipe["status"] == "COMPLETED"
    assert final_recipe["jobId"] == "job-123"

    converted = common.to_dynamo({"finite": 1.25, "nan": float("nan"), "inf": float("inf")})
    assert converted == {"finite": common.Decimal("1.25"), "nan": None, "inf": None}
    print(json.dumps({
        "detect": "ok",
        "compose": "ok",
        "handler": "detect_handler.lambda_handler / compose_handler.lambda_handler",
        "jobId": "job-123",
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
