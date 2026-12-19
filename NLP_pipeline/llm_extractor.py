"""Grounded structured transcript extraction with a regex fallback."""
from __future__ import annotations

import re
import unicodedata
import uuid
from pathlib import Path
from string import Template
from typing import Callable

from jsonschema import Draft202012Validator

from andaaz_nlp import (
    ANCHOR_MIN_GRAMS,
    ANCHOR_INGREDIENTS,
    CANONICAL_NAMES,
    DENSITY_G_PER_ML,
    DISH_FAMILIES,
    INGREDIENT_ALIASES,
    MAX_GRAMS,
    ML_SUPPORTED_DISHES,
    MIN_GRAMS,
    PIECE_GRAMS,
    VAGUE_CATEGORIES,
    VAGUE_WORD_ALIASES,
    build_ml_request,
    identify_dish,
)

HERE = Path(__file__).resolve().parent
PROMPT_PATH = HERE / "prompts" / "extract_recipe.md"
VAGUE_LEXICON = {
    "thoda sa": "low",
    "thoda": "low",
    "zara sa": "low",
    "थोड़ा सा": "low",
    "थोड़ा": "low",
    "ज़रा सा": "low",
    "andaaz se": "mid",
    "jitna chahiye": "mid",
    "theek-thaak": "mid",
    "अंदाज़ से": "mid",
    "bahut sara": "high",
    "khub": "high",
    "zyada": "high",
    "बहुत सारा": "high",
    "ज़्यादा": "high",
    "chutki bhar": "pinch",
    "चुटकी भर": "pinch",
    "ek mutthi": "handful",
    "एक मुट्ठी": "handful",
    "swaad anusaar": "to_taste",
    "namak swaad ke hisaab": "to_taste",
    "स्वाद अनुसार": "to_taste",
    "स्वाद के अनुसार": "to_taste",
    "barik sa": "texture",
    "gul jaaye": "texture",
}

UNITS = ("kg", "g", "ml", "l", "tsp", "tbsp", "cup", "katori", "glass", "piece", "spoon")
EXTRACTION_SCHEMA = {
    "type": "object",
    "required": ["dish", "ingredients", "steps"],
    "properties": {
        "dish": {
            "type": "object",
            "required": ["name", "confidence"],
            "properties": {
                "name": {"type": ["string", "null"]},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
        "ingredients": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["quantity_type", "raw_phrase", "chunk_index"],
                "properties": {
                    "name": {"type": ["string", "null"]},
                    "spoken_name": {"type": ["string", "null"]},
                    "quantity_type": {"enum": ["exact", "vague", "none"]},
                    "value": {"type": ["number", "null"]},
                    "unit": {"enum": [*UNITS, None]},
                    "vague_phrase": {"type": ["string", "null"]},
                    "raw_phrase": {"type": "string"},
                    "chunk_index": {"type": "integer", "minimum": 0},
                },
            },
        },
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["text", "chunk_index"],
                "properties": {
                    "text": {"type": "string"},
                    "cue": {"type": ["string", "null"]},
                    "chunk_index": {"type": "integer", "minimum": 0},
                },
            },
        },
    },
}

ModelCaller = Callable[[str, str, dict], dict]

_VOLUME_ML = {"ml": 1.0, "l": 1000.0, "tsp": 5.0, "tbsp": 15.0, "cup": 240.0, "katori": 150.0, "glass": 200.0}
_CANONICAL_NAMES = set(CANONICAL_NAMES)
def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _squash(text: str) -> str:
    text = _nfc(text).casefold()
    return re.sub(r"[\s,.;:!?।'\"\-]+", " ", text).strip()


def _grounded(phrase: str, line: str) -> bool:
    return bool(_squash(phrase)) and _squash(phrase) in _squash(line)


