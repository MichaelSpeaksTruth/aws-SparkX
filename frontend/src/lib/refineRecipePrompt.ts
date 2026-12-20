import type {
  LanguageMode,
  LocalizedText,
  RecipeResponse,
  RefineInputPayload,
  RefinedGramsRange,
  RefinedIngredient,
  RefinedRecipe,
  RefinedStep,
} from "@/types/recipe";

export const GROQ_CHAT_COMPLETIONS_URL =
  "https://api.groq.com/openai/v1/chat/completions";

export const DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b";

export const FALLBACK_GROQ_MODELS = [
  "openai/gpt-oss-120b",
  "qwen/qwen3.8-27b",
  "openai/gpt-oss-20b",
] as const;

const MAX_TRANSCRIPT_CHARS = 4500;
const MAX_RAW_INGREDIENTS = 40;
const MAX_RAW_STEPS = 50;

export const GROQ_SYSTEM_PROMPT = `You are an executive Indian culinary editor turning noisy speech-to-text cooking transcripts (Whisper Hindi/Hinglish/English drift, phonetic typos like "aadha kab" -> "half cup", "dhim yaj phe" -> "low flame", "खमश" -> "chammach", "दूद" -> "doodh", "डेस्टी" -> "tasty") into a single publication-grade, complete, multi-lingual recipe JSON.

Follow these rules strictly:
1. Hallucination & sanity repair:
   - Correct absurd ASR hallucinations using culinary common sense (e.g., if a sweet dish like Gajar ka Halwa says "add salt", drop it).
   - If an ingredient is explicitly negated (e.g., "do not add pistachios", "mat daalna"), exclude it completely from ingredients and steps.
   - Strictly ignore non-recipe chatter ("faltu" discussion): drop greetings, intros ("aaj hum banayenge"), channel plugs, taste praise ("bahut tasty banta hai"), pressure-cooker anecdotes, and repeated filler sentences.
2. Fix over-inflated / duplicate ingredient quantities:
   - Merge repeated mentions of the same ingredient into ONE realistic addition (e.g., mentioning "doodh" 6 times while describing milk already in the pan is ONE milk entry, NOT 6x milk).
   - Output realistic, properly proportioned grams: { "low", "mid", "high" } for a standard batch based on the anchor ingredient. If an item is purely "to taste" with no meaningful gram amount, use null for low/mid/high and set a short display_unit like "to taste".
   - Provide a concise display_unit (e.g., "500 g", "75-100 g", "1/2 tsp").
3. Complete, detailed step-by-step extraction (NO over-compression):
   - DO NOT summarize the whole recipe into 1–3 steps. You MUST cover every real cooking action from prep to final plating/garnish in chronological order.
   - Calculate the appropriate number of detailed steps based on the distinct cooking actions in the transcript and video duration (typically 8 to 14 distinct, detailed steps for a 3–5 minute recipe; minimum 6 steps for any standard cooked dish).
   - Each step MUST be detailed and actionable (2–3 clear sentences when needed), explicitly stating:
     (a) What is added (with exact quantity from the ingredients list)
     (b) How it is cooked (stirring, covering, roasting, simmering, mashing, tempering, etc.)
     (c) Flame level (low / medium / high) and duration (minutes) if mentioned or implied
     (d) Visual doneness cue (e.g., softened carrots, milk reduced, ghee separating, glossy texture)
   - Only return fewer than 6 steps if the raw input genuinely contains only 1–3 tiny actions.
4. Preserve visual cues:
   - Whenever any raw_step has a non-empty visual_cue, map it onto the corresponding step and include "source_order" (the raw step order number or array of numbers) so zero visual cues are lost.
   - Keep visual_cue concise and concrete, written in the SAME language/script as that step array ("hinglish" in Roman Hinglish, "english" in English, "hindi" in Devanagari Hindi).
5. STRICT Language Separation across ALL THREE languages (ZERO leaks):
   - "steps_by_language.english": 100% pure English only. NEVER put Hindi or Hinglish words or sentences here (e.g., translate "dheemi aanch par bhoono" to "roast on low heat", "kadhai" may be "heavy-bottomed pan / wok (kadhai)" only once if needed, never Hinglish grammar or verbs).
   - "steps_by_language.hinglish": 100% clean Roman Hinglish (Latin alphabet ONLY, zero Devanagari characters).
   - "steps_by_language.hindi": 100% pure Hindi in Devanagari script ONLY (zero English sentences).
   - Every language array ("hinglish", "english", "hindi") MUST have the EXACT same number of steps (>= 6 steps for full recipes) with matching "order" and "timestamp_sec".
   - Also keep "title", "ingredients[].name", "ingredients[].note", and "chef_tips" strictly separated into their respective languages/scripts.
6. Track what you fixed in "corrections_made": 2 to 6 short, honest bullet strings describing actual repairs made (e.g., "Merged repeated milk mentions into one realistic range", "Removed negated pistachios", "Corrected ASR phonetic typos"). Never claim a repair you did not make.

Return ONLY valid JSON matching this exact schema:
{
  "title": {
    "hinglish": "Gajar Ka Halwa",
    "english": "Carrot Halwa",
    "hindi": "गाजर का हलवा"
  },
  "servings_base": 4,
  "prep_time_min": 15,
  "cook_time_min": 35,
  "ingredients": [
    {
      "id": "ing-1",
      "name": { "hinglish": "Gajar", "english": "Carrots (grated)", "hindi": "गाजर (कद्दूकस की हुई)" },
      "grams": { "low": 500, "mid": 500, "high": 500 },
      "display_unit": "500 g",
      "note": { "hinglish": "Laal wali gajar", "english": "Red carrots recommended", "hindi": "लाल गाजर इस्तेमाल करें" },
      "is_optional": false
    }
  ],
  "steps_by_language": {
    "hinglish": [
      { "order": 1, "text": "...", "timestamp_sec": 0, "visual_cue": null, "source_order": 1 }
    ],
    "english": [
      { "order": 1, "text": "...", "timestamp_sec": 0, "visual_cue": null, "source_order": 1 }
    ],
    "hindi": [
      { "order": 1, "text": "...", "timestamp_sec": 0, "visual_cue": null, "source_order": 1 }
    ]
  },
  "chef_tips": {
    "hinglish": ["..."],
    "english": ["..."],
    "hindi": ["..."]
  },
  "corrections_made": [
    "..."
  ]
}`;

