from __future__ import annotations

import csv
import json
import re
import unicodedata
import uuid
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent

with (HERE / "lexicon.json").open(encoding="utf-8") as fh:
    LEXICON = json.load(fh)

_BASE_INGREDIENT_ALIASES = {
    "gajar": ("gajar", "गाजर", "लाल गाजर", "carrot", "carrots", "red carrot", "red carrots", "grated carrot", "grated carrots"),
    "ghee": ("ghee", "घी", "देशी घी", "desi ghee", "clarified butter"),
    "doodh": ("doodh", "दूध", "फुल क्रीम दूध", "फुल फैट दूध", "गर्म दूध", "ठंडा दूध", "milk", "whole milk", "full-fat milk", "full fat milk", "full-cream milk", "full cream milk", "unskimmed milk"),
    "cheeni": ("cheeni", "chini", "चीनी", "शक्कर", "shakkar", "sugar", "caster sugar", "castor sugar", "granulated sugar", "white sugar", "brown sugar", "powdered sugar", "icing sugar"),
    "aloo": ("aloo", "आलू", "potato"),
    "pyaaz": ("pyaaz", "pyaz", "प्याज़", "onion"),
    "tamatar": ("tamatar", "टमाटर", "tomato"),
    "paneer": ("paneer", "पनीर", "छेना", "chhena", "chenna", "cottage cheese"),
    "atta": ("atta", "आटा", "गेहूं का आटा", "wheat flour", "whole wheat flour"),
    "besan": ("besan", "बेसन", "gram flour", "chickpea flour"),
    "namak": ("namak", "नमक", "salt"),
    "khoya": ("khoya", "mava", "mawa", "मावा", "खोया"),
    "elaichi": ("elaichi", "elaichi", "इलायची", "cardamom"),
    "gobhi": ("gobhi", "gobi", "गोभी", "cauliflower"),
    "butter": ("butter", "मक्खन"),
    "gud": ("gud", "jaggery", "गुड़"),
    "kaju": ("kaju", "cashew", "cashews", "cashew nut", "cashew nuts", "काजू"),
    "badam": ("badam", "almond", "almonds", "almond flour", "almond meal", "badam powder", "बादाम"),
    "kishmish": ("kishmish", "raisins", "किशमिश"),
    "chawal": ("chawal", "rice", "चावल"),
    "sooji": ("sooji", "suji", "rava", "rawa", "semolina", "रवा", "सूजी"),
    "pista": ("pista", "pistachio", "पिस्ता"),
    "kesar": ("kesar", "saffron", "केसर"),
    "dalchini": ("dalchini", "cinnamon", "दालचीनी"),
    "laung": ("laung", "clove", "cloves", "लौंग"),
    "cream": ("cream", "मलाई"),
    "condensed_milk": ("condensed milk",),
    "milk_powder": ("milk powder",),
    "nariyal": ("nariyal", "coconut", "desiccated coconut", "grated coconut", "सूखा नारियल", "नारियल बुरादा", "नारियल"),
    "paani": ("paani", "water", "पानी"),
    "lauki": ("lauki", "bottle gourd", "dudhi", "ghiya", "लौकी", "घीया"),
    "moong_dal": ("moong dal", "yellow moong dal", "split yellow moong dal", "मूंग दाल", "मूंग की दाल"),
    "maida": ("maida", "all purpose flour", "all-purpose flour", "refined flour", "मैदा"),
    "dahi": ("dahi", "curd", "yogurt", "greek yogurt", "hung curd", "दही"),
    "til": ("til", "sesame seeds", "white sesame seeds", "तिल", "सफेद तिल"),
    "seviyan": ("seviyan", "semiya", "vermicelli", "सेवई", "सेवइयां"),
}


def _load_ingredient_aliases() -> dict[str, tuple[str, ...]]:
    aliases = {name: list(values) for name, values in _BASE_INGREDIENT_ALIASES.items()}
    alias_path = HERE / "ingredient_aliases.csv"
    with alias_path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if not {"canonical", "alias"} <= set(reader.fieldnames or ()):
            raise ValueError(f"{alias_path} must contain canonical and alias columns.")
        for row in reader:
            canonical = (row["canonical"] or "").strip()
            alias = (row["alias"] or "").strip()
            if canonical and alias:
                aliases.setdefault(canonical, []).append(alias)
    return {
        canonical: tuple(dict.fromkeys(values))
        for canonical, values in aliases.items()
    }