def make_chunks(transcript) -> list[tuple[str, float]]:
    if isinstance(transcript, list):
        chunks = []
        for item in transcript:
            if isinstance(item, dict):
                stamp = float(item.get("timestamp_sec", item.get("timestamp", 0.0)))
                text = _nfc(str(item.get("text", ""))).strip()
            else:
                stamp = 0.0
                text = _nfc(str(item)).strip()
            if text:
                chunks.append((text, stamp))
        return chunks
    parts = re.split(r"(?<=[.!?।])\s+|[;।]", _nfc(str(transcript)))
    return [(part.strip(), 0.0) for part in parts if part.strip()]


def vague_level(phrase: str, lexicon: dict | None = None) -> str:
    terms = lexicon or VAGUE_LEXICON
    normalized = _nfc(phrase).casefold()
    for key in sorted(terms, key=len, reverse=True):
        if _nfc(key).casefold() in normalized:
            return terms[key]
    return "unspecified"


def _canonical_vague_word(phrase: str) -> str:
    folded = _nfc(phrase).casefold().strip()
    aliases = {_nfc(key).casefold(): value for key, value in VAGUE_WORD_ALIASES.items()}
    return aliases.get(folded, folded)


def to_grams(name: str, value: float, unit: str) -> tuple[float | None, bool]:
    if unit == "kg":
        return value * 1000.0, False
    if unit == "g":
        return value, False
    if unit in _VOLUME_ML:
        density = DENSITY_G_PER_ML.get(name)
        if density is None:
            return None, False
        return value * _VOLUME_ML[unit] * density, False
    if unit == "piece" and name in PIECE_GRAMS:
        return value * PIECE_GRAMS[name], True
    return None, False


def annotate_occurrences(ml_request: dict) -> dict:
    """Add per-ingredient occurrence positions and stated totals to vague items."""
    annotated = dict(ml_request)
    known = list(ml_request.get("known_ingredients", []))
    vague = [dict(item) for item in ml_request.get("to_quantify", [])]
    grouped: dict[str, list[tuple[int, int, str, dict]]] = {}
    for kind, entries in (("known", known), ("vague", vague)):
        for item in entries:
            span = item.get("source_span") or {}
            grouped.setdefault(item["name"], []).append(
                (int(item.get("chunk_index", 0)), int(span.get("start", 0)), kind, item)
            )

    for entries in grouped.values():
        entries.sort(key=lambda entry: (entry[0], entry[1]))
        count = len(entries)
        stated_other_grams = sum(
            float(item["grams"])
            for _, _, kind, item in entries
            if kind == "known"
        )
        for occurrence, (_, _, kind, item) in enumerate(entries, start=1):
            if kind == "vague":
                item["occurrence"] = occurrence
                item["occurrences"] = count
                item["stated_other_grams"] = stated_other_grams

    annotated["to_quantify"] = vague
    return annotated


def summarize_ingredients(ingredients: list[dict]) -> list[dict]:
    """Aggregate occurrence-level recipe quantities by canonical ingredient."""
    totals: dict[str, dict] = {}
    for item in ingredients:
        entry = totals.setdefault(item["name"], {
            "name": item["name"],
            "occurrences": 0,
            "grams": {"low": 0.0, "mid": 0.0, "high": 0.0},
            "resolved_occurrences": 0,
            "unresolved_occurrences": 0,
        })
        entry["occurrences"] += 1
        grams = item.get("grams")
        if not isinstance(grams, dict):
            entry["unresolved_occurrences"] += 1
            continue
        entry["resolved_occurrences"] += 1
        for bound in ("low", "mid", "high"):
            entry["grams"][bound] += float(grams[bound])

    result = []
    for entry in totals.values():
        if not entry["resolved_occurrences"]:
            entry["grams"] = None
        entry["complete"] = entry["unresolved_occurrences"] == 0
        result.append(entry)
    return result


def load_prompt() -> str:
    return Template(PROMPT_PATH.read_text(encoding="utf-8")).substitute(
        dishes=", ".join(DISH_FAMILIES),
        canonical_names=", ".join(CANONICAL_NAMES),
    )


def format_transcript(chunks: list[tuple[str, float]]) -> str:
    return "\n".join(f"[{index}] {text}" for index, (text, _) in enumerate(chunks))