const DEVANAGARI_RE = /[\u0900-\u097F]/;
const DEVANAGARI_GLOBAL_RE = /[\u0900-\u097F]/g;
const LATIN_GLOBAL_RE = /[A-Za-z]/g;
const HINGLISH_MARKER_RE =
  /\b(sabse|pehle|daalo|daalein|dalo|dalein|kare|karein|karo|bhoono|bhuno|pakao|pakayein|milao|milayein|chalao|chalate|dheemi|dhimi|aanch|raho|rahein|jaaye|jaye|taiyar|taiyaar|samagri|banta|banega|maap|beech|sath|saath|mein|aur|nahi|zyada|thoda|bahut|halka|swaad|anusaar|chutki)\b/gi;
const GROQ_MAX_TOKENS = 4096;
const GROQ_TEMPERATURE = 0.15;
const MIN_REQUIRED_STEPS_FOR_FULL_RECIPE = 4;

export function isMostlyDevanagari(text: string): boolean {
  const devanagariCount = (text.match(DEVANAGARI_GLOBAL_RE) ?? []).length;
  if (devanagariCount === 0) return false;
  const latinCount = (text.match(LATIN_GLOBAL_RE) ?? []).length;
  return devanagariCount >= latinCount * 2;
}

function hasHinglishLeak(text: string): boolean {
  const matches = text.match(HINGLISH_MARKER_RE) ?? [];
  const unique = new Set(matches.map((m) => m.toLowerCase()));
  return unique.size >= 2;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toFiniteNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim().length > 0) {
    const parsed = Number(value.trim());
    if (Number.isFinite(parsed)) return parsed;
  }
  return null;
}

