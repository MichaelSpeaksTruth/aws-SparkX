"""Phase 6 tests for Frame Sampler + Bedrock Converse vision cues."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import boto3
import pytest
from moto import mock_aws

from src.frame_sampler.handler import (
    MAX_FRAMES_PER_VIDEO,
    build_vision_prompt,
    extract_frame_ffmpeg,
    lambda_handler,
    parse_s3_uri,
    sample_frames,
)


class FakeBedrockSuccess:
    """Captures Bedrock converse() calls and returns a one-sentence cue."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def converse(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        return {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {"text": "A tablespoon of melted golden ghee is being poured onto bright orange grated carrots."}
                    ],
                }
            }
        }


class FakeBedrockError:
    """Simulates a Bedrock throttling/permission failure."""

    def converse(self, **kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("AccessDeniedException: Bedrock model not enabled")


def _fake_extractor(video_path: Path, timestamp_s: float, out_path: Path, ffmpeg_bin: str) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(f"FAKE_JPEG@{timestamp_s:.2f}".encode("utf-8"))
    return out_path


def test_parse_s3_uri_and_prompt() -> None:
    assert parse_s3_uri("s3://my-bucket/videos/clip01.mp4") == ("my-bucket", "videos/clip01.mp4")
    with pytest.raises(ValueError):
        parse_s3_uri("https://not-s3/video.mp4")
    prompt = build_vision_prompt("ghee", "thoda sa")
    assert "A cook says 'thoda sa' about ghee." in prompt
    assert "ONE sentence" in prompt


def test_s3_sampling_cap_10_and_bedrock_converse(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "anthropic.claude-3-haiku-test")
    monkeypatch.setenv("FRAMES_BUCKET", "andaaz-frames")

    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="andaaz-videos")
        s3.create_bucket(Bucket="andaaz-frames")
        s3.put_object(Bucket="andaaz-videos", Key="uploads/job42.mp4", Body=b"fake-mp4-bytes")

        items = [
            {"ingredient": "ghee", "vague_word": "thoda sa", "t_start": float(i * 5), "t_end": float(i * 5 + 2)}
            for i in range(12)
        ]
        bedrock = FakeBedrockSuccess()
        out = sample_frames(
            {"video_s3_uri": "s3://andaaz-videos/uploads/job42.mp4", "jobId": "job42", "items": items},
            s3_client=s3,
            bedrock_client=bedrock,
            extractor=_fake_extractor,
        )

        res_items = out["items"]
        assert len(res_items) == 12
        # First 10 capped frames uploaded & described
        assert len(bedrock.calls) == MAX_FRAMES_PER_VIDEO
        for idx in range(MAX_FRAMES_PER_VIDEO):
            assert res_items[idx]["frame_s3_uri"] == f"s3://andaaz-frames/frames/job42/frame_{idx:02d}.jpg"
            assert "melted golden ghee" in res_items[idx]["visual_cue"]
            # Check timestamp offset t_end + 0.5
            expected_ts = f"FAKE_JPEG@{(idx * 5 + 2.5):.2f}".encode("utf-8")
            obj = s3.get_object(Bucket="andaaz-frames", Key=f"frames/job42/frame_{idx:02d}.jpg")
            assert obj["Body"].read() == expected_ts

        # Items past 10-frame cap remain intact with null URI/cue
        for idx in (10, 11):
            assert res_items[idx]["frame_s3_uri"] is None
            assert res_items[idx]["visual_cue"] is None

        # Verify Bedrock converse image block structure
        msg_content = bedrock.calls[0]["messages"][0]["content"]
        assert msg_content[0]["image"]["format"] == "jpeg"
        assert isinstance(msg_content[0]["image"]["source"]["bytes"], bytes)