INGREDIENT_ALIASES = _load_ingredient_aliases()

DISH_HINTS = {
    "gajar ka halwa": ("gajar ka halwa", "gajar halwa", "carrot halwa", "गाजर का हलवा"),
    "sooji halwa": ("sooji halwa", "suji halwa", "semolina halwa", "सूजी का हलवा", "रवा का हलवा"),
    "lauki ka halwa": ("lauki ka halwa", "lauki halwa", "ghiya ka halwa", "dudhi halwa", "लौकी का हलवा", "घीया का हलवा"),
    "moong dal halwa": ("moong dal halwa", "mung dal halwa", "moong ki dal ka halwa", "मूंग दाल का हलवा", "मूंग की दाल का हलवा"),
    "badam halwa": ("badam halwa", "almond halwa", "बादाम का हलवा"),
    "atta halwa": ("atta halwa", "aate ka halwa", "गेहूं के आटे का हलवा", "आटे का हलवा"),
    "atta pinni": ("atta pinni", "आटा पिन्नी"),
    "besan laddu": ("besan laddu", "besan ladoo", "besan ke laddu", "बेसन के लड्डू", "बेसन लड्डू"),
    "motichoor laddu": ("motichoor laddu", "motichur laddu", "motichoor ladoo", "मोतीचूर के लड्डू"),
    "mysore pak": ("mysore pak", "मैसूर पाक"),
    "nariyal laddu": ("nariyal laddu", "coconut laddu", "coconut ladoo", "नारियल के लड्डू"),
    "til laddu": ("til laddu", "til ladoo", "sesame laddu", "तिल के लड्डू"),
    "balushahi": ("balushahi", "बेलूरशाही"),
    "basundi": ("basundi", "बासुंदी"),
    "chhena poda": ("chhena poda", "chena poda", "छेना पोड़ा"),
    "ghevar": ("ghevar", "घेवर"),
    "gulab jamun": ("gulab jamun", "गुलाब जामुन"),
    "jalebi": ("jalebi", "जलेबी"),
    "kaju katli": ("kaju katli", "cashew katli", "काजू कतली"),
    "kalakand": ("kalakand", "कलाकंद"),
    "mishti doi": ("mishti doi", "मिष्टी doi", "मिष्टी दोई"),
    "rabri": ("rabri", "रबड़ी", "रबरी"),
    "rasgulla": ("rasgulla", "रसगुल्ला"),
    "rasmalai": ("rasmalai", "रसमलाई"),
    "seviyan": ("seviyan", "vermicelli kheer", "सेवई की खीर"),
    "shrikhand": ("shrikhand", "श्रीखंड"),
    "kheer": ("kheer", "खीर"),
    "payasam": ("payasam", "पायसम"),
    "phirni": ("phirni", "फिरनी"),
    "halwa": ("halwa", "हलवा"),
    "dal": ("dal", "दाल"),
    "khichdi": ("khichdi", "khichadi"),
    "pulao": ("pulao", "pulav"),
    "aloo sabzi": ("aloo sabzi", "potato curry", "आलू की सब्ज़ी", "आलू की सब्जी"),
}
DISH_FAMILIES = {
    "gajar ka halwa": "halwa",
    "sooji halwa": "halwa",
    "lauki ka halwa": "halwa",
    "moong dal halwa": "halwa",
    "badam halwa": "halwa",
    "atta halwa": "halwa",
    "atta pinni": "laddu",
    "besan laddu": "laddu",
    "motichoor laddu": "laddu",
    "mysore pak": "sweet",
    "nariyal laddu": "laddu",
    "til laddu": "laddu",
    "balushahi": "sweet",
    "basundi": "milk_sweet",
    "chhena poda": "sweet",
    "ghevar": "sweet",
    "gulab jamun": "sweet",
    "jalebi": "sweet",
    "kaju katli": "sweet",
    "kalakand": "milk_sweet",
    "mishti doi": "milk_sweet",
    "rabri": "milk_sweet",
    "rasgulla": "sweet",
    "rasmalai": "milk_sweet",
    "seviyan": "milk_sweet",
    "shrikhand": "milk_sweet",
    "dal": "dal",
    "khichdi": "khichdi",
    "pulao": "rice",
    "aloo sabzi": "sabzi",
    "kheer": "kheer",
    "payasam": "payasam",
    "phirni": "phirni",
    "halwa": "halwa",
}
ANCHOR_INGREDIENTS = {
    "gajar ka halwa": "gajar",
    "halwa": "gajar",
    "sooji halwa": "sooji",
    "lauki ka halwa": "lauki",
    "moong dal halwa": "moong_dal",
    "badam halwa": "badam",
    "atta halwa": "atta",
    "atta pinni": "atta",
    "besan laddu": "besan",
    "motichoor laddu": "besan",
    "mysore pak": "besan",
    "nariyal laddu": "nariyal",
    "til laddu": "til",
    "balushahi": "maida",
    "basundi": "doodh",
    "chhena poda": "paneer",
    "ghevar": "maida",
    "gulab jamun": "khoya",
    "jalebi": "maida",
    "kaju katli": "kaju",
    "kalakand": "doodh",
    "mishti doi": "doodh",
    "rabri": "doodh",
    "rasgulla": "doodh",
    "rasmalai": "doodh",
    "seviyan": "doodh",
    "shrikhand": "dahi",
    "aloo sabzi": "aloo",
    "kheer": "doodh",
    "payasam": "doodh",
    "phirni": "doodh",
}
ML_SUPPORTED_DISHES = set(ANCHOR_INGREDIENTS) - {"halwa", "aloo sabzi"}

