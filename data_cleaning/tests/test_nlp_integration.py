"""End-to-end compatibility tests against Manish's untouched NLP_pipeline.zip."""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from src.frame_sampler.handler import sample_frames
from src.lambda_impute.handler import CsvLookupStore, lambda_handler

NLP_ZIP_PATH = Path(
    r"C:\Users\abc10\.gemini\antigravity\brain\54147b4c-600a-47b8-bccf-06bc11ca6fb0\.user_uploaded\media_1797670024053_cfab946c.zip"
)


def _load_nlp_module(tmp_path: Path) -> Any:
    """Extract Manish's untouched NLP_pipeline.zip to tmp_path and import andaaz_nlp."""
    if not NLP_ZIP_PATH.exists():
        pytest.skip(f"NLP_pipeline.zip not available at {NLP_ZIP_PATH}")
    nlp_dir = tmp_path / "nlp_pkg"
    nlp_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(NLP_ZIP_PATH) as zf:
        zf.extractall(nlp_dir)
    if str(nlp_dir) not in sys.path:
        sys.path.insert(0, str(nlp_dir))
    import importlib

    if "andaaz_nlp" in sys.modules:
        del sys.modules["andaaz_nlp"]
    return importlib.import_module("andaaz_nlp")


def test_end_to_end_manish_nlp_gajar_halwa_and_labelled_cases(tmp_path: Path) -> None:
    nlp = _load_nlp_module(tmp_path)
    store = CsvLookupStore()

    # Case 1: Gajar ka halwa (1 kg anchor + thoda sa ghee + unspecified doodh)
    req1 = nlp.build_ml_request(
        "Ek kilo gajar kaddukas kar lo. Ab thoda sa ghee daalo. Phir doodh daal ke pakne do jab tak gaadha na ho jaaye.",
        dish_hint="gajar ka halwa",
    )
    resp1 = lambda_handler(req1, store=store)
    assert resp1["request_id"] == req1["request_id"]
    assert nlp.validate_model(resp1, "ml_response") == []

    recipe1 = nlp.build_recipe(req1, resp1)
    assert nlp.validate_model(recipe1, "final_recipe") == []
    ghee_ing = next(i for i in recipe1["ingredients"] if i["name"] == "ghee")
    doodh_ing = next(i for i in recipe1["ingredients"] if i["name"] == "doodh")
    ghee_stats = store.get_ingredient_stats("gajar ka halwa", "ghee")
    assert ghee_stats is not None
    assert ghee_ing["grams"]["low"] == pytest.approx(ghee_stats.p25_per_kg)
    assert ghee_ing["grams"]["mid"] == pytest.approx(ghee_stats.p25_per_kg)
    assert ghee_ing["grams"]["high"] == pytest.approx(ghee_stats.p75_per_kg)
    assert doodh_ing["grams"] is not None

    # Case 2: Gajar ka halwa with cheeni, khoya, and chutki bhar elaichi
    req2 = nlp.build_ml_request(
        "Ek kilo gajar liya hai. Andaaz se cheeni, thoda sa khoya, aur chutki bhar elaichi daalo.",
        dish_hint="gajar ka halwa",
    )
    resp2 = lambda_handler(req2, store=store)
    assert nlp.validate_model(resp2, "ml_response") == []
    recipe2 = nlp.build_recipe(req2, resp2)
    assert nlp.validate_model(recipe2, "final_recipe") == []
    khoya_ing = next(i for i in recipe2["ingredients"] if i["name"] == "khoya")
    elaichi_ing = next(i for i in recipe2["ingredients"] if i["name"] == "elaichi")
    assert khoya_ing["grams"] is not None
    assert elaichi_ing["grams"] == {"low": 0.5, "mid": 0.5, "high": 0.5}

    # Case 3: No anchor -> must not crash; returns unresolved cleanly
    req3 = nlp.build_ml_request("Thoda sa ghee daalo.")
    assert req3["anchor"] is None
    resp3 = lambda_handler(req3, store=store)
    assert nlp.validate_model(resp3, "ml_response") == []
    assert resp3["results"][0]["method"] == "unresolved"
    assert resp3["results"][0]["grams"] is None
    recipe3 = nlp.build_recipe(req3, resp3)
    assert nlp.validate_model(recipe3, "final_recipe") == []
    assert recipe3["ingredients"][0]["flag_for_user"] is True

    # Case 4 & 5: Unsupported dishes (dal, aloo sabzi) from evaluation/labelled.json
    labelled = json.loads((tmp_path / "nlp_pkg" / "evaluation" / "labelled.json").read_text(encoding="utf-8"))
    for case in labelled:
        req = nlp.build_ml_request(case["transcript"], dish_hint=case["dish_hint"])
        resp = lambda_handler(req, store=store)
        assert nlp.validate_model(resp, "ml_response") == []
        recipe = nlp.build_recipe(req, resp)
        assert nlp.validate_model(recipe, "final_recipe") == []


