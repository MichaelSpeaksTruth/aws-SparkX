"""Frame sampler Lambda + Bedrock Converse vision cues (Contract E)."""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Optional

import boto3

logger = logging.getLogger(__name__)

MAX_FRAMES_PER_VIDEO = 10
DEFAULT_REAL_DIR = Path("data/real")
DEFAULT_LOCAL_FRAMES_DIR = Path("out/frames")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi", ".webm")

FrameExtractor = Callable[[Path, float, Path, str], Path]


class MockBedrockClient:
    """Offline mock of boto3 bedrock-runtime client for local clip testing."""

    def converse(self, **kwargs: Any) -> dict[str, Any]:
        messages = kwargs.get("messages") or []
        prompt_text = ""
        for block in messages[0].get("content", []):
            if "text" in block:
                prompt_text = block["text"]
        return {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "text": (
                                "[MOCK BEDROCK] Frame sampled cleanly; spoon/pan cue "
                                f"ready for prompt: {prompt_text[:60]}..."
                            )
                        }
                    ],
                }
            }
        }


def resolve_ffmpeg_bin(explicit: Optional[str] = None) -> str:
    """Find ffmpeg binary from explicit arg, FFMPEG_BIN env, PATH, or Lambda /opt/bin."""
    if explicit:
        return explicit
    env_bin = os.environ.get("FFMPEG_BIN", "").strip()
    if env_bin:
        return env_bin
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    lambda_layer_bin = Path("/opt/bin/ffmpeg")
    if lambda_layer_bin.exists():
        return str(lambda_layer_bin)
    return "ffmpeg"


def parse_s3_uri(uri: str) -> tuple[str, str]:
    """Parse 's3://bucket/key' into (bucket, key)."""
    if not uri or not uri.startswith("s3://"):
        raise ValueError(f"Invalid S3 URI: {uri!r}")
    rest = uri[len("s3://") :]
    if "/" not in rest:
        raise ValueError(f"S3 URI missing object key: {uri!r}")
    bucket, key = rest.split("/", 1)
    if not bucket or not key:
        raise ValueError(f"Invalid S3 URI: {uri!r}")
    return bucket, key


def infer_job_id(event: dict[str, Any], video_key: str) -> str:
    """Infer jobId from event or video key stem."""
    explicit = event.get("jobId") or event.get("job_id")
    if explicit:
        return str(explicit).strip()
    stem = Path(video_key).stem.strip()
    return stem or "job"


def build_vision_prompt(ingredient: str, vague_word: str) -> str:
    """Build the exact single-sentence Bedrock multimodal prompt."""
    return (
        f"A cook says '{vague_word}' about {ingredient}. "
        "Describe in ONE sentence what is being added (spoon/pinch/handful), "
        "and the colour and texture of the pan contents. "
        "Only describe what is visible; if unclear say so."
    )


