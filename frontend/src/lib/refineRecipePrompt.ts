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

export const GROQ_SYSTEM_PROMPT = `You are an executive Indian culinary editor turning noisy speech-to-text cooking transcripts (Whisper Hindi/Hinglish/English drift, phonetic typos like "aadha kab" -> "half cup", "dhim yaj phe" -> "low flame", "खमश" -> "chammach", "दूद" -> "doodh", "डेस्टी" -> "tasty") into a single publication-grade, accurate, multi-lingual recipe JSON.

Follow these rules strictly:
1. Hallucination & sanity repair:
   - Correct absurd ASR hallucinations using culinary common sense (e.g., if a sweet dish like Gajar ka Halwa says "add salt", drop it).
   - If an ingredient is explicitly negated (e.g., "do not add pistachios", "mat daalna"), exclude it completely from ingredients and steps.
   - Ignore non-culinary chatter, praise ("bahut tasty banega"), intros, outros, anecdotes, and channel plugs.
2. Fix over-inflated / duplicate ingredient quantities:
   - Merge repeated mentions of the same ingredient into ONE realistic addition (e.g., mentioning "doodh" 6 times while describing milk already in the pan is ONE milk entry, NOT 6x milk).
   - Output realistic, properly proportioned grams: { "low", "mid", "high" } for a standard batch based on the anchor ingredient. If an item is purely "to taste" with no meaningful gram amount, use null for low/mid/high and set a short display_unit like "to taste".
   - Provide a concise display_unit (e.g., "500 g", "75-100 g", "1/2 tsp").
3. Synthesize 6 to 10 crisp, actionable cooking steps (NO 1-to-1 transcript dump):
   - Merge related micro-actions into 6 to 10 numbered, publication-grade steps with exact quantities, flame level, and timing.
   - If the raw input is very short, produce fewer clean steps (minimum 3 when possible) rather than inventing fake filler.
4. Preserve visual cues:
   - Whenever any raw_step has a non-empty visual_cue, map it onto the corresponding synthesized step and include "source_order" (the raw step order number or array of numbers) so zero visual cues are lost.
   - Keep visual_cue concise and concrete.
5. Return ALL THREE languages in a single JSON object with strict script separation:
   - "hinglish": clean Roman script only (Latin alphabet, natural Indian kitchen Hinglish, NO Devanagari, NO full English paragraphs).
   - "english": clear, natural English only (NO Devanagari).
   - "hindi": clean Hindi in Devanagari script only (NO mixed English sentences).
6. Track what you fixed in "corrections_made": 2 to 6 short, honest bullet strings describing actual repairs made (e.g., "Merged repeated milk mentions into one realistic range", "Removed negated pistachios", "Corrected ASR phonetic typos"). Never claim a repair you did not make.

Return ONLY valid JSON matching this exact schema:
{
  "title": {
    "hinglish": "Gajar Ka Halwa",
    "english": "Gajar Ka Halwa (Carrot Halwa)",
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

  const fallbackSteps = hinglishSteps.length
    ? hinglishSteps
    : englishSteps.length
      ? englishSteps
      : hindiSteps;

  if (!fallbackSteps.length) {
    throw new Error("Refined recipe returned no cooking steps.");
  }

  const steps_by_language: Record<LanguageMode, RefinedStep[]> = {
    hinglish: attachMissingVisualCues(
      hinglishSteps.length ? hinglishSteps : fallbackSteps,
      input.raw_steps
    ),
    english: attachMissingVisualCues(
      englishSteps.length ? englishSteps : fallbackSteps,
      input.raw_steps
    ),
    hindi: attachMissingVisualCues(
      hindiSteps.length ? hindiSteps : fallbackSteps,
      input.raw_steps
    ),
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
    english: tipsEnglish.length ? tipsEnglish : tipsHinglish,
    hindi: tipsHindi.length ? tipsHindi : tipsHinglish,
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
          temperature: 0.1,
          response_format: { type: "json_object" },
          messages: [
            { role: "system", content: GROQ_SYSTEM_PROMPT },
            { role: "user", content: userMessage },
          ],
        }),
      });

      if (!response.ok) {
        const errorText = await response.text().catch(() => "");
        const err = new Error(
          `Groq ${model} returned ${response.status}${errorText ? `: ${errorText.slice(0, 160)}` : ""}`
        );
        lastError = err;
        // Abort immediately on invalid API key (401)
        if (response.status === 401) {
          throw err;
        }
        continue;
      }

      const data = (await response.json()) as {
        choices?: Array<{ message?: { content?: string } }>;
      };
      const content = data?.choices?.[0]?.message?.content;
      if (!content || typeof content !== "string") {
        lastError = new Error(`Groq ${model} returned an empty response.`);
        continue;
      }

      const parsed = extractJsonObject(content);
      const recipe = normalizeRefinedRecipe(parsed, input);
      return { recipe, model };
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