def test_ml_response_schema_directly_and_family_fallback() -> None:
    store = CsvLookupStore()
    ml_response_schema = {
        "type": "object",
        "required": ["request_id", "results", "warnings"],
        "properties": {
            "request_id": {"type": "string"},
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "grams", "confidence", "method", "n_recipes"],
                    "properties": {
                        "id": {"type": "string"},
                        "grams": {
                            "oneOf": [
                                {"type": "null"},
                                {
                                    "type": "object",
                                    "required": ["low", "mid", "high"],
                                    "properties": {
                                        "low": {"type": "number", "minimum": 0},
                                        "mid": {"type": "number", "minimum": 0},
                                        "high": {"type": "number", "minimum": 0},
                                    },
                                },
                            ]
                        },
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                        "method": {"enum": ["dish_stats", "family_stats", "llm_retrieval", "unresolved"]},
                        "n_recipes": {"type": "integer", "minimum": 0},
                    },
                },
            },
            "warnings": {"type": "array", "items": {"type": "string"}},
        },
    }

    req = {
        "request_id": "req-family-1",
        "dish": {"name": "halwa", "family": "halwa", "confidence": 0.65},
        "anchor": {"ingredient": "gajar", "grams": 500.0, "source": "stated"},
        "known_ingredients": [],
        "to_quantify": [
            {"id": "q1", "name": "ghee", "raw_phrase": "thoda sa ghee", "vague_level": "low", "timestamp_sec": 12.0, "context": "thoda sa ghee"},
            {"id": "q2", "name": "namak", "raw_phrase": "swaad anusaar namak", "vague_level": "to_taste", "timestamp_sec": 20.0, "context": "namak"},
        ],
        "warnings": [],
    }
    resp = lambda_handler(req, store=store)
    jsonschema.validate(instance=resp, schema=ml_response_schema)
    assert resp["results"][0]["method"] == "family_stats"
    assert resp["results"][0]["grams"]["low"] > 0
    assert resp["results"][1]["method"] == "unresolved"
    assert resp["results"][1]["grams"] is None


def test_contract_c_echoes_ids_and_frame_sampler_accepts_nlp_items(tmp_path: Path) -> None:
    store = CsvLookupStore()
    out = lambda_handler(
        {
            "request_id": "req-c-1",
            "dish": "gajar ka halwa",
            "anchor": {"ingredient": "gajar", "quantity_g": 1000},
            "items": [
                {"id": "q1", "ingredient": "ghee", "vague_word": "thoda sa", "category": "range", "t_start": 10.0, "t_end": 12.0}
            ],
        },
        store=store,
    )
    assert out["request_id"] == "req-c-1"
    assert out["quantities"][0]["id"] == "q1"

    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"video")

    def fake_extract(v: Path, ts: float, out_p: Path, bin_p: str) -> Path:
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(f"TS={ts:.2f}".encode("utf-8"))
        return out_p

    fs_out = sample_frames(
        {
            "jobId": "nlp_clip",
            "items": [
                {"id": "q1", "name": "ghee", "raw_phrase": "thoda sa ghee", "timestamp_sec": 12.0}
            ],
        },
        local_video_path=clip,
        local_frames_dir=tmp_path / "frames",
        extractor=fake_extract,
    )
    assert Path(fs_out["items"][0]["frame_s3_uri"]).read_bytes() == b"TS=12.50"
    assert fs_out["items"][0]["visual_cue"].startswith("[MOCK BEDROCK]")