NUMBER_WORDS = {
    "ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3,
    "chaar": 4, "four": 4, "paanch": 5, "five": 5,
    "chhe": 6, "six": 6, "saat": 7, "seven": 7, "aath": 8, "eight": 8,
    "nau": 9, "nine": 9, "das": 10, "ten": 10,
    "aadha": 0.5, "half": 0.5, "dedh": 1.5, "dhai": 2.5, "paav": 0.25,
}

CANONICAL_NAMES = tuple(INGREDIENT_ALIASES)

VAGUE_WORD_ALIASES = {
    "thoda": "thoda sa",
    "jitna chahiye": "andaaz se",
    "zyada": "bahut sara",
    "थोड़ा": "thoda sa",
    "थोड़ा सा": "thoda sa",
    "ज़रा सा": "zara sa",
    "अंदाज़ से": "andaaz se",
    "बहुत सारा": "bahut sara",
    "ज़्यादा": "bahut sara",
    "चुटकी भर": "chutki bhar",
    "एक मुट्ठी": "ek mutthi",
    "स्वाद अनुसार": "swaad anusaar",
    "स्वाद के अनुसार": "swaad anusaar",
}
VAGUE_CATEGORIES = {
    "low": "range", "mid": "range", "high": "range",
    "pinch": "fixed", "handful": "unknown", "to_taste": "unknown",
    "texture": "texture", "unspecified": "unknown",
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
    "butter": 0.95,
    "cheeni": 0.8333,
    "gajar": 0.52,
    "khoya": 0.85,
    "doodh": 1.0,
    "cream": 1.0,
    "kaju": 0.58,
    "badam": 0.6,
    "kishmish": 0.625,
    "elaichi": 0.42,
    "laung": 0.44,
    "sooji": 0.6667,
    "chawal": 0.77,
    "paani": 1.0,
    "pista": 0.52,
    "condensed_milk": 1.275,
    "milk_powder": 0.5,
    "gud": 0.75,
    "nariyal": 0.354,
    "besan": 0.5,
    "maida": 0.52,
    "atta": 0.5,
    "moong_dal": 0.8333,
    "lauki": 0.5,
    "dahi": 1.02,
    "paneer": 0.85,
    "til": 0.6,
    "seviyan": 0.45,
}
PIECE_GRAMS = {
    "gajar": 80.0,
    "aloo": 150.0,
    "tamatar": 100.0,
    "pyaaz": 100.0,
}
MIN_GRAMS = 0.1
MAX_GRAMS = 20000.0
ANCHOR_MIN_GRAMS = {
    "gajar": 100.0,
    "doodh": 200.0,
    "sooji": 20.0,
    "lauki": 100.0,
    "moong_dal": 30.0,
    "badam": 30.0,
    "kaju": 30.0,
    "atta": 30.0,
    "besan": 30.0,
    "nariyal": 30.0,
    "maida": 30.0,
    "dahi": 100.0,
    "til": 30.0,
    "khoya": 50.0,
    "paneer": 50.0,
}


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
        ("आधा", "aadha"),
        ("डेढ़", "dedh"),
        ("ढाई", "dhai"),
        ("पाव", "paav"),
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
        ("दाल", "dal"),
        ("खोया", "khoya"),
        ("इलायची", "elaichi"),
        ("गोभी", "gobhi"),
        ("मक्खन", "butter"),
        ("गुड़", "gud"),
        ("काजू", "kaju"),
        ("बादाम", "badam"),
        ("किशमिश", "kishmish"),
        ("चावल", "chawal"),
        ("सूजी", "sooji"),
        ("रवा", "sooji"),
        ("पिस्ता", "pista"),
        ("केसर", "kesar"),
        ("दालचीनी", "dalchini"),
        ("लौंग", "laung"),
        ("नारियल", "nariyal"),
        ("पानी", "paani"),
        ("मलाई", "cream"),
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
        ("daal", "dal"),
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
                raw = unicodedata.normalize("NFC", str(item.get("text", "")))
                chunks.append((normalize_transcript(raw), float(item.get("timestamp_sec", item.get("timestamp", 0))), raw))
            else:
                raw = unicodedata.normalize("NFC", str(item))
                chunks.append((normalize_transcript(raw), 0.0, raw))
        return [c for c in chunks if c[0]]

    text = unicodedata.normalize("NFC", str(transcript))
    parts = [part.strip() for part in re.split(r"(?<=[.!?।])\s+|[;।]", text) if part.strip()]
    if not parts:
        return []
    return [(normalize_transcript(part), 0.0, part) for part in parts]


