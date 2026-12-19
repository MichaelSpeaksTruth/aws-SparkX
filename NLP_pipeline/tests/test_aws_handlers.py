from __future__ import annotations

import io
import json
from decimal import Decimal

import pytest

from handlers import common
from handlers.compose_handler import lambda_handler as compose_handler
from handlers.detect_handler import _transcribe_chunks, lambda_handler as detect_handler
from llm_extractor import annotate_occurrences, summarize_ingredients
from mock_ml import mock_ml_response
from andaaz_nlp import build_ml_request


class FakeTable:
    def __init__(self):
        self.updates = []

    def update_item(self, **kwargs):
        self.updates.append(kwargs)
        return {}


class FakeDynamo:
    def __init__(self, table):
        self.table = table

    def Table(self, name):
        assert name == "RecipesAndJobs"
        return self.table


class FakeS3:
    def __init__(self, objects=None):
        self.objects = objects or {}
        self.puts = []

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, **kwargs):
        self.puts.append(kwargs)
        self.objects[(kwargs["Bucket"], kwargs["Key"])] = kwargs["Body"]
        return {}


@pytest.fixture
def aws_fakes(monkeypatch):
    table = FakeTable()
    s3 = FakeS3()
    monkeypatch.setattr(common, "DDB_RESOURCE", FakeDynamo(table))
    monkeypatch.setattr(common, "S3_CLIENT", s3)
    monkeypatch.setenv("JOBS_TABLE", "RecipesAndJobs")
    monkeypatch.setenv("S3_BUCKET", "recipe-test")
    return table, s3


def _transcribe_json():
    return {
        "results": {
            "items": [
                {"type": "pronunciation", "start_time": "0.0", "end_time": "0.2", "alternatives": [{"content": "Ek"}]},
                {"type": "pronunciation", "start_time": "0.3", "end_time": "0.6", "alternatives": [{"content": "kilo"}]},
                {"type": "pronunciation", "start_time": "0.7", "end_time": "1.0", "alternatives": [{"content": "gajar"}]},
                {"type": "pronunciation", "start_time": "1.1", "end_time": "1.3", "alternatives": [{"content": "lo"}]},
                {"type": "punctuation", "alternatives": [{"content": "."}]},
                {"type": "pronunciation", "start_time": "2.0", "end_time": "2.4", "alternatives": [{"content": "Thoda"}]},
                {"type": "pronunciation", "start_time": "2.5", "end_time": "2.7", "alternatives": [{"content": "sa"}]},
                {"type": "pronunciation", "start_time": "2.8", "end_time": "3.1", "alternatives": [{"content": "ghee"}]},
                {"type": "punctuation", "alternatives": [{"content": "!"}]},
            ]
        }
    }


def test_transcribe_item_parser_groups_sentence_punctuation():
    chunks = _transcribe_chunks(_transcribe_json())
    assert chunks == [
        {"text": "Ek kilo gajar lo.", "timestamp_sec": 0.0, "end_sec": 1.3},
        {"text": "Thoda sa ghee!", "timestamp_sec": 2.0, "end_sec": 3.1},
    ]


def test_transcribe_item_parser_rejects_empty_output():
    with pytest.raises(ValueError, match="no usable transcript"):
        _transcribe_chunks({"results": {"items": []}})


def test_detect_handler_reads_transcribe_json_and_returns_annotated_request(aws_fakes, monkeypatch):
    table, s3 = aws_fakes
    s3.objects[("recipe-test", "transcripts/job-1.json")] = json.dumps(_transcribe_json()).encode()
    monkeypatch.setenv("EXTRACTOR", "regex")

    request = detect_handler({
        "job": {
            "jobId": "job-1",
            "bucket": "recipe-test",
            "transcript_s3_uri": "s3://recipe-test/transcripts/job-1.json",
        }
    })

    assert request["anchor"]["grams"] == 1000.0
    assert request["to_quantify"][0]["occurrence"] == 1
    assert request["to_quantify"][0]["occurrences"] == 1
    assert request["to_quantify"][0]["stated_other_grams"] == 0
    assert json.loads(s3.objects[("recipe-test", "transcripts/job-1.ml_request.json")]) == request
    assert any("DETECTING" in update["ExpressionAttributeValues"].values() for update in table.updates)


def test_occurrence_annotation_includes_other_stated_amount():
    request = build_ml_request("Ek cup doodh lo. Thoda sa doodh daalo.")
    annotated = annotate_occurrences(request)
    vague = annotated["to_quantify"][0]
    assert vague["occurrence"] == 2
    assert vague["occurrences"] == 2
    assert vague["stated_other_grams"] == pytest.approx(240.0)