def bedrock_call_model(
    model_id: str,
    region: str | None = None,
    max_tokens: int = 3000,
) -> ModelCaller:
    """Create an optional Bedrock Converse caller; boto3 is imported only when requested."""
    import boto3

    client = boto3.client("bedrock-runtime", region_name=region)

    def call(system: str, user: str, schema: dict) -> dict:
        return _bedrock_call_with_client(client, model_id, system, user, schema, max_tokens)

    return call


def _bedrock_call_with_client(
    client,
    model_id: str,
    system: str,
    user: str,
    schema: dict,
    max_tokens: int = 3000,
) -> dict:
    response = client.converse(
        modelId=model_id,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": user}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
        toolConfig={
            "tools": [{
                "toolSpec": {
                    "name": "record_recipe",
                    "description": "Return grounded transcript extraction.",
                    "inputSchema": {"json": schema},
                }
            }],
            "toolChoice": {"tool": {"name": "record_recipe"}},
        },
    )
    for block in response["output"]["message"]["content"]:
        tool_use = block.get("toolUse")
        if tool_use and tool_use.get("name") == "record_recipe":
            return tool_use["input"]
    raise ValueError("Bedrock returned no structured extraction tool call.")


def _canonical_name(entry: dict) -> tuple[str | None, str | None]:
    raw_name = entry.get("name")
    if isinstance(raw_name, str) and raw_name.strip():
        name = raw_name.strip().lower()
        if name in _CANONICAL_NAMES:
            return name, None
    spoken = entry.get("spoken_name")
    if isinstance(spoken, str) and spoken.strip():
        return spoken.strip().lower(), spoken.strip()
    if isinstance(raw_name, str) and raw_name.strip():
        return raw_name.strip().lower(), raw_name.strip()
    return None, None


def _source_spans(
    raw: str,
    line: str,
    name: str,
    spoken_name: str | None,
    used_spans: list[tuple[int, int]],
) -> tuple[dict[str, int], dict[str, int]] | None:
    search_from = 0
    phrase_span = None
    while True:
        start = line.casefold().find(raw.casefold(), search_from)
        if start < 0:
            break
        end = start + len(raw)
        if (start, end) not in used_spans:
            phrase_span = {"start": start, "end": end}
            used_spans.append((start, end))
            break
        search_from = start + 1
    if phrase_span is None:
        return None

    aliases = INGREDIENT_ALIASES.get(name, (spoken_name or name,))
    phrase = line[phrase_span["start"]:phrase_span["end"]]
    matches = [
        match
        for alias in sorted(aliases, key=len, reverse=True)
        for match in [re.search(re.escape(alias), phrase, re.IGNORECASE)]
        if match
    ]
    if not matches:
        return None
    ingredient_match = min(matches, key=lambda match: match.start())
    return phrase_span, {
        "start": phrase_span["start"] + ingredient_match.start(),
        "end": phrase_span["start"] + ingredient_match.end(),
    }


def _classify(entry: dict, name: str, raw: str, line: str, stamp: float, warnings: list[str]) -> dict:
    record = {
        "name": name,
        "raw_phrase": raw,
        "timestamp_sec": stamp,
        "context": line,
    }
    if name not in _CANONICAL_NAMES:
        warnings.append(f"'{name}' is not a canonical ML ingredient; preserve it for review.")

    if entry["quantity_type"] == "exact" and entry.get("value") is not None and entry.get("unit"):
        grams, estimated = to_grams(name, float(entry["value"]), entry["unit"])
        if grams is None:
            warnings.append(f"{name}: '{raw}' cannot be converted to grams without a supported weight or density.")
        elif not MIN_GRAMS <= grams <= MAX_GRAMS:
            warnings.append(f"{name}: {grams:g} g from '{raw}' is implausible; sent as unresolved.")
        else:
            if estimated:
                warnings.append(f"{name}: '{raw}' uses an estimated typical piece weight.")
            return {**record, "kind": "known", "grams": grams, "estimated": estimated}

    level = vague_level(entry.get("vague_phrase") or raw)
    if entry["quantity_type"] == "vague" or entry["quantity_type"] == "none":
        vague_word = (entry.get("vague_phrase") or "").strip()
        if vague_word:
            vague_word = _canonical_vague_word(vague_word)
        else:
            vague_word = "unspecified"
        level = vague_level(vague_word)
        return {
            **record,
            "kind": "vague",
            "level": level,
            "vague_word": vague_word,
            "category": VAGUE_CATEGORIES.get(level, "unknown"),
        }

    return {
        **record,
        "kind": "vague",
        "level": "unspecified",
        "vague_word": "unspecified",
        "category": "unknown",
    }


