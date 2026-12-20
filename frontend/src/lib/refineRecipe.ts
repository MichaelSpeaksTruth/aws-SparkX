import { aggregateIngredients } from "@/lib/formatRecipeExport";
import {
  DEFAULT_GROQ_MODEL,
  buildRefineInputPayload,
  callGroqRefinement,
  isMostlyDevanagari,
} from "@/lib/refineRecipePrompt";
import type {
  LanguageMode,
  RecipeResponse,
  RefinedRecipe,
  RefinedStep,
  RefinementResult,
} from "@/types/recipe";

const CACHE_PREFIX = "andaaz_refined_v3:";

interface CachedRefinement {
  version: 3;
  model: string;
  refinedAt: string;
  recipe: RefinedRecipe;
}

export function getRefinementCacheKey(jobId: string): string {
  return `${CACHE_PREFIX}${jobId}`;
}

function isValidRefinedRecipe(value: unknown): value is RefinedRecipe {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const r = value as Partial<RefinedRecipe>;
  const hinglish = r.steps_by_language?.hinglish;
  const english = r.steps_by_language?.english;
  const hindi = r.steps_by_language?.hindi;
  return Boolean(
    r.title &&
      typeof r.title === "object" &&
      Array.isArray(r.ingredients) &&
      Array.isArray(hinglish) &&
      Array.isArray(english) &&
      Array.isArray(hindi) &&
      hinglish.length > 0 &&
      english.length === hinglish.length &&
      hindi.length === hinglish.length &&
      hindi.every((s) => typeof s?.text === "string" && isMostlyDevanagari(s.text))
  );
}