def identify_dish(transcript: str, dish_hint: str | None = None) -> dict:
    if dish_hint:
        name = dish_hint.strip().lower()
        for configured_name, aliases in DISH_HINTS.items():
            if name == configured_name or any(
                name == alias.lower() for alias in aliases
            ):
                name = configured_name
                break
        family = DISH_FAMILIES.get(name, "other")
        return {"name": name, "family": family, "confidence": 1.0}

    text = normalize_transcript(str(transcript)).lower()
    specific_dishes = sorted(
        (name for name in DISH_HINTS if name not in {"halwa", "dal", "khichdi", "pulao"}),
        key=lambda name: max(map(len, DISH_HINTS[name])),
        reverse=True,
    )
    for name in specific_dishes:
        if any(re.search(_whole_word_pattern(hint), text) for hint in DISH_HINTS[name]):
            return {"name": name, "family": DISH_FAMILIES[name], "confidence": 0.96}

    if re.search(r"\bgajar\b.*\bhalwa\b|\bhalwa\b.*\bgajar\b", text):
        return {"name": "gajar ka halwa", "family": "halwa", "confidence": 0.93}
    if re.search(r"\bgajar\b", text) and not re.search(r"\b(?:matar|sabzi)\b", text):
        return {"name": "gajar ka halwa", "family": "halwa", "confidence": 0.75}
    for name in ("khichdi", "pulao", "dal"):
        if any(re.search(_whole_word_pattern(hint), text) for hint in DISH_HINTS[name]):
            if name == "dal":
                if re.search(r"\b(?:dal|daal)\s+(?:do|ke|kar|lo|dalo|daalo)\b", text):
                    continue
                if re.search(r"\b(?:daal|dalo|daalo)\s+(?:do|ke|kar)\b", text):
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
    return list(dict.fromkeys(name for name, _ in _ingredient_occurrences(sentence)))


def _ingredient_occurrences(sentence: str) -> list[tuple[str, re.Match]]:
    candidates = []
    for canonical, aliases in INGREDIENT_ALIASES.items():
        for alias in aliases:
            candidates.extend(
                (canonical, match)
                for match in re.finditer(_whole_word_pattern(alias), sentence, re.IGNORECASE)
            )
    candidates.sort(key=lambda item: (-(item[1].end() - item[1].start()), item[1].start()))
    selected = []
    for canonical, match in candidates:
        if any(
            match.start() < other.end() and match.end() > other.start()
            for _, other in selected
        ):
            continue
        selected.append((canonical, match))
    return sorted(selected, key=lambda item: item[1].start())


