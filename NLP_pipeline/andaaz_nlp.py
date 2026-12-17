from __future__ import annotations

import json
import re
import unicodedata
import uuid
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent

with (HERE / "lexicon.json").open(encoding="utf-8") as fh:
    LEXICON = json.load(fh)

INGREDIENT_ALIASES = {
    "gajar": ("gajar", "गाजर", "carrot", "carrots"),
    "ghee": ("ghee", "घी", "clarified butter"),
    "doodh": ("doodh", "दूध", "milk"),
    "cheeni": ("cheeni", "चीनी", "shakkar", "sugar"),
    "aloo": ("aloo", "आलू", "potato"),
    "pyaaz": ("pyaaz", "pyaz", "प्याज़", "onion"),
    "tamatar": ("tamatar", "टमाटर", "tomato"),
    "paneer": ("paneer", "पनीर"),
    "atta": ("atta", "आटा", "wheat flour"),
    "besan": ("besan", "बेसन", "gram flour"),
    "namak": ("namak", "नमक", "salt"),
    "khoya": ("khoya", "khoya", "mava", "mawa", "खोया"),
    "elaichi": ("elaichi", "elaichi", "इलायची", "cardamom"),
    "gobhi": ("gobhi", "gobi", "गोभी", "cauliflower"),
}

DISH_HINTS = {
    "gajar ka halwa": ("gajar", "halwa", "gajar ka halwa"),
    "halwa": ("halwa",),
    "dal": ("dal", "दाल"),
    "khichdi": ("khichdi", "khichadi"),
    "pulao": ("pulao", "pulav"),
    "aloo sabzi": ("aloo sabzi", "aloo"),
}
DISH_FAMILIES = {
    "gajar ka halwa": "halwa",
    "dal": "dal",
    "khichdi": "khichdi",
    "pulao": "rice",
    "aloo sabzi": "sabzi",
}
ANCHOR_INGREDIENTS = {
    "gajar ka halwa": "gajar",
    "halwa": "gajar",
    "aloo sabzi": "aloo",
}

NUMBER_WORDS = {
    "ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3,
    "chaar": 4, "four": 4, "paanch": 5, "five": 5,
    "chhe": 6, "six": 6, "saat": 7, "seven": 7, "aath": 8, "eight": 8,
    "nau": 9, "nine": 9, "das": 10, "ten": 10,
}
def _number_value(token: str) -> float | None:
    token = token.lower()
    if token in NUMBER_WORDS:
        return float(NUMBER_WORDS[token])
    try:
        return float(token)
    except ValueError:
        return None
DEVANAGARI_BOUNDARY = r"(?<![\u0900-\u097F])"
DEVANAGARI_END_BOUNDARY = r"(?![\u0900-\u097F])"
DENSITY_G_PER_ML = {
    "ghee": 0.91,
    "cheeni": 0.83,
    "doodh": 1.03,
    "atta": 0.53,
}
PIECE_GRAMS = {
    "gajar": 100.0,
    "aloo": 150.0,
    "tamatar": 100.0,
    "pyaaz": 100.0,
}
MIN_GRAMS = 0.1
MAX_GRAMS = 20000.0
ANCHOR_MIN_GRAMS = 100.0


def _title_case_dish(name: str) -> str:
    return " ".join(word.capitalize() for word in name.split())