function cleanStr(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function compactWhitespace(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

export function buildRefineInputPayload(raw: RecipeResponse): RefineInputPayload {
  const rawStepsInput = Array.isArray(raw.steps) ? raw.steps : [];
  const rawIngredientsInput = Array.isArray(raw.ingredients) ? raw.ingredients : [];

  const raw_steps = rawStepsInput
    .filter((s) => Boolean(s && typeof s === "object"))
    .slice(0, MAX_RAW_STEPS)
    .map((step, index) => {
      const text = compactWhitespace(
        cleanStr(step.text) ||
          cleanStr(step.text_hinglish) ||
          cleanStr(step.text_english) ||
          cleanStr(step.text_hindi)
      );
      const order =
        typeof step.order === "number" && Number.isFinite(step.order)
          ? step.order
          : typeof step.step_number === "number" && Number.isFinite(step.step_number)
            ? step.step_number
            : index + 1;
      const timestamp_sec =
        typeof step.timestamp_sec === "number" && Number.isFinite(step.timestamp_sec)
          ? step.timestamp_sec
          : parseTimestampToSec(step.timestamp);
      const visual_cue = cleanStr(step.visual_cue) || null;
      return { order, timestamp_sec, text, visual_cue };
    });

  const explicitTranscript = compactWhitespace(
    cleanStr(raw.raw_transcript) ||
      cleanStr(raw.transcript) ||
      cleanStr(raw.full_transcript)
  );
  const joinedSteps = raw_steps
    .map((s) => s.text)
    .filter(Boolean)
    .join(" ");
  const fullTranscript = explicitTranscript || joinedSteps;
  const raw_transcript =
    fullTranscript.length > MAX_TRANSCRIPT_CHARS
      ? `${fullTranscript.slice(0, MAX_TRANSCRIPT_CHARS)}...`
      : fullTranscript;

  const raw_ingredients = rawIngredientsInput
    .filter((item) => Boolean(item && typeof item === "object"))
    .slice(0, MAX_RAW_INGREDIENTS)
    .map((item) => {
      const itemRecord = item as unknown as Record<string, unknown>;
      const gramsObj = isRecord(item.grams) ? item.grams : null;
      const low = toFiniteNumber(gramsObj?.low) ?? toFiniteNumber(item.low_g);
      const mid = toFiniteNumber(gramsObj?.mid) ?? toFiniteNumber(item.best_g);
      const high = toFiniteNumber(gramsObj?.high) ?? toFiniteNumber(item.high_g);
      const cook_said = compactWhitespace(
        cleanStr(item.cook_said) || cleanStr(item.original_phrase)
      );
      const visual_cue = cleanStr(itemRecord.visual_cue) || null;
      return {
        name: compactWhitespace(cleanStr(item.name) || cleanStr(item.display) || "Ingredient"),
        grams: { low, mid, high },
        cook_said,
        visual_cue,
      };
    });

  return {
    raw_title: compactWhitespace(cleanStr(raw.dish) || "Untitled Recipe"),
    raw_transcript,
    raw_ingredients,
    raw_steps,
  };
}

function parseTimestampToSec(value: string | null | undefined): number | null {
  if (typeof value !== "string") return null;
  const parts = value.trim().split(":").map((p) => Number(p));
  if (parts.some((p) => !Number.isFinite(p) || p < 0)) return null;
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return null;
}

export function getModelFallbackOrder(preferredModel?: string | null): string[] {
  const ordered: string[] = [];
  const preferred = cleanStr(preferredModel);
  if (preferred) ordered.push(preferred);
  for (const model of FALLBACK_GROQ_MODELS) {
    if (!ordered.includes(model)) ordered.push(model);
  }
  return ordered;
}

export function extractJsonObject(rawContent: string): unknown {
  const trimmed = rawContent.trim();
  const withoutFences = trimmed
    .replace(/^```(?:json)?\s*/i, "")
    .replace(/\s*```$/i, "")
    .trim();

  try {
    return JSON.parse(withoutFences);
  } catch {
    const start = withoutFences.indexOf("{");
    const end = withoutFences.lastIndexOf("}");
    if (start >= 0 && end > start) {
      return JSON.parse(withoutFences.slice(start, end + 1));
    }
    throw new Error("Groq response did not contain valid JSON.");
  }
}

function normalizeLocalized(value: unknown, fallback = ""): LocalizedText {
  if (typeof value === "string") {
    const clean = value.trim() || fallback;
    return { hinglish: clean, english: clean, hindi: clean };
  }
  if (!isRecord(value)) {
    return { hinglish: fallback, english: fallback, hindi: fallback };
  }
  const hinglish = cleanStr(value.hinglish);
  const english = cleanStr(value.english);
  const hindi = cleanStr(value.hindi);
  const any = hinglish || english || hindi || fallback;
  return {
    hinglish: hinglish || english || any,
    english: english || hinglish || any,
    hindi: hindi || hinglish || english || any,
  };
}

function normalizeGrams(value: unknown): RefinedGramsRange {
  if (!isRecord(value)) {
    return { low: null, mid: null, high: null };
  }
  const sanitize = (n: number | null): number | null => {
    if (n === null || n < 0) return null;
    return Math.round(n * 10) / 10;
  };
  let low = sanitize(toFiniteNumber(value.low));
  let mid = sanitize(toFiniteNumber(value.mid));
  let high = sanitize(toFiniteNumber(value.high));

  if (low !== null && high !== null && low > high) {
    const tmp = low;
    low = high;
    high = tmp;
  }
  if (mid === null && low !== null && high !== null) {
    mid = Math.round(((low + high) / 2) * 10) / 10;
  }
  return { low, mid, high };
}

function normalizeSourceOrder(value: unknown): number | number[] | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (Array.isArray(value)) {
    const nums = value.filter((v): v is number => typeof v === "number" && Number.isFinite(v));
    return nums.length > 0 ? nums : null;
  }
  return null;
}

function collectSourceOrders(sourceOrder: number | number[] | null | undefined): number[] {
  if (typeof sourceOrder === "number") return [sourceOrder];
  if (Array.isArray(sourceOrder)) return sourceOrder;
  return [];
}

function formatGramsDisplay(grams: RefinedGramsRange): string {
  const fmt = (n: number) => (n >= 10 ? String(Math.round(n)) : String(Math.round(n * 10) / 10));
  if (grams.low !== null && grams.high !== null) {
    return grams.low === grams.high
      ? `${fmt(grams.low)} g`
      : `${fmt(grams.low)}–${fmt(grams.high)} g`;
  }
  if (grams.mid !== null) return `${fmt(grams.mid)} g`;
  if (grams.low !== null) return `${fmt(grams.low)} g`;
  if (grams.high !== null) return `${fmt(grams.high)} g`;
  return "To taste";
}

function normalizeStepList(rawList: unknown): RefinedStep[] {
  if (!Array.isArray(rawList)) return [];
  return rawList
    .filter(isRecord)
    .map((step, idx) => {
      const text = cleanStr(step.text);
      const order = idx + 1;
      const timestamp_sec = toFiniteNumber(step.timestamp_sec);
      const visual_cue = cleanStr(step.visual_cue) || null;
      const source_order = normalizeSourceOrder(step.source_order);
      return { order, text, timestamp_sec, visual_cue, source_order };
    })
    .filter((step) => step.text.length > 0);
}

function attachMissingVisualCues(
  steps: RefinedStep[],
  rawSteps: RefineInputPayload["raw_steps"]
): RefinedStep[] {
  if (!steps.length || !rawSteps.length) return steps;

  const cueByOrder = new Map<number, string>();
  const rawStepsWithCue: Array<{ order: number; timestamp_sec: number | null; cue: string }> = [];

  for (const rawStep of rawSteps) {
    const cue = cleanStr(rawStep.visual_cue);
    if (!cue) continue;
    cueByOrder.set(rawStep.order, cue);
    rawStepsWithCue.push({
      order: rawStep.order,
      timestamp_sec: rawStep.timestamp_sec,
      cue,
    });
  }

  if (!rawStepsWithCue.length) return steps;

  const usedRawOrders = new Set<number>();
  const hydrated = steps.map((step) => {
    const refs = collectSourceOrders(step.source_order);
    let cue = step.visual_cue;
    for (const ref of refs) {
      const refCue = cueByOrder.get(ref);
      if (refCue) {
        usedRawOrders.add(ref);
        if (!cue) {
          cue = refCue;
        }
      }
    }
    if (cue) {
      const lowerCue = cue.toLowerCase();
      for (const rawCue of rawStepsWithCue) {
        if (lowerCue.includes(rawCue.cue.toLowerCase().slice(0, 18))) {
          usedRawOrders.add(rawCue.order);
        }
      }
    }
    return cue !== step.visual_cue ? { ...step, visual_cue: cue } : step;
  });

  // Ensure any raw visual cue still unmatched is attached to the closest synthesized step
  const maxRawOrder = Math.max(...rawSteps.map((r) => r.order), 1);
  for (const rawCue of rawStepsWithCue) {
    if (usedRawOrders.has(rawCue.order)) continue;
    let targetIdx = 0;

    if (rawCue.timestamp_sec !== null) {
      let bestDist = Infinity;
      hydrated.forEach((step, idx) => {
        if (step.timestamp_sec === null) return;
        const dist = Math.abs(step.timestamp_sec - rawCue.timestamp_sec!);
        if (dist < bestDist) {
          bestDist = dist;
          targetIdx = idx;
        }
      });
      if (!Number.isFinite(bestDist)) {
        targetIdx = Math.min(
          hydrated.length - 1,
          Math.floor(((rawCue.order - 1) / maxRawOrder) * hydrated.length)
        );
      }
    } else {
      targetIdx = Math.min(
        hydrated.length - 1,
        Math.floor(((rawCue.order - 1) / maxRawOrder) * hydrated.length)
      );
    }

    const existing = hydrated[targetIdx].visual_cue;
    if (!existing) {
      hydrated[targetIdx] = { ...hydrated[targetIdx], visual_cue: rawCue.cue };
    } else if (!existing.toLowerCase().includes(rawCue.cue.toLowerCase())) {
      hydrated[targetIdx] = {
        ...hydrated[targetIdx],
        visual_cue: `${existing} · ${rawCue.cue}`,
      };
    }
  }

  return hydrated;
}

export function normalizeRefinedRecipe(
  raw: unknown,
  input: RefineInputPayload
): RefinedRecipe {
  if (!isRecord(raw)) {
    throw new Error("Refined recipe JSON must be an object.");
  }

  const title = normalizeLocalized(raw.title, input.raw_title || "Recipe");

  const servingsRaw = toFiniteNumber(raw.servings_base);
  const servings_base =
    servingsRaw !== null && servingsRaw > 0 && servingsRaw <= 50
      ? Math.round(servingsRaw * 10) / 10
      : null;

  const prepRaw = toFiniteNumber(raw.prep_time_min);
  const prep_time_min =
    prepRaw !== null && prepRaw >= 0 && prepRaw <= 600 ? Math.round(prepRaw) : null;

  const cookRaw = toFiniteNumber(raw.cook_time_min);
  const cook_time_min =
    cookRaw !== null && cookRaw >= 0 && cookRaw <= 1440 ? Math.round(cookRaw) : null;

  const ingredients: RefinedIngredient[] = Array.isArray(raw.ingredients)
    ? raw.ingredients
        .filter(isRecord)
        .map((item, idx) => {
          const grams = normalizeGrams(item.grams);
          const display_unit = cleanStr(item.display_unit) || formatGramsDisplay(grams);
          return {
            id: cleanStr(item.id) || `ing-${idx + 1}`,
            name: normalizeLocalized(item.name, "Ingredient"),
            grams,
            display_unit,
            note: normalizeLocalized(item.note, ""),
            is_optional: Boolean(item.is_optional),
          };
        })
        .filter((ing) => ing.name.hinglish.length > 0 || ing.name.english.length > 0)
    : [];

  const stepsObj = isRecord(raw.steps_by_language) ? raw.steps_by_language : {};
  const hinglishSteps = normalizeStepList(stepsObj.hinglish);
  const englishSteps = normalizeStepList(stepsObj.english);
  const hindiSteps = normalizeStepList(stepsObj.hindi);

  const hasAnyStep =
    hinglishSteps.length > 0 ||
    englishSteps.length > 0 ||
    hindiSteps.length > 0;

  if (!hasAnyStep) {
    throw new Error("Refined recipe returned no cooking steps.");
  }

  // Never silently substitute Hinglish into English or Hindi tabs — preserve actual
  // arrays so validateRefinedRecipe() can catch missing languages and trigger a retry.
  const steps_by_language: Record<LanguageMode, RefinedStep[]> = {
    hinglish: attachMissingVisualCues(hinglishSteps, input.raw_steps),
    english: attachMissingVisualCues(englishSteps, input.raw_steps),
    hindi: attachMissingVisualCues(hindiSteps, input.raw_steps),
  };

  const tipsObj = isRecord(raw.chef_tips) ? raw.chef_tips : {};
  const normalizeTips = (value: unknown): string[] =>
    Array.isArray(value)
      ? value.map((t) => cleanStr(t)).filter(Boolean)
      : [];

  const tipsHinglish = normalizeTips(tipsObj.hinglish);
  const tipsEnglish = normalizeTips(tipsObj.english);
  const tipsHindi = normalizeTips(tipsObj.hindi);

  const chef_tips: Record<LanguageMode, string[]> = {
    hinglish: tipsHinglish,
    english: tipsEnglish,
    hindi: tipsHindi,
  };

  const corrections_made = Array.isArray(raw.corrections_made)
    ? raw.corrections_made.map((c) => cleanStr(c)).filter(Boolean)
    : [];

  return {
    title,
    servings_base,
    prep_time_min,
    cook_time_min,
    ingredients,
    steps_by_language,
    chef_tips,
    corrections_made,
  };
}

export function validateRefinedRecipeCompleteness(
  recipe: RefinedRecipe,
  input: RefineInputPayload
): { valid: true } | { valid: false; minCount: number; reason: string } {
  const hinglishLen = recipe.steps_by_language.hinglish.length;
  const englishLen = recipe.steps_by_language.english.length;
  const hindiLen = recipe.steps_by_language.hindi.length;
  const minCount = Math.min(hinglishLen, englishLen, hindiLen);

  if (hinglishLen === 0 || englishLen === 0 || hindiLen === 0) {
    return {
      valid: false,
      minCount,
      reason: `Missing steps in one or more languages (hinglish=${hinglishLen}, english=${englishLen}, hindi=${hindiLen})`,
    };
  }

  if (hinglishLen !== englishLen || englishLen !== hindiLen) {
    return {
      valid: false,
      minCount,
      reason: `Language step counts do not match (hinglish=${hinglishLen}, english=${englishLen}, hindi=${hindiLen})`,
    };
  }

  if (
    input.raw_steps.length >= MIN_REQUIRED_STEPS_FOR_FULL_RECIPE &&
    minCount < MIN_REQUIRED_STEPS_FOR_FULL_RECIPE
  ) {
    return {
      valid: false,
      minCount,
      reason: `Only ${minCount} step(s) returned for a recipe with ${input.raw_steps.length} raw steps (minimum ${MIN_REQUIRED_STEPS_FOR_FULL_RECIPE} required)`,
    };
  }

  if (recipe.steps_by_language.english.some((s) => DEVANAGARI_RE.test(s.text))) {
    return {
      valid: false,
      minCount,
      reason: "Devanagari script leaked into english steps",
    };
  }

  if (recipe.steps_by_language.english.some((s) => hasHinglishLeak(s.text))) {
    return {
      valid: false,
      minCount,
      reason: "Hinglish words leaked into english steps",
    };
  }

  if (recipe.steps_by_language.hinglish.some((s) => DEVANAGARI_RE.test(s.text))) {
    return {
      valid: false,
      minCount,
      reason: "Devanagari script leaked into hinglish steps",
    };
  }

  if (recipe.steps_by_language.hindi.some((s) => !isMostlyDevanagari(s.text))) {
    return {
      valid: false,
      minCount,
      reason: "One or more hindi steps are not written in Devanagari Hindi",
    };
  }

  if (recipe.chef_tips.hindi.some((tip) => !isMostlyDevanagari(tip))) {
    return {
      valid: false,
      minCount,
      reason: "One or more hindi chef_tips are not written in Devanagari Hindi",
    };
  }

  return { valid: true };
}

async function fetchGroqCompletion(params: {
  apiKey: string;
  model: string;
  messages: Array<{ role: "system" | "user" | "assistant"; content: string }>;
  includeUserAgent: boolean;
  signal?: AbortSignal;
}): Promise<string> {
  const { apiKey, model, messages, includeUserAgent, signal } = params;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Authorization: `Bearer ${apiKey}`,
  };
  if (includeUserAgent) {
    headers["User-Agent"] = "AndaazSE/1.0";
  }

  const response = await fetch(GROQ_CHAT_COMPLETIONS_URL, {
    method: "POST",
    headers,
    signal,
    body: JSON.stringify({
      model,
      temperature: GROQ_TEMPERATURE,
      max_tokens: GROQ_MAX_TOKENS,
      response_format: { type: "json_object" },
      messages,
    }),
  });

  if (!response.ok) {
    const errorText = await response.text().catch(() => "");
    throw new Error(
      `Groq ${model} returned ${response.status}${errorText ? `: ${errorText.slice(0, 160)}` : ""}`
    );
  }

  const data = (await response.json()) as {
    choices?: Array<{ message?: { content?: string } }>;
  };
  const content = data?.choices?.[0]?.message?.content;
  if (!content || typeof content !== "string") {
    throw new Error(`Groq ${model} returned an empty response.`);
  }
  return content;
}