def _vague_term_for_ingredient(
    sentence: str,
    ingredient: str,
    ingredient_position: int | None = None,
) -> tuple[str, str]:
    ingredient_matches = [
        match for name, match in _ingredient_occurrences(sentence) if name == ingredient
    ]
    if not ingredient_matches:
        return "unspecified", "unspecified"
    if ingredient_position is None:
        ingredient_position = ingredient_matches[0].start()

    all_ingredients = [(match.start(), canonical) for canonical, match in _ingredient_occurrences(sentence)]
    candidates = []
    for phrase, level in LEXICON.items():
        for match in re.finditer(re.escape(phrase), sentence):
            distance = abs(match.start() - ingredient_position)
            nearest_ingredient = min(
                all_ingredients,
                key=lambda ingredient_match: abs(ingredient_match[0] - match.start()),
                default=(-1, None),
            )
            if distance <= 35 and nearest_ingredient == (ingredient_position, ingredient):
                term = VAGUE_WORD_ALIASES.get(phrase, phrase)
                candidates.append((distance, term, level))
    if not candidates:
        return "unspecified", "unspecified"
    _, term, level = min(candidates, key=lambda candidate: candidate[0])
    return term, level


def _grams_for_quantity(
    sentence: str,
    ingredient: str,
    ingredient_position: int | None = None,
) -> tuple[float | None, str | None]:
    text = sentence.lower()
    ingredient_matches = [match for name, match in _ingredient_occurrences(text) if name == ingredient]
    if not ingredient_matches:
        return None, None
    if ingredient_position is None:
        ingredient_position = ingredient_matches[0].start()

    spoon_matches = list(re.finditer(
        r"\b(?:do|ek|teen|chaar|paanch|two|three|four|five|\d+(?:\.\d+)?)\s*(?:chammach|चम्मच|spoon)\b",
        text,
    ))
    for match in spoon_matches:
        owner = None
        owner_distance = None
        owner_position = None
        direct_owner = None
        direct_owner_position = None
        for canonical, alias_match in _ingredient_occurrences(text):
            gap = text[match.end():alias_match.start()]
            if gap in ("", " "):
                direct_owner = canonical
                direct_owner_position = alias_match.start()
            distance = abs(match.start() - alias_match.start())
            if owner_distance is None or distance < owner_distance:
                owner_distance = distance
                owner = canonical
                owner_position = alias_match.start()
        if direct_owner:
            owner = direct_owner
            owner_position = direct_owner_position
        if owner == ingredient and owner_position == ingredient_position:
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
    all_occurrences = _ingredient_occurrences(text)
    for pattern, unit in patterns:
        for match in re.finditer(pattern, text):
            distance = abs(ingredient_position - match.start())
            nearest_occurrence = min(
                all_occurrences,
                key=lambda occurrence: abs(occurrence[1].start() - match.start()),
                default=(None, None),
            )
            if (
                distance <= 12
                and nearest_occurrence[0] == ingredient
                and nearest_occurrence[1].start() == ingredient_position
            ):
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
        fraction_matches = [
            match for match in re.finditer(rf"\b{fraction}\s*(?:kilo|kg)\b", text)
            if abs(match.start() - ingredient_position) <= 35
        ]
        if fraction_matches:
            match = min(fraction_matches, key=lambda item: abs(item.start() - ingredient_position))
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


def _raw_vague_phrase_details(
    sentence: str,
    ingredient: str,
    occurrence_index: int = 0,
) -> tuple[str, dict[str, int], dict[str, int]]:
    sentence = unicodedata.normalize("NFC", sentence)
    sentence_lower = sentence.lower()
    ingredient_matches = [
        match for name, match in _ingredient_occurrences(sentence_lower) if name == ingredient
    ]
    if not ingredient_matches:
        return ingredient, {"start": 0, "end": len(ingredient)}, {"start": 0, "end": len(ingredient)}

    ingredient_match = ingredient_matches[min(occurrence_index, len(ingredient_matches) - 1)]
    all_ingredients = [
        (match.start(), canonical)
        for canonical, match in _ingredient_occurrences(sentence_lower)
    ]
    phrase_matches = [
        match
        for phrase in LEXICON
        for match in re.finditer(re.escape(phrase), sentence_lower)
        if abs(match.start() - ingredient_match.start()) <= 35
        and min(
            all_ingredients,
            key=lambda item: abs(item[0] - match.start()),
            default=(-1, None),
        ) == (ingredient_match.start(), ingredient)
    ]
    if phrase_matches:
        nearest = min(phrase_matches, key=lambda match: abs(match.start() - ingredient_match.start()))
        start = min(nearest.start(), ingredient_match.start())
        end = max(nearest.end(), ingredient_match.end())
        while start < end and sentence[start].isspace():
            start += 1
        while end > start and sentence[end - 1] in " ,.":
            end -= 1
    else:
        start, end = ingredient_match.start(), ingredient_match.end()
    return (
        sentence[start:end],
        {"start": start, "end": end},
        {"start": ingredient_match.start(), "end": ingredient_match.end()},
    )