def test_bedrock_failure_and_missing_video_never_break_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")

    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="andaaz-videos")
        s3.put_object(Bucket="andaaz-videos", Key="v1.mp4", Body=b"mp4")

        items = [{"ingredient": "cheeni", "vague_word": "andaaz se", "t_start": 10.0, "t_end": 11.5}]
        out_err = lambda_handler(
            {"video_s3_uri": "s3://andaaz-videos/v1.mp4", "items": items},
            s3_client=s3,
            bedrock_client=FakeBedrockError(),
        )
        # No ffmpeg in sandbox or Bedrock error -> still returns items cleanly with visual_cue=None
        assert len(out_err["items"]) == 1
        assert out_err["items"][0]["visual_cue"] is None
        assert out_err["items"][0]["ingredient"] == "cheeni"

        # Missing S3 object -> audio-only items still returned with nulls
        out_missing = sample_frames(
            {"video_s3_uri": "s3://andaaz-videos/does_not_exist.mp4", "items": items},
            s3_client=s3,
            bedrock_client=FakeBedrockSuccess(),
            extractor=_fake_extractor,
        )
        assert out_missing["items"][0]["frame_s3_uri"] is None
        assert out_missing["items"][0]["visual_cue"] is None


def test_local_mode_and_ffmpeg_cli_args(tmp_path: Path) -> None:
    clip = tmp_path / "dadi_halwa.mp4"
    clip.write_bytes(b"dummy-video")
    frames_dir = tmp_path / "frames"

    out = sample_frames(
        {
            "jobId": "dadi_halwa",
            "items": [{"ingredient": "ghee", "vague_word": "thoda sa", "t_start": 3.0, "t_end": 4.5}],
        },
        local_video_path=clip,
        local_frames_dir=frames_dir,
        extractor=_fake_extractor,
    )
    assert len(out["items"]) == 1
    assert out["items"][0]["visual_cue"].startswith("[MOCK BEDROCK]")
    saved = Path(out["items"][0]["frame_s3_uri"])
    assert saved.exists()
    assert saved.read_bytes() == b"FAKE_JPEG@5.00"

    # Verify extract_frame_ffmpeg invokes ffmpeg at exact timestamp
    frame_out = tmp_path / "cli_frame.jpg"

    def fake_run(cmd: list[str], **kwargs: Any) -> None:
        assert "-ss" in cmd
        assert cmd[cmd.index("-ss") + 1] == "5.000"
        frame_out.write_bytes(b"jpeg-bytes")

    with patch("src.frame_sampler.handler.subprocess.run", side_effect=fake_run):
        res_path = extract_frame_ffmpeg(clip, 5.0, frame_out, ffmpeg_bin="ffmpeg")
        assert res_path == frame_out


def test_s3_bucket_fallback_frames_prefix_and_jobs_table(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FRAMES_BUCKET", raising=False)
    monkeypatch.setenv("S3_BUCKET", "andaaz-bucket")
    monkeypatch.setenv("FRAMES_PREFIX", "sampled-frames")
    monkeypatch.setenv("JOBS_TABLE", "RecipesAndJobs")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")

    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="andaaz-bucket")
        s3.put_object(Bucket="andaaz-bucket", Key="raw-videos/job-99/clip.mp4", Body=b"mp4")

        ddb = boto3.resource("dynamodb", region_name="us-east-1")
        jobs_tbl = ddb.create_table(
            TableName="RecipesAndJobs",
            KeySchema=[{"AttributeName": "jobId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "jobId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        jobs_tbl.put_item(Item={"jobId": "job-99", "status": "IMPUTING"})

        out = sample_frames(
            {
                "jobId": "job-99",
                "video_s3_uri": "s3://andaaz-bucket/raw-videos/job-99/clip.mp4",
                "items": [{"id": "q1", "name": "ghee", "raw_phrase": "thoda sa", "timestamp_sec": 4.0}],
            },
            s3_client=s3,
            bedrock_client=FakeBedrockSuccess(),
            extractor=_fake_extractor,
            dynamodb_resource=ddb,
        )
        assert out["items"][0]["frame_s3_uri"] == "s3://andaaz-bucket/sampled-frames/job-99/frame_00.jpg"
        assert jobs_tbl.get_item(Key={"jobId": "job-99"})["Item"]["status"] == "SAMPLING_FRAMES"