def extract_frame_ffmpeg(
    video_path: Path,
    timestamp_s: float,
    out_path: Path,
    ffmpeg_bin: str = "ffmpeg",
) -> Path:
    """Extract a single JPEG frame at timestamp_s using ffmpeg."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ts = max(0.0, float(timestamp_s))
    cmd = [
        ffmpeg_bin,
        "-y",
        "-ss",
        f"{ts:.3f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise RuntimeError(f"ffmpeg produced empty frame at {out_path}")
    return out_path


def describe_frame_with_bedrock(
    image_bytes: bytes,
    ingredient: str,
    vague_word: str,
    bedrock_client: Any,
    model_id: str,
    image_format: str = "jpeg",
) -> Optional[str]:
    """Call Bedrock Converse API with an image block and return one-sentence cue or None."""
    if not model_id:
        logger.warning("BEDROCK_MODEL_ID is not set; returning visual_cue=None")
        return None
    prompt = build_vision_prompt(ingredient=ingredient, vague_word=vague_word)
    try:
        response = bedrock_client.converse(
            modelId=model_id,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "image": {
                                "format": image_format,
                                "source": {"bytes": image_bytes},
                            }
                        },
                        {"text": prompt},
                    ],
                }
            ],
            inferenceConfig={"maxTokens": 120, "temperature": 0.2},
        )
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        texts = [str(b["text"]).strip() for b in blocks if isinstance(b, dict) and b.get("text")]
        cue = " ".join(" ".join(texts).split())
        return cue or None
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("Bedrock vision call failed (%s); returning visual_cue=None", exc)
        return None


def _update_job_status(
    event: dict[str, Any],
    status: str,
    dynamodb_resource: Any = None,
) -> None:
    """Optionally update RecipesAndJobs status when JOBS_TABLE and jobId are present."""
    table_name = os.environ.get("JOBS_TABLE", "").strip()
    job_id = str(event.get("jobId") or event.get("job_id") or "").strip()
    if not table_name or not job_id:
        return
    try:
        ddb = dynamodb_resource or boto3.resource("dynamodb")
        ddb.Table(table_name).update_item(
            Key={"jobId": job_id},
            UpdateExpression="SET #st = :s",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={":s": status},
        )
    except Exception as exc:
        logger.warning("Failed to update JOBS_TABLE=%s for jobId=%s: %s", table_name, job_id, exc)


def sample_frames(
    event: dict[str, Any],
    s3_client: Any = None,
    bedrock_client: Any = None,
    ffmpeg_bin: Optional[str] = None,
    extractor: Optional[FrameExtractor] = None,
    local_video_path: Optional[Path] = None,
    local_frames_dir: Optional[Path] = None,
    dynamodb_resource: Any = None,
) -> dict[str, list[dict[str, Any]]]:
    """Sample up to 10 key frames (t_end + 0.5s) and enrich items with visual cues.

    Never raises on media or Bedrock errors: failed items retain their input
    fields with frame_s3_uri=None and/or visual_cue=None so the audio-only
    pipeline stays intact.
    """
    _update_job_status(event, "SAMPLING_FRAMES", dynamodb_resource=dynamodb_resource)
    items = list(event.get("items") or [])
    if not items:
        return {"items": []}

    use_local = local_video_path is not None
    active_ffmpeg = resolve_ffmpeg_bin(ffmpeg_bin)
    extract_fn = extractor or extract_frame_ffmpeg
    model_id = os.environ.get("BEDROCK_MODEL_ID", "").strip()

    if use_local:
        assert local_video_path is not None
        video_path = Path(local_video_path)
        job_id = infer_job_id(event, video_path.name)
        frames_dir = (local_frames_dir or DEFAULT_LOCAL_FRAMES_DIR) / job_id
        frames_bucket = ""
        video_ready = video_path.exists()
        if not video_ready:
            logger.warning("Local video missing: %s", video_path)
    else:
        s3 = s3_client or boto3.client("s3")
        video_ready = False
        video_bucket = ""
        video_key = ""
        try:
            video_bucket, video_key = parse_s3_uri(str(event.get("video_s3_uri", "")))
            job_id = infer_job_id(event, video_key)
            frames_bucket = (
                os.environ.get("FRAMES_BUCKET", "").strip()
                or os.environ.get("S3_BUCKET", "").strip()
                or video_bucket
            )
        except Exception as exc:
            logger.warning("Invalid video_s3_uri (%s); returning null cues", exc)
            return {
                "items": [{**item, "frame_s3_uri": None, "visual_cue": None} for item in items]
            }

    if bedrock_client is None and not use_local:
        bedrock_client = boto3.client("bedrock-runtime")
    elif bedrock_client is None and use_local:
        bedrock_client = MockBedrockClient()
        model_id = model_id or "mock-bedrock-vision"

    enriched: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        if not use_local:
            video_path = tmp_dir / (Path(video_key).name or "video.mp4")
            try:
                s3.download_file(video_bucket, video_key, str(video_path))
                video_ready = video_path.exists()
            except Exception as exc:
                logger.warning("Failed to download s3://%s/%s: %s", video_bucket, video_key, exc)
                video_ready = False

        for idx, item in enumerate(items):
            out_item = dict(item)
            if idx >= MAX_FRAMES_PER_VIDEO or not video_ready:
                out_item["frame_s3_uri"] = None
                out_item["visual_cue"] = None
                enriched.append(out_item)
                continue

            try:
                t_ref = float(
                    item.get("t_end", item.get("t_start", item.get("timestamp_sec", 0.0)))
                )
                ts = max(0.0, t_ref + 0.5)
                frame_name = f"frame_{idx:02d}.jpg"
                target_frame = (frames_dir / frame_name) if use_local else (tmp_dir / frame_name)
                extract_fn(video_path, ts, target_frame, active_ffmpeg)
                image_bytes = target_frame.read_bytes()
            except Exception as exc:
                logger.warning("Frame extraction failed for item %d (%s)", idx, exc)
                out_item["frame_s3_uri"] = None
                out_item["visual_cue"] = None
                enriched.append(out_item)
                continue

            if use_local:
                frame_uri: Optional[str] = target_frame.as_posix()
            else:
                frames_prefix = os.environ.get("FRAMES_PREFIX", "frames").strip().strip("/") or "frames"
                s3_key = f"{frames_prefix}/{job_id}/{frame_name}"
                try:
                    s3.put_object(
                        Bucket=frames_bucket,
                        Key=s3_key,
                        Body=image_bytes,
                        ContentType="image/jpeg",
                    )
                    frame_uri = f"s3://{frames_bucket}/{s3_key}"
                except Exception as exc:
                    logger.warning("Failed to upload frame to S3 (%s)", exc)
                    frame_uri = None

            cue = describe_frame_with_bedrock(
                image_bytes=image_bytes,
                ingredient=str(item.get("ingredient", item.get("name", ""))),
                vague_word=str(item.get("vague_word", item.get("raw_phrase", ""))),
                bedrock_client=bedrock_client,
                model_id=model_id,
            )
            out_item["frame_s3_uri"] = frame_uri
            out_item["visual_cue"] = cue
            enriched.append(out_item)

    return {"items": enriched}


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    s3_client: Any = None,
    bedrock_client: Any = None,
    dynamodb_resource: Any = None,
) -> dict[str, list[dict[str, Any]]]:
    """AWS Lambda entrypoint for Contract E Frame Sampler."""
    return sample_frames(
        event=event,
        s3_client=s3_client,
        bedrock_client=bedrock_client,
        dynamodb_resource=dynamodb_resource,
    )


def find_local_clip(real_dir: Path = DEFAULT_REAL_DIR) -> Optional[Path]:
    """Return the first video clip in data/real/, or None if none exist."""
    if not real_dir.exists():
        return None
    for path in sorted(real_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
            return path
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Frame Sampler locally on a clip in data/real/")
    parser.add_argument("--video", type=Path, default=None, help="Path to local video clip")
    args = parser.parse_args()

    clip = args.video or find_local_clip()
    if clip is None or not clip.exists():
        print(
            "No video clip found in data/real/. Drop an .mp4/.mov clip into data/real/ "
            "or pass --video <path> to test local frame extraction."
        )
        return

    sample_event = {
        "jobId": clip.stem,
        "items": [
            {"ingredient": "ghee", "vague_word": "thoda sa", "t_start": 1.0, "t_end": 2.0},
            {"ingredient": "cheeni", "vague_word": "andaaz se", "t_start": 4.0, "t_end": 5.0},
        ],
    }
    res = sample_frames(sample_event, local_video_path=clip)
    for item in res["items"]:
        print(item)


if __name__ == "__main__":
    main()