def _raw_vague_phrase(sentence: str, ingredient: str) -> str:
    return _raw_vague_phrase_details(sentence, ingredient)[0]


def _raw_quantity_ingredient_details(
    sentence: str,
    ingredient: str,
    occurrence_index: int = 0,
) -> tuple[str, dict[str, int], dict[str, int]]:
    sentence = unicodedata.normalize("NFC", sentence)
    matches = [match for name, match in _ingredient_occurrences(sentence) if name == ingredient]
    if not matches:
        return ingredient, {"start": 0, "end": len(ingredient)}, {"start": 0, "end": len(ingredient)}
    match = matches[min(occurrence_index, len(matches) - 1)]
    number = r"(?:ek|एक|do|दो|teen|तीन|chaar|चार|paanch|पाँच|chhe|छह|saat|सात|aath|आठ|nau|नौ|das|दस|one|two|three|four|five|six|seven|eight|nine|ten|aadha|आधा|dedh|डेढ़|dhai|ढाई|paav|पाव|half|\d+(?:\.\d+)?)"
    units = r"(?:kilo|किलो|kg|gram|grams|gm|g|ग्राम|cup|cups|कप|tbsp|tsp|katori|कटोरी|glass|ml|l|piece|pieces|chammach|चम्मच|spoon)"
    prefix = list(re.finditer(rf"\b{number}(?:\s+{units})?\s*$", sentence[:match.start()], re.IGNORECASE))
    suffix = re.match(rf"\s*{number}(?:\s+{units})?", sentence[match.end():], re.IGNORECASE)
    starts = [match.start()]
    ends = [match.end()]
    if prefix:
        starts.append(prefix[-1].start())
    if suffix:
        ends.append(match.end() + suffix.end())
    start, end = min(starts), max(ends)
    while start < end and sentence[start].isspace():
        start += 1
    while end > start and sentence[end - 1] in " ,.":
        end -= 1
    return (
        sentence[start:end],
        {"start": start, "end": end},
        {"start": match.start(), "end": match.end()},
    )


def _raw_quantity_ingredient_phrase(sentence: str, ingredient: str) -> str:
    return _raw_quantity_ingredient_details(sentence, ingredient)[0]


def _is_count_quantity(raw_phrase: str, ingredient: str) -> bool:
    normalized = normalize_transcript(raw_phrase)
    aliases = "|".join(
        re.escape(normalize_transcript(alias))
        for alias in INGREDIENT_ALIASES.get(ingredient, (ingredient,))
    )
    number = "|".join(re.escape(word) for word in NUMBER_WORDS)
    return bool(re.search(rf"\b(?:{number}|\d+)\s+(?:{aliases})\b", normalized))