export function readCachedRefinement(jobId: string): CachedRefinement | null {
  if (!jobId || typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(getRefinementCacheKey(jobId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<CachedRefinement> | null;
    if (
      parsed &&
      parsed.version === 3 &&
      isValidRefinedRecipe(parsed.recipe)
    ) {
      return {
        version: 3,
        model: typeof parsed.model === "string" ? parsed.model : DEFAULT_GROQ_MODEL,
        refinedAt: typeof parsed.refinedAt === "string" ? parsed.refinedAt : "",
        recipe: parsed.recipe,
      };
    }
    window.localStorage.removeItem(getRefinementCacheKey(jobId));
  } catch {
    // Ignore storage read errors (private browsing, blocked storage)
  }
  return null;
}

export function writeCachedRefinement(
  jobId: string,
  entry: Omit<CachedRefinement, "version">
): void {
  if (!jobId || typeof window === "undefined") return;
  try {
    const payload: CachedRefinement = { version: 3, ...entry };
    window.localStorage.setItem(
      getRefinementCacheKey(jobId),
      JSON.stringify(payload)
    );
  } catch {
    // Ignore storage quota errors
  }
}

export function clearCachedRefinement(jobId: string): void {
  if (!jobId || typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(getRefinementCacheKey(jobId));
  } catch {
    // Ignore storage errors
  }
}

function parseTimestampSec(value: string | null | undefined): number | null {
  if (typeof value !== "string") return null;
  const parts = value.trim().split(":").map((p) => Number(p));
  if (parts.some((p) => !Number.isFinite(p) || p < 0)) return null;
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return null;
}

/**
 * Converts a raw backend RecipeResponse into the RefinedRecipe shape so the UI,
 * toggles, exports, and PDF print card always share a single data contract even
 * when Groq is unconfigured or unavailable.
 */
export function buildFallbackRefinedRecipe(raw: RecipeResponse): RefinedRecipe {
  const titleText = raw.dish?.trim() || "Untitled Recipe";
  const aggregated = aggregateIngredients(raw);
  const rawSteps = Array.isArray(raw.steps) ? raw.steps : [];

  const ingredients = aggregated.map((item, idx) => {
    const name = item.name?.trim() || "Ingredient";
    const phrase = item.original_phrase?.trim() || "";
    const low =
      typeof item.low_g === "number" && Number.isFinite(item.low_g)
        ? item.low_g
        : null;
    const mid =
      typeof item.best_g === "number" && Number.isFinite(item.best_g)
        ? item.best_g
        : null;
    const high =
      typeof item.high_g === "number" && Number.isFinite(item.high_g)
        ? item.high_g
        : null;
    const noteText =
      phrase && phrase.toLowerCase() !== name.toLowerCase()
        ? `Cook said: "${phrase}"`
        : "";
    const unit = item.unit?.trim() || "g";
    const displayUnit =
      low !== null && high !== null
        ? low === high
          ? `${low} ${unit}`
          : `${low}–${high} ${unit}`
        : mid !== null
          ? `${mid} ${unit}`
          : "To taste";

    return {
      id: `raw-ing-${idx + 1}`,
      name: { hinglish: name, english: name, hindi: name },
      grams: { low, mid, high },
      display_unit: displayUnit,
      note: { hinglish: noteText, english: noteText, hindi: noteText },
      is_optional: false,
    };
  });

  const buildStepsForLang = (lang: LanguageMode): RefinedStep[] =>
    rawSteps
      .filter((s) => Boolean(s && typeof s === "object"))
      .map((step, idx) => {
        const hinglish = (step.text_hinglish || step.text || "").trim();
        const english = (step.text_english || "").trim();
        const hindi = (step.text_hindi || "").trim();
        const text =
          lang === "english"
            ? english || hinglish || hindi
            : lang === "hindi"
              ? hindi || hinglish || english
              : hinglish || english || hindi;
        return {
          order: idx + 1,
          text,
          timestamp_sec:
            typeof step.timestamp_sec === "number" &&
            Number.isFinite(step.timestamp_sec)
              ? step.timestamp_sec
              : parseTimestampSec(step.timestamp),
          visual_cue: step.visual_cue?.trim() || null,
          source_order: step.order ?? step.step_number ?? idx + 1,
        };
      })
      .filter((s) => s.text.length > 0);

  return {
    title: { hinglish: titleText, english: titleText, hindi: titleText },
    servings_base: null,
    prep_time_min: null,
    cook_time_min: null,
    ingredients,
    steps_by_language: {
      hinglish: buildStepsForLang("hinglish"),
      english: buildStepsForLang("english"),
      hindi: buildStepsForLang("hindi"),
    },
    chef_tips: {
      hinglish: [],
      english: [],
      hindi: [],
    },
    corrections_made: [],
  };
}

export async function refineRecipe(
  raw: RecipeResponse,
  options?: { forceRefresh?: boolean; signal?: AbortSignal }
): Promise<RefinementResult> {
  const forceRefresh = Boolean(options?.forceRefresh);
  const signal = options?.signal;
  const jobId = raw.jobId?.trim() || "";

  if (!forceRefresh && jobId) {
    const cached = readCachedRefinement(jobId);
    if (cached) {
      return {
        recipe: cached.recipe,
        status: "cached",
        model: cached.model,
        refinedAt: cached.refinedAt,
      };
    }
  }

  const input = buildRefineInputPayload(raw);
  let serverErrorReason: string | null = null;

  // 1. Prefer server-side Next.js API route (/api/refine-recipe) so keys stay private
  try {
    const res = await fetch("/api/refine-recipe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
      signal,
    });

    if (res.ok) {
      const data = (await res.json()) as {
        recipe?: RefinedRecipe;
        model?: string;
        refinedAt?: string;
      };
      if (data?.recipe && isValidRefinedRecipe(data.recipe)) {
        const model = data.model || DEFAULT_GROQ_MODEL;
        const refinedAt = data.refinedAt || new Date().toISOString();
        if (jobId) {
          writeCachedRefinement(jobId, { recipe: data.recipe, model, refinedAt });
        }
        return {
          recipe: data.recipe,
          status: "refined",
          model,
          refinedAt,
        };
      }
      serverErrorReason = "Unexpected response from refinement API.";
    } else {
      const errBody = (await res.json().catch(() => null)) as {
        error?: string;
        message?: string;
      } | null;

      if (errBody?.error === "missing_key") {
        serverErrorReason = "Groq API key not configured";
      } else if (res.status === 429 || errBody?.error === "rate_limited") {
        serverErrorReason = "Groq rate limit reached (429)";
      } else if (res.status === 404 || res.status === 405 || res.status === 501) {
        // Static deployment where API route does not exist — fall through to client key
        serverErrorReason = null;
      } else {
        serverErrorReason =
          errBody?.message || `Refinement API returned ${res.status}`;
      }
    }
  } catch (err) {
    if (signal?.aborted) {
      throw err;
    }
    serverErrorReason =
      err instanceof Error ? err.message : "Could not reach refinement API.";
  }

  // 2. Static-hosting fallback: call Groq directly if NEXT_PUBLIC_GROQ_API_KEY is present
  const publicKey = process.env.NEXT_PUBLIC_GROQ_API_KEY?.trim() || "";
  if (publicKey) {
    const preferredModel =
      process.env.NEXT_PUBLIC_GROQ_MODEL_ID?.trim() || DEFAULT_GROQ_MODEL;
    try {
      const { recipe, model } = await callGroqRefinement({
        apiKey: publicKey,
        input,
        preferredModel,
        includeUserAgent: false,
        signal,
      });
      const refinedAt = new Date().toISOString();
      if (jobId) {
        writeCachedRefinement(jobId, { recipe, model, refinedAt });
      }
      return {
        recipe,
        status: "refined",
        model,
        refinedAt,
      };
    } catch (err) {
      if (signal?.aborted) {
        throw err;
      }
      const msg = err instanceof Error ? err.message : "Groq request failed.";
      serverErrorReason = msg.includes("429")
        ? "Groq rate limit reached (429)"
        : msg;
    }
  }

  return {
    recipe: buildFallbackRefinedRecipe(raw),
    status: "raw_fallback",
    fallbackReason: serverErrorReason || "Groq API key not configured",
  };
}