def _compose_state(visual=None):
    request = build_ml_request(
        "Ek kilo gajar lo. Thoda sa doodh daalo. Thoda sa doodh aur daalo. Thoda sa doodh baad mein daalo."
    )
    return {
        "job": {"jobId": "job-recipe", "bucket": "recipe-test"},
        "ml_request": request,
        "ml_response": mock_ml_response(request),
        "visual": visual,
    }


def test_compose_handler_attaches_visuals_and_persists_top_level_record(aws_fakes):
    table, s3 = aws_fakes
    state = _compose_state({
        "items": [{
            "id": "q2",
            "visual_cue": "milk added to the pot",
            "frame_s3_uri": "s3://recipe-test/sampled-frames/job-recipe/frame-2.jpg",
        }]
    })
    result = compose_handler(state)

    assert result == {"jobId": "job-recipe", "status": "COMPLETED"}
    final_object = json.loads(s3.objects[("recipe-test", "final-recipes/job-recipe.json")])
    milk_rows = [item for item in final_object["ingredients"] if item["name"] == "doodh"]
    assert len(milk_rows) == 3
    assert len({item["occurrence_id"] for item in milk_rows}) == 3
    assert milk_rows[1]["visual_cue"] == "milk added to the pot"
    assert milk_rows[1]["frame_s3_uri"].endswith("frame-2.jpg")
    assert final_object["ingredient_totals"] == summarize_ingredients(final_object["ingredients"])
    milk_total = next(total for total in final_object["ingredient_totals"] if total["name"] == "doodh")
    assert milk_total["occurrences"] == 3
    assert milk_total["complete"] is True
    assert sum(step.get("visual_cue") == "milk added to the pot" for step in final_object["steps"]) == 1
    completed = table.updates[-1]
    assert "COMPLETED" in completed["ExpressionAttributeValues"].values()
    assert "ingredient_totals" in completed["ExpressionAttributeNames"].values()


def test_compose_handler_succeeds_when_visual_is_absent(aws_fakes):
    _, s3 = aws_fakes
    result = compose_handler(_compose_state(visual=None))
    final_object = json.loads(s3.objects[("recipe-test", "final-recipes/job-recipe.json")])
    assert result["status"] == "COMPLETED"
    assert all("visual_cue" not in item for item in final_object["ingredients"])


def test_compose_visual_shape_error_does_not_fail_recipe(aws_fakes):
    _, s3 = aws_fakes
    result = compose_handler(_compose_state(visual={"items": "not-an-array"}))
    final_object = json.loads(s3.objects[("recipe-test", "final-recipes/job-recipe.json")])
    assert result["status"] == "COMPLETED"
    assert any("Visual attachment skipped" in warning for warning in final_object["warnings"])


def test_compose_accepts_unwrapped_request_and_response(aws_fakes):
    state = _compose_state()
    result = compose_handler({
        "jobId": "job-recipe",
        "ml_request": state["ml_request"],
        "ml_response": state["ml_response"],
    })
    assert result == {"jobId": "job-recipe", "status": "COMPLETED"}


def test_compose_requires_a_result_for_each_vague_item(aws_fakes):
    state = _compose_state()
    state["ml_response"]["results"].pop()
    with pytest.raises(ValueError, match="result IDs differ"):
        compose_handler(state)


def test_unwrap_accepts_wrapped_and_plain_payloads():
    plain = {"request_id": "r1"}
    assert common.unwrap({"ml_request": plain}, "ml_request") is plain
    assert common.unwrap(plain, "ml_request") is plain


def test_decimal_round_trip_and_encoder():
    converted = common.to_dynamo({"a": 1.25, "b": [2.0, 3]})
    assert converted == {"a": Decimal("1.25"), "b": [Decimal("2.0"), 3]}
    restored = json.loads(json.dumps(converted, cls=common.DecimalJSONEncoder))
    assert restored == {"a": 1.25, "b": [2.0, 3]}


def test_summarize_ingredients_marks_partial_totals():
    result = summarize_ingredients([
        {"name": "doodh", "grams": {"low": 10, "mid": 20, "high": 30}},
        {"name": "doodh", "grams": None},
    ])[0]
    assert result["grams"] == {"low": 10, "mid": 20, "high": 30}
    assert result["unresolved_occurrences"] == 1
    assert result["complete"] is False