def _extract_steps(chunks: list[tuple[str, float, str]]) -> list[dict]:
    steps = []
    ignored = {"aur", "theek", "haan", "yes", "ok"}
    for chunk_index, (normalized, timestamp, original) in enumerate(chunks):
        words = re.findall(r"[^\s]+", original)
        if not original or len(words) < 2 or normalized in ignored:
            continue
        cue_match = re.search(r"(jab tak .*|until .*|keep .*|tak .*?[^.]{2,})", normalized, re.I)
        cue = cue_match.group(1).strip() if cue_match else ""
        steps.append({
            "order": len(steps) + 1,
            "chunk_index": chunk_index,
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
    if dish["name"] not in ML_SUPPORTED_DISHES:
        warnings.append(f"No dish-specific ML statistics are listed for '{dish['name']}'.")

    known = []
    to_quantify = []
    anchor = None
    occurrence_number = 0
    for chunk_index, (text, timestamp, original) in enumerate(chunks):
        ingredient_occurrences = _ingredient_occurrences(text)
        occurrence_indexes = {}
        for ingredient, match in ingredient_occurrences:
            occurrence_index = occurrence_indexes.get(ingredient, 0)
            occurrence_indexes[ingredient] = occurrence_index + 1
            occurrence_number += 1
            occurrence_id = f"a{occurrence_number}"
            grams, _ = _grams_for_quantity(text, ingredient, match.start())
            demoted_quantity = False
            if grams is not None:
                raw_phrase, source_span, ingredient_span = _raw_quantity_ingredient_details(
                    original, ingredient, occurrence_index
                )
                anchor_name = ANCHOR_INGREDIENTS.get(dish["name"])
                implausible = not MIN_GRAMS <= grams <= MAX_GRAMS
                if implausible:
                    warnings.append(
                        f"{ingredient}: {grams:g} g from '{raw_phrase}' is implausible; "
                        "sent to the ML step as vague."
                    )
                    grams = None
                    demoted_quantity = True
            if grams is not None:
                item = {
                    "name": ingredient,
                    "grams": grams,
                    "raw_phrase": raw_phrase or ingredient,
                    "timestamp_sec": timestamp,
                    "occurrence_id": occurrence_id,
                    "chunk_index": chunk_index,
                    "source_span": source_span,
                    "ingredient_span": ingredient_span,
                    "source": "estimated" if _is_count_quantity(raw_phrase, ingredient) else "stated",
                }
                known.append(item)
            elif demoted_quantity or _has_vague_quantity(text):
                vague_word, level = _vague_term_for_ingredient(text, ingredient, match.start())
                category = VAGUE_CATEGORIES.get(level, "unknown")
                raw_phrase, source_span, ingredient_span = _raw_vague_phrase_details(
                    original, ingredient, occurrence_index
                )
                to_quantify.append({
                    "id": f"q{len(to_quantify) + 1}",
                    "occurrence_id": occurrence_id,
                    "name": ingredient,
                    "raw_phrase": raw_phrase,
                    "vague_level": level,
                    "vague_word": vague_word,
                    "category": category,
                    "timestamp_sec": timestamp,
                    "context": text,
                    "chunk_index": chunk_index,
                    "source_span": source_span,
                    "ingredient_span": ingredient_span,
                })

    main_ingredient = ANCHOR_INGREDIENTS.get(dish["name"])
    anchor_items = [item for item in known if item["name"] == main_ingredient]
    anchor_min = ANCHOR_MIN_GRAMS.get(main_ingredient, MIN_GRAMS)
    if main_ingredient and anchor_items and sum(item["grams"] for item in anchor_items) < anchor_min:
        for item in anchor_items:
            known.remove(item)
            to_quantify.append({
                "id": f"q{len(to_quantify) + 1}",
                "occurrence_id": item["occurrence_id"],
                "name": item["name"],
                "raw_phrase": item["raw_phrase"],
                "vague_level": "unspecified",
                "vague_word": "unspecified",
                "category": "unknown",
                "timestamp_sec": item["timestamp_sec"],
                "context": chunks[item["chunk_index"]][0],
                "chunk_index": item["chunk_index"],
                "source_span": item["source_span"],
                "ingredient_span": item["ingredient_span"],
            })
        warnings.append(
            f"{main_ingredient}: total stated anchor amount is implausible below "
            f"{anchor_min:g} g; "
            "sent to the ML step as vague."
        )

    if main_ingredient:
        anchor_items = [item for item in known if item["name"] == main_ingredient]
        vague_anchor_items = [item for item in to_quantify if item["name"] == main_ingredient]
        if anchor_items and not vague_anchor_items:
            grams = sum(item["grams"] for item in anchor_items)
            source = "estimated" if any(item["source"] == "estimated" for item in anchor_items) else "stated"
            if anchor_min <= grams <= MAX_GRAMS:
                anchor = {"ingredient": main_ingredient, "grams": grams, "source": source}
            else:
                warnings.append(
                    f"Anchor quantity is outside the expected {anchor_min:g} g to "
                    f"{MAX_GRAMS:g} g range; verify it."
                )
        elif vague_anchor_items:
            warnings.append("Anchor quantity is incomplete because one or more anchor additions are vague.")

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


_WORD_BOUNDARY = r"[\w\u0900-\u097F]"


def _compact_display(display: str) -> str:
    return re.sub(r"\s+to\s+", "-", re.sub(r"^about\s+", "", display.strip()))


def fill_line(
    text: str,
    ingredients: list[dict],
    compact: bool = True,
    replace_names: set[str] | None = None,
    chunk_index: int | None = None,
) -> tuple[str, list[dict]]:
    text = unicodedata.normalize("NFC", text)
    if replace_names is None:
        replace_names = {
            item["name"] for item in ingredients
            if item.get("confidence", 1.0) < 1.0
        }
    matches = []
    for item in ingredients:
        phrase = unicodedata.normalize("NFC", item.get("cook_said") or "").strip()
        source_span = item.get("source_span")
        ingredient_span = item.get("ingredient_span")
        if (
            source_span
            and chunk_index is not None
            and item.get("chunk_index") == chunk_index
            and 0 <= source_span.get("start", -1) < source_span.get("end", -1) <= len(text)
        ):
            start, end = source_span["start"], source_span["end"]
            if (
                phrase
                and re.fullmatch(
                    rf"(?<!{_WORD_BOUNDARY}){re.escape(phrase)}(?!{_WORD_BOUNDARY})",
                    text[start:end],
                    re.IGNORECASE,
                )
            ):
                matches.append((start, end, item, ingredient_span, False))
                continue
        if (
            not phrase
            or item["name"] not in replace_names
            or item.get("display") == "amount unresolved"
        ):
            continue
        match = re.search(
            rf"(?<!{_WORD_BOUNDARY}){re.escape(phrase)}(?!{_WORD_BOUNDARY})",
            text,
            re.IGNORECASE,
        )
        if match:
            matches.append((match.start(), match.end(), item, None, False))

    accepted = []

    def is_available(start: int, end: int) -> bool:
        return all(end <= other_start or start >= other_end for other_start, other_end, *_ in accepted)

    for start, end, item, ingredient_span, _ in sorted(matches, key=lambda match: match[1] - match[0]):
        if is_available(start, end):
            accepted.append((start, end, item, ingredient_span, False))
            continue
        words = list(re.finditer(rf"{_WORD_BOUNDARY}+", text[start:end]))
        if words:
            word_start = start + words[-1].start()
            word_end = start + words[-1].end()
            if is_available(word_start, word_end):
                accepted.append((word_start, word_end, item, None, True))

    replacements = []
    for start, end, item, ingredient_span, shared_phrase in sorted(accepted, key=lambda match: match[0], reverse=True):
        if item.get("display") == "amount unresolved":
            continue
        display = item["display"]
        amount = _compact_display(display) if compact else display
        if ingredient_span and start <= ingredient_span.get("start", -1) < ingredient_span.get("end", -1) <= end:
            ingredient_label = text[ingredient_span["start"]:ingredient_span["end"]]
        else:
            ingredient_label = text[start:end] if shared_phrase else item["name"]
        text = f"{text[:start]}{amount} {ingredient_label}{text[end:]}"
        replacements.append({
            "ingredient": item["name"],
            "occurrence_id": item.get("occurrence_id"),
            "cook_said": item["cook_said"],
            "display": amount,
            "confidence": item["confidence"],
            "flag_for_user": item["flag_for_user"],
        })
    return text, replacements[::-1]


def fill_step_text(
    text: str,
    ingredients: list[dict],
    replace_names: set[str] | None = None,
    chunk_index: int | None = None,
) -> str:
    return fill_line(text, ingredients, replace_names=replace_names, chunk_index=chunk_index)[0]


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
    render_ingredients = []
    notes = []

    for known in ml_request["known_ingredients"]:
        grams = float(known["grams"])
        ingredient = {
            "name": known["name"],
            "occurrence_id": known["occurrence_id"],
            "display": f"{_format_number(grams)} g" if grams < 1000 else f"{_format_number(grams / 1000)} kg",
            "grams": {"low": grams, "mid": grams, "high": grams},
            "cook_said": known["raw_phrase"],
            "confidence": 1.0,
            "flag_for_user": False,
        }
        ingredients.append(ingredient)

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
        ingredient = {
            "name": item["name"],
            "occurrence_id": item["occurrence_id"],
            "display": display,
            "grams": grams,
            "cook_said": item["raw_phrase"],
            "confidence": confidence,
            "flag_for_user": flag,
        }
        ingredients.append(ingredient)
        render_ingredients.append({
            **ingredient,
            "chunk_index": item.get("chunk_index"),
            "source_span": item.get("source_span"),
            "ingredient_span": item.get("ingredient_span"),
        })

    extracted_steps = ml_request.get("steps")
    if isinstance(extracted_steps, list) and extracted_steps:
        steps = []
        for index, step in enumerate(extracted_steps, start=1):
            step_chunk_index = step.get("chunk_index")
            step_ingredients = [
                item for item in render_ingredients
                if step_chunk_index is None or item.get("chunk_index") in (None, step_chunk_index)
            ]
            text = fill_step_text(
                step["text"],
                step_ingredients,
                replace_names={item["name"] for item in step_ingredients},
                chunk_index=step_chunk_index,
            )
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
                ing = next((entry for entry in ingredients if entry["occurrence_id"] == item["occurrence_id"]), None)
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
