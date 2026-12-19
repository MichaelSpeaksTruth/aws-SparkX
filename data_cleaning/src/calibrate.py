"""Personal spoon/vague-word calibration math (Contract D)."""

from __future__ import annotations

import json
import math
from typing import Any, Optional

MIN_MULTIPLIER = 0.3
MAX_MULTIPLIER = 3.0


def _validate_positive_finite(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a positive number, got bool")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive number, got {value!r}") from exc
    if not math.isfinite(num) or num <= 0:
        raise ValueError(f"{name} must be strictly positive and finite, got {value!r}")
    return num


def calibrate(
    personal: Optional[dict[str, float]],
    vague_word: str,
    measured_g: float,
    predicted_best_g: float,
) -> dict[str, float]:
    """Update a user's personal vague-word multiplier via EMA.

    Formula:
        new = 0.5 * prev + 0.5 * (measured_g / predicted_best_g)
    Clamped to [0.3, 3.0] to prevent extreme jumps from noisy measurements.
    """
    word = str(vague_word).strip().lower()
    if not word:
        raise ValueError("vague_word must be a non-empty string")

    measured = _validate_positive_finite(measured_g, "measured_g")
    predicted = _validate_positive_finite(predicted_best_g, "predicted_best_g")

    updated: dict[str, float] = {}
    if personal:
        for k, v in personal.items():
            key = str(k).strip().lower()
            if key:
                updated[key] = _validate_positive_finite(v, f"personal[{key!r}]")

    prev = updated.get(word, 1.0)
    ratio = measured / predicted
    new_mult = 0.5 * prev + 0.5 * ratio
    clamped = round(max(MIN_MULTIPLIER, min(MAX_MULTIPLIER, new_mult)), 4)

    updated[word] = clamped
    return updated


def handle_calibrate_event(event: dict[str, Any]) -> dict[str, Any]:
    """Process a Contract D calibration payload (supports direct or API Gateway proxy)."""
    payload = event
    is_apigw = "body" in event and isinstance(event["body"], str)
    if is_apigw:
        payload = json.loads(event["body"] or "{}")

    try:
        updated = calibrate(
            personal=payload.get("personal"),
            vague_word=payload.get("vague_word", ""),
            measured_g=payload.get("measured_g"),
            predicted_best_g=payload.get("predicted_best_g"),
        )
    except ValueError as exc:
        if is_apigw:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": str(exc)}),
            }
        raise

    result = {"personal": updated}
    if is_apigw:
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result),
        }
    return result


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """AWS Lambda entrypoint for POST /calibrate."""
    return handle_calibrate_event(event)