def assemble_request(
    extraction: dict,
    chunks: list[tuple[str, float]],
    dish_hint: str | None = None,
) -> dict:
    warnings = []
    occurrences = []
    used_spans: dict[int, list[tuple[int, int]]] = {}
    for order, entry in enumerate(extraction["ingredients"]):
        index = entry["chunk_index"]
        if index >= len(chunks):
            warnings.append(f"Dropped ingredient at chunk_index {index}: transcript chunk does not exist.")
            continue
        line, timestamp = chunks[index]
        raw = entry["raw_phrase"].strip()
        if not _grounded(raw, line):
            warnings.append(f"Dropped '{raw}': not grounded in transcript chunk {index}.")
            continue
        if len(raw.split()) > 10:
            warnings.append(f"Dropped '{raw}': ingredient phrase is too broad to safely trace.")
            continue
        name, spoken_name = _canonical_name(entry)
        if not name:
            warnings.append(f"Dropped '{raw}': no ingredient name was identified.")
            continue
        aliases = INGREDIENT_ALIASES.get(name, (spoken_name or name,))
        if not any(_squash(alias) in _squash(raw) for alias in aliases):
            warnings.append(f"Dropped '{raw}': it does not contain the identified ingredient '{name}'.")
            continue
        spans = _source_spans(raw, line, name, spoken_name, used_spans.setdefault(index, []))
        if spans is None:
            warnings.append(f"Dropped '{raw}': no unique exact source span could be located.")
            continue
        record = _classify(entry, name, raw, line, timestamp, warnings)
        record.update({
            "occurrence_id": f"a{order + 1}",
            "chunk_index": index,
            "source_span": spans[0],
            "ingredient_span": spans[1],
            "source": "estimated" if record.get("estimated") else "stated",
        })
        if spoken_name:
            record["spoken_name"] = spoken_name
        occurrences.append(record)

    known = [
        {
            "name": record["name"],
            "grams": record["grams"],
            "raw_phrase": record["raw_phrase"],
            "timestamp_sec": record["timestamp_sec"],
            "occurrence_id": record["occurrence_id"],
            "chunk_index": record["chunk_index"],
            "source_span": record["source_span"],
            "ingredient_span": record["ingredient_span"],
            "source": record["source"],
        }
        for record in occurrences if record["kind"] == "known"
    ]
    to_quantify = []
    for record in (value for value in occurrences if value["kind"] == "vague"):
        to_quantify.append({
            "id": f"q{len(to_quantify) + 1}",
            "occurrence_id": record["occurrence_id"],
            "name": record["name"],
            "raw_phrase": record["raw_phrase"],
            "vague_level": record["level"],
            "vague_word": record["vague_word"],
            "category": record["category"],
            "timestamp_sec": record["timestamp_sec"],
            "context": record["context"],
            "chunk_index": record["chunk_index"],
            "source_span": record["source_span"],
            "ingredient_span": record["ingredient_span"],
        })

    if dish_hint:
        dish = identify_dish("", dish_hint)
        dish_name, confidence = dish["name"], 1.0
    else:
        extracted_name = (extraction["dish"].get("name") or "").strip().lower()
        detected = identify_dish(extracted_name)
        if detected["name"] != "unknown dish":
            dish_name = detected["name"]
            confidence = float(extraction["dish"]["confidence"])
        else:
            dish_name = extracted_name
            confidence = float(extraction["dish"]["confidence"])
    if not dish_name:
        dish_name, confidence = "unknown dish", 0.0
    family = DISH_FAMILIES.get(dish_name, "other")
    if confidence < 0.7:
        warnings.append("Low dish confidence; best guess returned.")
    if family == "other" and dish_name != "unknown dish":
        warnings.append(f"Dish '{dish_name}' is not in the configured dish families.")
    if dish_name not in ML_SUPPORTED_DISHES:
        warnings.append(f"No dish-specific ML statistics are listed for '{dish_name}'.")
    dish = {"name": dish_name, "family": family, "confidence": confidence}

    anchor_name = ANCHOR_INGREDIENTS.get(dish_name)
    anchor_records = [
        record for record in occurrences
        if record["name"] == anchor_name and record["kind"] == "known"
    ]
    vague_anchor_records = [
        record for record in occurrences
        if record["name"] == anchor_name and record["kind"] == "vague"
    ]
    anchor = None
    if anchor_records and not vague_anchor_records:
        grams = sum(record["grams"] for record in anchor_records)
        anchor_min = ANCHOR_MIN_GRAMS.get(anchor_name, MIN_GRAMS)
        anchor = {
            "ingredient": anchor_name,
            "grams": grams,
            "source": "estimated" if any(record["estimated"] for record in anchor_records) else "stated",
        }
        if anchor["grams"] < anchor_min or anchor["grams"] > MAX_GRAMS:
            warnings.append(
                f"Anchor quantity is outside the expected {anchor_min:g} g to "
                f"{MAX_GRAMS:g} g range; verify it."
            )
            anchor = None
    elif vague_anchor_records:
        warnings.append("Anchor quantity is incomplete because one or more anchor additions are vague.")
    if anchor is None:
        warnings.append("No usable stated or estimated anchor quantity found.")

    cues = {}
    for step in extraction["steps"]:
        index = step["chunk_index"]
        if index >= len(chunks):
            warnings.append(f"Dropped step cue at chunk_index {index}: transcript chunk does not exist.")
            continue
        cue = (step.get("cue") or "").strip()
        if cue:
            if _grounded(cue, chunks[index][0]):
                cues.setdefault(index, cue)
            else:
                warnings.append(f"Ignored ungrounded cue for transcript chunk {index}.")
    steps = [
        {
            "order": index + 1,
            "chunk_index": index,
            "timestamp_sec": timestamp,
            "text": text,
            "cue": cues.get(index, ""),
        }
        for index, (text, timestamp) in enumerate(chunks)
        if len(text.split()) > 1 and _squash(text) not in {"haan", "yes", "ok", "theek", "aur"}
    ]
    return {
        "request_id": f"r-{uuid.uuid4().hex[:8]}",
        "dish": dish,
        "anchor": anchor,
        "known_ingredients": known,
        "to_quantify": to_quantify,
        "steps": steps,
        "warnings": list(dict.fromkeys(warnings)),
    }


def build_ml_request_llm(
    transcript,
    call_model: ModelCaller,
    dish_hint: str | None = None,
    fallback: Callable | None = build_ml_request,
    max_attempts: int = 2,
) -> dict:
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")
    chunks = make_chunks(transcript)
    system = load_prompt()
    user = format_transcript(chunks)
    validator = Draft202012Validator(EXTRACTION_SCHEMA)
    problems = []
    for _ in range(max_attempts):
        try:
            extraction = call_model(system, user, EXTRACTION_SCHEMA)
        except Exception as exc:
            problems = [f"model call failed: {exc}"]
            continue
        problems = [error.message for error in validator.iter_errors(extraction)]
        if not problems:
            request = assemble_request(extraction, chunks, dish_hint)
            errors = []
            from andaaz_nlp import validate_model

            errors = validate_model(request, "ml_request")
            if errors:
                problems = errors
                continue
            return request
    if fallback is None:
        raise ValueError("LLM extraction failed: " + "; ".join(problems))
    request = fallback(transcript, dish_hint=dish_hint)
    request["warnings"] = list(request.get("warnings", [])) + [
        "LLM extraction failed; regex fallback used: " + "; ".join(problems)
    ]
    return request