export async function callGroqRefinement(params: {
  apiKey: string;
  input: RefineInputPayload;
  preferredModel?: string | null;
  includeUserAgent?: boolean;
  signal?: AbortSignal;
}): Promise<{ recipe: RefinedRecipe; model: string }> {
  const { apiKey, input, preferredModel, includeUserAgent = false, signal } = params;
  const models = getModelFallbackOrder(preferredModel);
  const userMessage = JSON.stringify(input);
  let lastError: Error | null = null;

  for (const model of models) {
    try {
      const baseMessages: Array<{
        role: "system" | "user" | "assistant";
        content: string;
      }> = [
        { role: "system", content: GROQ_SYSTEM_PROMPT },
        { role: "user", content: userMessage },
      ];

      const firstContent = await fetchGroqCompletion({
        apiKey,
        model,
        messages: baseMessages,
        includeUserAgent,
        signal,
      });

      const firstRecipe = normalizeRefinedRecipe(
        extractJsonObject(firstContent),
        input
      );
      const firstCheck = validateRefinedRecipeCompleteness(firstRecipe, input);

      if (firstCheck.valid) {
        return { recipe: firstRecipe, model };
      }

      // One stricter retry on the same model before falling back to the next model
      const retryReminder = `Your previous response only returned ${firstCheck.minCount} step(s) (${firstCheck.reason}). Return ALL distinct detailed cooking steps (prep to garnish) in chronological order for all 3 languages with exact matching step counts and timestamps. Keep "english" 100% pure English with zero Hindi/Hinglish words, "hinglish" 100% Roman Latin script, and "hindi" 100% Devanagari.`;

      const retryContent = await fetchGroqCompletion({
        apiKey,
        model,
        messages: [
          ...baseMessages,
          { role: "assistant", content: firstContent },
          { role: "user", content: retryReminder },
        ],
        includeUserAgent,
        signal,
      });

      const retryRecipe = normalizeRefinedRecipe(
        extractJsonObject(retryContent),
        input
      );
      const retryCheck = validateRefinedRecipeCompleteness(retryRecipe, input);

      if (retryCheck.valid) {
        return { recipe: retryRecipe, model };
      }

      lastError = new Error(
        `Groq ${model} returned incomplete output after retry: ${retryCheck.reason}`
      );
    } catch (err) {
      if (signal?.aborted) {
        throw err;
      }
      lastError = err instanceof Error ? err : new Error(String(err));
      if (lastError.message.includes("returned 401")) {
        throw lastError;
      }
    }
  }

  throw lastError ?? new Error("All Groq models failed to refine the recipe.");
}