def normalize_transcript(text: str) -> str:
    replacements = (
        ("थोड़ा सा", "thoda sa"),
        ("एक", "ek"),
        ("दो", "do"),
        ("तीन", "teen"),
        ("चार", "chaar"),
        ("पाँच", "paanch"),
        ("छह", "chhe"),
        ("सात", "saat"),
        ("आठ", "aath"),
        ("नौ", "nau"),
        ("दस", "das"),
        ("किलो", "kilo"),
        ("ग्राम", "gram"),
        ("चम्मच", "chammach"),
        ("कटोरी", "katori"),
        ("कप", "cup"),
        ("गाजर", "gajar"),
        ("घी", "ghee"),
        ("दूध", "doodh"),
        ("चीनी", "cheeni"),
        ("आलू", "aloo"),
        ("प्याज", "pyaaz"),
        ("प्याज़", "pyaaz"),
        ("टमाटर", "tamatar"),
        ("पनीर", "paneer"),
        ("नमक", "namak"),
        ("खोया", "khoya"),
        ("इलायची", "elaichi"),
        ("गोभी", "gobhi"),
        ("डालो", "daalo"),
        ("डालकर", "dal kar"),
        ("डाल", "dal"),
        ("भूनो", "bhoono"),
        ("में", "mein"),
        ("और", "aur"),
        ("kadukas", "kaddukas"),
        ("kadu kas", "kaddukas"),
        ("kaddu kas", "kaddukas"),
        ("doodh", "doodh"),
        ("pyaaz", "pyaaz"),
    )
    normalized = unicodedata.normalize("NFC", text).lower()
    for old, new in replacements:
        if re.match(r"[\u0900-\u097F]", old):
            normalized = normalized.replace(old, new)
        else:
            normalized = re.sub(rf"\b{re.escape(old)}\b", new, normalized)
    normalized = re.sub(r"\b(umm+|uhh*|acha|accha)\b", "", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _sentence_chunks(transcript) -> list[tuple[str, float, str]]:
    if isinstance(transcript, list):
        chunks = []
        for item in transcript:
            if isinstance(item, dict):
                raw = str(item.get("text", ""))
                chunks.append((normalize_transcript(raw), float(item.get("timestamp_sec", item.get("timestamp", 0))), raw))
            else:
                raw = str(item)
                chunks.append((normalize_transcript(raw), 0.0, raw))
        return [c for c in chunks if c[0]]

    text = str(transcript)
    parts = [part.strip() for part in re.split(r"(?<=[.!?।])\s+|[;।]", text) if part.strip()]
    if not parts:
        return []
    return [(normalize_transcript(part), 0.0, part) for part in parts]


def identify_dish(transcript: str, dish_hint: str | None = None) -> dict:
    if dish_hint:
        name = dish_hint.strip().lower()
        family = DISH_FAMILIES.get(name, "other")
        return {"name": name, "family": family, "confidence": 1.0}

    text = normalize_transcript(str(transcript)).lower()
    if re.search(r"\bgajar\b", text):
        return {"name": "gajar ka halwa", "family": "halwa", "confidence": 0.93}
    if re.search(r"\bgajar\b.*\bhalwa\b|\bhalwa\b.*\bgajar\b", text):
        return {"name": "gajar ka halwa", "family": "halwa", "confidence": 0.93}
    if re.search(r"\baloo\b.*\bsabzi\b|\bsabzi\b.*\baloo\b", text):
        return {"name": "aloo sabzi", "family": "sabzi", "confidence": 0.93}
    for name in ("khichdi", "pulao", "dal"):
        hints = DISH_HINTS[name]
        if any(re.search(_whole_word_pattern(hint), text) for hint in hints):
            if name == "dal" and re.search(r"\bdal\s+(do|ke|kar|lo)\b", text):
                continue
            return {"name": name, "family": DISH_FAMILIES.get(name, "other"), "confidence": 0.93}

    if re.search(r"\bhalwa\b", text):
        return {"name": "halwa", "family": "halwa", "confidence": 0.65}
    return {"name": "unknown dish", "family": "other", "confidence": 0.0}


def _whole_word_pattern(alias: str) -> str:
    if re.match(r"[\u0900-\u097F]", alias):
        return rf"{DEVANAGARI_BOUNDARY}{re.escape(alias.lower())}{DEVANAGARI_END_BOUNDARY}"
    return rf"\b{re.escape(alias.lower())}\b"


def _find_ingredients(sentence: str) -> list[str]:
    found = []
    for canonical, aliases in INGREDIENT_ALIASES.items():
        if any(re.search(_whole_word_pattern(alias), sentence.lower()) for alias in aliases):
            found.append(canonical)
    return found


def _vague_level_for_ingredient(sentence: str, ingredient: str) -> str:
    matches = []
    for phrase, level in LEXICON.items():
        for match in re.finditer(re.escape(phrase), sentence):
            matches.append((match.start(), level))
    canonical_aliases = INGREDIENT_ALIASES.get(ingredient, (ingredient,))
    ingredient_positions = [
        match.start()
        for alias in canonical_aliases
        for match in re.finditer(_whole_word_pattern(alias), sentence)
    ]
    if matches and ingredient_positions:
        nearest = min(matches, key=lambda match: abs(match[0] - ingredient_positions[0]))
        if abs(nearest[0] - ingredient_positions[0]) <= 25:
            return nearest[1]
    if re.search(r"\b(namak)\b", sentence) and re.search(r"\b(swaad|taste)\b", sentence):
        return "to_taste"
    return "unspecified"


def _grams_for_quantity(sentence: str, ingredient: str) -> tuple[float | None, str | None]:
    text = sentence.lower()
    ingredient_matches = [
        match
        for alias in INGREDIENT_ALIASES.get(ingredient, (ingredient,))
        for match in re.finditer(_whole_word_pattern(alias), text)
    ]
    if not ingredient_matches:
        return None, None
    ingredient_match = min(ingredient_matches, key=lambda match: match.start())
    ingredient_position = ingredient_match.start()

    spoon_matches = list(re.finditer(
        r"\b(?:do|ek|teen|chaar|paanch|two|three|four|five|\d+(?:\.\d+)?)\s*(?:chammach|चम्मच|spoon)\b",
        text,
    ))
    for match in spoon_matches:
        owner = None
        owner_distance = None
        direct_owner = None
        for canonical in _find_ingredients(text):
            for alias in INGREDIENT_ALIASES.get(canonical, (canonical,)):
                alias_match = re.search(_whole_word_pattern(alias), text)
                if not alias_match:
                    continue
                gap = text[match.end():alias_match.start()]
                if gap in ("", " "):
                    direct_owner = canonical
                distance = abs(match.start() - alias_match.start())
                if owner_distance is None or distance < owner_distance:
                    owner_distance = distance
                    owner = canonical
        if direct_owner:
            owner = direct_owner
        if owner == ingredient:
            return None, None

    number = r"(?:ek|do|teen|chaar|paanch|chhe|saat|aath|nau|das|one|two|three|four|five|six|seven|eight|nine|ten|\d+(?:\.\d+)?)"
    patterns = (
        (rf"\b(number)\s*(?:kilo|kg)\b".replace("number", number), "kg"),
        (rf"\b(number)\s*(?:gram|grams|gm|g|ग्राम)\b".replace("number", number), "g"),
        (rf"\b(number)\s*(?:cup|cups)\b".replace("number", number), "cup"),
        (rf"\b(number)\s*(?:tbsp|tablespoon|tablespoons)\b".replace("number", number), "tbsp"),
        (rf"\b(number)\s*(?:tsp|teaspoon|teaspoons)\b".replace("number", number), "tsp"),
        (rf"\b(number)\s*(?:katori)\b".replace("number", number), "katori"),
        (rf"\b(number)\s*(?:glass)\b".replace("number", number), "glass"),
    )
    unit_matches = []
    for pattern, unit in patterns:
        for match in re.finditer(pattern, text):
            distance = abs(ingredient_position - match.start())
            if distance <= 12:
                unit_matches.append((distance, match, unit))
    if unit_matches:
        _, match, unit = min(unit_matches, key=lambda item: item[0])
        raw = match.group(0)
        token = re.match(number, raw)
        value = _number_value(token.group(0)) if token else None
        if value is not None:
            if unit == "kg":
                grams = value * 1000
            elif unit == "g":
                grams = value
            else:
                ml = {"cup": 240, "tbsp": 15, "tsp": 5, "katori": 150, "glass": 200}[unit]
                grams = value * ml * DENSITY_G_PER_ML.get(ingredient, 1.0)
            return grams, raw

    aliases_pattern = "|".join(
        re.escape(alias)
        for alias in INGREDIENT_ALIASES.get(ingredient, (ingredient,))
    )
    count_matches = []
    for match in re.finditer(rf"\b({number})\s+(?:{aliases_pattern})\b", text):
        token = re.match(number, match.group(0)).group(0)
        if token == "do" and re.search(r"\bdal\s+do\b", text[:match.end()]):
            continue
        count_matches.append((abs(ingredient_position - match.start()), match, token))
    if count_matches:
        _, match, token = min(count_matches, key=lambda item: item[0])
        value = _number_value(token)
        if value is not None:
            return value * PIECE_GRAMS.get(ingredient, 100.0), match.group(0)

    for fraction in ("aadha", "half", "1/2", "dedh", "dhai", "paav"):
        match = re.search(rf"\b{fraction}\s*(?:kilo|kg)\b", text)
        if match and abs(match.start() - ingredient_position) <= 35:
            grams = {"aadha": 500, "half": 500, "1/2": 500, "dedh": 1500, "dhai": 2500, "paav": 250}[fraction]
            return grams, match.group(0)
    return None, None


def _has_vague_quantity(sentence: str) -> bool:
    if any(phrase in sentence for phrase in LEXICON):
        return True
    if re.search(r"\b(namak)\b", sentence) and re.search(r"\b(swaad|taste)\b", sentence):
        return True
    if re.search(r"\b(daalo|daal|dalna|dalna|daalne|bhoono|bhoon|pakao|pakane|pour|add)\b", sentence):
        return True
    if re.search(r"\b(doodh|milk|ghee|घी|दूध)\b", sentence):
        return True
    return False


def _raw_vague_phrase(sentence: str, ingredient: str) -> str:
    sentence_lower = sentence.lower()
    canonical_aliases = INGREDIENT_ALIASES.get(ingredient, (ingredient,))
    ingredient_matches = [
        match
        for alias in canonical_aliases
        for match in re.finditer(_whole_word_pattern(alias), sentence_lower)
    ]
    if not ingredient_matches:
        return ingredient

    ingredient_match = ingredient_matches[0]
    phrase_matches = [
        match
        for phrase in LEXICON
        for match in re.finditer(re.escape(phrase), sentence_lower)
        if abs(match.start() - ingredient_match.start()) <= 30
    ]
    if phrase_matches:
        nearest = min(phrase_matches, key=lambda match: abs(match.start() - ingredient_match.start()))
        window_end = min(len(sentence), ingredient_match.end())
        return sentence[max(nearest.start(), 0):window_end].strip(" ,.")
    devanagari_prefixes = re.finditer(
        r"(थोड़ा\s+सा|थोड़ा|बहुत\s+सारा|चुटकी\s+भर|एक\s+मुट्ठी|अंदाज़\s+से)",
        sentence,
    )
    prefix_matches = [
        match for match in devanagari_prefixes
        if abs(match.start() - ingredient_match.start()) <= 30
    ]
    if prefix_matches:
        nearest = min(prefix_matches, key=lambda match: abs(match.start() - ingredient_match.start()))
        return sentence[nearest.start():min(len(sentence), ingredient_match.end())].strip(" ,.")
    window_start = max(0, ingredient_match.start() - 12)
    window_end = min(len(sentence), ingredient_match.end() + 12)
    return sentence[window_start:window_end].strip(" ,.") or ingredient


def _extract_steps(chunks: list[tuple[str, float, str]]) -> list[dict]:
    steps = []
    ignored = {"aur", "theek", "haan", "yes", "ok"}
    for normalized, timestamp, original in chunks:
        words = re.findall(r"[^\s]+", original)
        if not original or len(words) < 2 or normalized in ignored:
            continue
        cue_match = re.search(r"(jab tak .*|until .*|keep .*|tak .*?[^.]{2,})", normalized, re.I)
        cue = cue_match.group(1).strip() if cue_match else ""
        steps.append({
            "order": len(steps) + 1,
            "timestamp_sec": timestamp,
            "text": original,
            "cue": cue,
        })
    return steps


def validate_model(document: dict, schema_name: str) -> list[str]:
    schema_path = HERE / "schemas" / f"{schema_name}.schema.json"
    if not schema_path.exists():
        raise ValueError(f"Unknown schema: {schema_name}")
    with schema_path.open(encoding="utf-8") as fh:
        schema = json.load(fh)
    return [error.message for error in Draft202012Validator(schema).iter_errors(document)]


def build_ml_request(transcript, dish_hint: str | None = None) -> dict:
    chunks = _sentence_chunks(transcript)
    dish = identify_dish(" ".join(text for text, _, _ in chunks), dish_hint)
    warnings = []
    if dish["confidence"] < 0.7:
        warnings.append("Low dish confidence; best supported dish guess is returned.")

    known = []
    to_quantify = []
    anchor = None
    for text, timestamp, original in chunks:
        for ingredient in _find_ingredients(text):
            grams, raw_phrase = _grams_for_quantity(text, ingredient)
            if grams is not None:
                anchor_name = ANCHOR_INGREDIENTS.get(dish["name"])
                implausible = not MIN_GRAMS <= grams <= MAX_GRAMS
                implausible_anchor = ingredient == anchor_name and grams < ANCHOR_MIN_GRAMS
                if implausible or implausible_anchor:
                    warnings.append(
                        f"{ingredient}: {grams:g} g from '{raw_phrase}' is implausible; "
                        "sent to the ML step as vague."
                    )
                    grams = None
                    raw_phrase = None
            if grams is not None:
                item = {
                    "name": ingredient,
                    "grams": grams,
                    "raw_phrase": raw_phrase or ingredient,
                    "timestamp_sec": timestamp,
                }
                if not any(k["name"] == ingredient for k in known):
                    known.append(item)
            elif _has_vague_quantity(text):
                if any(k["name"] == ingredient for k in known):
                    continue
                level = _vague_level_for_ingredient(text, ingredient)
                existing = next((item for item in to_quantify if item["name"] == ingredient), None)
                if existing:
                    priority = {"unspecified": 0, "mid": 1, "low": 2, "pinch": 2, "handful": 2, "to_taste": 3, "high": 2}
                    if priority.get(level, 0) > priority.get(existing["vague_level"], 0):
                        existing["vague_level"] = level
                        existing["raw_phrase"] = _raw_vague_phrase(original, ingredient)
                        existing["context"] = text
                else:
                    to_quantify.append({
                        "id": f"q{len(to_quantify) + 1}",
                        "name": ingredient,
                        "raw_phrase": _raw_vague_phrase(original, ingredient),
                        "vague_level": level,
                        "timestamp_sec": timestamp,
                        "context": text,
                    })

    main_ingredient = ANCHOR_INGREDIENTS.get(dish["name"])
    if main_ingredient:
        anchor_item = next((item for item in known if item["name"] == main_ingredient), None)
        if anchor_item:
            source = "stated"
            count_aliases = "|".join(
                re.escape(alias)
                for alias in INGREDIENT_ALIASES.get(main_ingredient, (main_ingredient,))
            )
            count_match = re.search(
                rf"\b(ek|do|teen|chaar|paanch|chhe|saat|aath|nau|das|\d+)\s+(?:{count_aliases})\b",
                " ".join(t for t, _, _ in chunks),
            )
            if count_match and not re.search(r"\bdal\s+do\s+", " ".join(t for t, _, _ in chunks)):
                source = "estimated"
            anchor = {"ingredient": main_ingredient, "grams": anchor_item["grams"], "source": source}
            if anchor_item["grams"] < 100 or anchor_item["grams"] > 20000:
                warnings.append("Anchor quantity is outside the expected 100 g to 20 kg range; verify it.")

    if anchor is None:
        warnings.append("No usable stated or estimated anchor quantity found.")

    request = {
        "request_id": f"r-{uuid.uuid4().hex[:8]}",
        "dish": dish,
        "anchor": anchor,
        "known_ingredients": known,
        "to_quantify": to_quantify,
        "steps": _extract_steps(chunks),
        "warnings": warnings,
    }
    errors = validate_model(request, "ml_request")
    if errors:
        raise ValueError("ML request validation failed: " + "; ".join(errors))
    return request


def _format_number(value: float) -> str:
    rounded = round(value)
    return str(int(rounded)) if abs(value - rounded) < 0.05 else f"{value:.1f}"


def fill_step_text(text: str, ingredients: list[dict]) -> str:
    text = unicodedata.normalize("NFC", text)
    for item in ingredients:
        phrase = unicodedata.normalize("NFC", item.get("cook_said") or "")
        display = item.get("display", "")
        if not phrase or item.get("confidence", 1.0) >= 1.0 or display == "amount unresolved":
            continue
        pattern = re.compile(re.escape(phrase), re.IGNORECASE)
        if pattern.search(text):
            text = pattern.sub(
                lambda _match: f"{display} {item['name']} (cook said '{phrase}')",
                text,
                count=1,
            )
    return text


def _grams_to_display(name: str, grams_low: float, grams_high: float, grams_mid: float | None = None) -> str:
    density = DENSITY_G_PER_ML.get(name)
    if density:
        ml_low = grams_low / density
        ml_high = grams_high / density
        if ml_low >= 240:
            unit, divisor = "cup", 240
        elif ml_low >= 30:
            unit, divisor = "tbsp", 15
        else:
            unit, divisor = "tsp", 5
        low = ml_low / divisor
        high = ml_high / divisor
        if abs(low - round(low)) < 0.15:
            low = round(low)
        else:
            low = round(low * 2) / 2
        if abs(high - round(high)) < 0.15:
            high = round(high)
        else:
            high = round(high * 2) / 2
        if low == high:
            return f"about {int(low) if float(low).is_integer() else low} {unit}"
        return f"about {_format_number(low)} to {_format_number(high)} {unit}"
    if grams_low == grams_high:
        return f"{_format_number(grams_low)} g"
    return f"about {_format_number(grams_low)} to {_format_number(grams_high)} g"


def build_recipe(ml_request: dict, ml_response: dict) -> dict:
    if ml_response["request_id"] != ml_request["request_id"]:
        raise ValueError("ML response request_id does not match ML request.")
    response_errors = validate_model(ml_response, "ml_response")
    if response_errors:
        raise ValueError("ML response validation failed: " + "; ".join(response_errors))

    results = {item["id"]: item for item in ml_response["results"]}
    ingredients = []
    notes = []

    for known in ml_request["known_ingredients"]:
        grams = float(known["grams"])
        ingredients.append({
            "name": known["name"],
            "display": f"{_format_number(grams)} g" if grams < 1000 else f"{_format_number(grams / 1000)} kg",
            "grams": {"low": grams, "mid": grams, "high": grams},
            "cook_said": known["raw_phrase"],
            "confidence": 1.0,
            "flag_for_user": False,
        })

    for item in ml_request["to_quantify"]:
        result = results.get(item["id"])
        if result is None:
            grams = None
            confidence = 0.0
            method = "unresolved"
            flag = True
            display = "amount unresolved"
            notes.append(f"{item['name']}: keep '{item['raw_phrase']}'; no predicted amount was returned.")
        else:
            grams = result.get("grams")
            confidence = float(result["confidence"])
            method = result["method"]
            flag = confidence < 0.5 or method == "unresolved" or grams is None
            if grams is None:
                display = "amount unresolved"
                notes.append(f"{item['name']}: keep '{item['raw_phrase']}'; the ML result was unresolved.")
            else:
                display = _grams_to_display(
                    item["name"],
                    float(grams["low"]),
                    float(grams["high"]),
                    float(grams["mid"]),
                )
        ingredients.append({
            "name": item["name"],
            "display": display,
            "grams": grams,
            "cook_said": item["raw_phrase"],
            "confidence": confidence,
            "flag_for_user": flag,
        })

    extracted_steps = ml_request.get("steps")
    if isinstance(extracted_steps, list) and extracted_steps:
        steps = []
        for index, step in enumerate(extracted_steps, start=1):
            text = fill_step_text(step["text"], ingredients)
            steps.append({
                "order": index,
                "timestamp_sec": float(step["timestamp_sec"]),
                "text": text,
                "cue": step.get("cue", ""),
            })
    else:
        steps = []
        entries = []
        for known in ml_request["known_ingredients"]:
            entries.append((known["timestamp_sec"], "known", known))
        for item in ml_request["to_quantify"]:
            entries.append((item["timestamp_sec"], "vague", item))

        for timestamp, kind, item in sorted(entries, key=lambda entry: entry[0]):
            if kind == "known":
                text = f"Add {item['grams']:.0f} g {item['name']} ({item['raw_phrase']})."
                cue = ""
            else:
                ing = next((entry for entry in ingredients if entry["name"] == item["name"] and entry["cook_said"] == item["raw_phrase"]), None)
                display = ing["display"] if ing else "amount unresolved"
                text = f"Add {display} {item['name']} (cook said '{item['raw_phrase']}')."
                cue_match = re.search(r"(jab tak .*|until .*|keep .*|tak .*)", item["context"], re.I)
                cue = cue_match.group(1).strip() if cue_match else ""
            steps.append({
                "order": len(steps) + 1,
                "timestamp_sec": float(timestamp),
                "text": text,
                "cue": cue,
            })

    dish_name = ml_request["dish"]["name"]
    recipe = {
        "title": _title_case_dish(dish_name),
        "ingredients": ingredients,
        "steps": steps,
        "notes": notes,
    }
    errors = validate_model(recipe, "final_recipe")
    if errors:
        raise ValueError("Final recipe validation failed: " + "; ".join(errors))
    return recipe
