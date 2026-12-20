import {
  formatNumber,
  formatTimestampSec,
  formatUnresolvedLabel,
  getStepText,
  scaleValue,
} from "@/lib/format";
import type {
  LanguageMode,
  LocalizedText,
  RecipeIngredient,
  RecipeResponse,
  RefinedIngredient,
  RefinedRecipe,
  ServingMultiplier,
} from "@/types/recipe";

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function cleanText(value: string | null | undefined): string {
  return typeof value === "string" ? value.trim() : "";
}

function roundSum(value: number): number {
  return Math.round(value * 100) / 100;
}

export interface AggregatedIngredient extends RecipeIngredient {
  occurrences: number;
  distinct_phrases: string[];
}

function extractItemNumber(
  item: Record<string, unknown>,
  flatKey: "low_g" | "best_g" | "high_g",
  gramsKey: "low" | "mid" | "high"
): number | null {
  const flat = item[flatKey];
  if (isFiniteNumber(flat)) return flat;
  const grams = isRecord(item.grams) ? item.grams : null;
  if (grams && isFiniteNumber(grams[gramsKey])) return grams[gramsKey];
  return null;
}

function buildGroupedIngredients(
  ingredients: RecipeIngredient[]
): Map<string, AggregatedIngredient> {
  interface Bucket {
    name: string;
    occurrences: number;
    lowSum: number;
    bestSum: number;
    highSum: number;
    hasLow: boolean;
    hasBest: boolean;
    hasHigh: boolean;
    resolvedCount: number;
    flagForReview: boolean;
    maxResolvedConfidence: number | null;
    phrases: string[];
    seenPhrases: Set<string>;
    unit: string | null;
    firstItem: RecipeIngredient;
  }

  const buckets = new Map<string, Bucket>();

  for (const item of ingredients) {
    if (!item || typeof item !== "object") continue;
    const rawName = cleanText(item.name) || cleanText(item.display) || "";
    if (!rawName) continue;
    const key = rawName.toLowerCase();

    let bucket = buckets.get(key);
    if (!bucket) {
      bucket = {
        name: rawName,
        occurrences: 0,
        lowSum: 0,
        bestSum: 0,
        highSum: 0,
        hasLow: false,
        hasBest: false,
        hasHigh: false,
        resolvedCount: 0,
        flagForReview: false,
        maxResolvedConfidence: null,
        phrases: [],
        seenPhrases: new Set<string>(),
        unit: null,
        firstItem: item,
      };
      buckets.set(key, bucket);
    }

    bucket.occurrences += 1;

    const record = item as unknown as Record<string, unknown>;
    const low = extractItemNumber(record, "low_g", "low");
    const best = extractItemNumber(record, "best_g", "mid");
    const high = extractItemNumber(record, "high_g", "high");
    const isResolved = low !== null || best !== null || high !== null;

    if (low !== null) {
      bucket.lowSum += low;
      bucket.hasLow = true;
    }
    if (best !== null) {
      bucket.bestSum += best;
      bucket.hasBest = true;
    }
    if (high !== null) {
      bucket.highSum += high;
      bucket.hasHigh = true;
    }
    if (isResolved) {
      bucket.resolvedCount += 1;
      if (isFiniteNumber(item.confidence)) {
        bucket.maxResolvedConfidence =
          bucket.maxResolvedConfidence === null
            ? item.confidence
            : Math.max(bucket.maxResolvedConfidence, item.confidence);
      }
    }

    if (item.flag_for_review || item.flag_for_user) {
      bucket.flagForReview = true;
    }

    const phrase = cleanText(item.original_phrase) || cleanText(item.cook_said);
    if (phrase) {
      const phraseKey = phrase.toLowerCase();
      if (!bucket.seenPhrases.has(phraseKey)) {
        bucket.seenPhrases.add(phraseKey);
        bucket.phrases.push(phrase);
      }
    }

    const unit = cleanText(item.unit);
    if (unit && !bucket.unit) {
      bucket.unit = unit;
    }
  }

  const result = new Map<string, AggregatedIngredient>();
  for (const [key, bucket] of buckets) {
    const isSingle = bucket.occurrences === 1;
    const baseMeta: Partial<RecipeIngredient> = isSingle
      ? {
          is_fixed: bucket.firstItem.is_fixed,
          stat_method: bucket.firstItem.stat_method,
          sample_size: bucket.firstItem.sample_size,
          stats_low_g: bucket.firstItem.stats_low_g,
          stats_high_g: bucket.firstItem.stats_high_g,
          review_note: bucket.firstItem.review_note,
        }
      : {
          is_fixed: false,
        };

    result.set(key, {
      ...baseMeta,
      name: bucket.name,
      original_phrase: bucket.phrases.join(", "),
      distinct_phrases: bucket.phrases,
      low_g: bucket.hasLow ? roundSum(bucket.lowSum) : null,
      best_g: bucket.hasBest ? roundSum(bucket.bestSum) : null,
      high_g: bucket.hasHigh ? roundSum(bucket.highSum) : null,
      unit: bucket.unit ?? "g",
      confidence:
        bucket.resolvedCount > 0 ? bucket.maxResolvedConfidence : null,
      flag_for_review: bucket.flagForReview,
      occurrences: bucket.occurrences,
    });
  }

  return result;
}

export function aggregateIngredients(
  recipe: RecipeResponse | null | undefined
): AggregatedIngredient[] {
  if (!recipe || typeof recipe !== "object") return [];
  const rawIngredients = Array.isArray(recipe.ingredients)
    ? recipe.ingredients
    : [];
  const grouped = buildGroupedIngredients(rawIngredients);

  const rawTotals = (recipe as RecipeResponse & { ingredient_totals?: unknown })
    .ingredient_totals;

  if (Array.isArray(rawTotals) && rawTotals.length > 0) {
    const validTotals = rawTotals.filter((entry): entry is Record<string, unknown> => {
      if (!isRecord(entry)) return false;
      const name = cleanText(
        typeof entry.name === "string" ? entry.name : null
      );
      return name.length > 0;
    });

    const hasValidNumericEntry = validTotals.some((entry) => {
      const low = extractItemNumber(entry, "low_g", "low");
      const best = extractItemNumber(entry, "best_g", "mid");
      const high = extractItemNumber(entry, "high_g", "high");
      return low !== null || best !== null || high !== null;
    });

    if (hasValidNumericEntry) {
      const seenKeys = new Set<string>();
      const aggregated: AggregatedIngredient[] = [];

      for (const entry of validTotals) {
        const rawName = cleanText(entry.name as string);
        const key = rawName.toLowerCase();
        if (seenKeys.has(key)) continue;
        seenKeys.add(key);

        const match = grouped.get(key);
        const low = extractItemNumber(entry, "low_g", "low");
        const best = extractItemNumber(entry, "best_g", "mid");
        const high = extractItemNumber(entry, "high_g", "high");
        const hasTotalNumeric = low !== null || best !== null || high !== null;
        const totalOccurrences = isFiniteNumber(entry.occurrences) && entry.occurrences > 0
          ? Math.round(entry.occurrences)
          : 0;
        const occurrences = Math.max(totalOccurrences, match?.occurrences ?? 1);
        const isSingle = occurrences === 1;

        aggregated.push({
          ...(isSingle && match
            ? {
                is_fixed: match.is_fixed,
                stat_method: match.stat_method,
                sample_size: match.sample_size,
                stats_low_g: match.stats_low_g,
                stats_high_g: match.stats_high_g,
                review_note: match.review_note,
              }
            : { is_fixed: false }),
          name: match?.name ?? rawName,
          original_phrase: match?.original_phrase ?? "",
          distinct_phrases: match?.distinct_phrases ?? [],
          low_g: hasTotalNumeric ? (low !== null ? roundSum(low) : null) : null,
          best_g: hasTotalNumeric ? (best !== null ? roundSum(best) : null) : null,
          high_g: hasTotalNumeric ? (high !== null ? roundSum(high) : null) : null,
          unit:
            (typeof entry.unit === "string" && entry.unit.trim()
              ? entry.unit.trim()
              : null) ??
            match?.unit ??
            "g",
          confidence: hasTotalNumeric
            ? isFiniteNumber(entry.confidence)
              ? entry.confidence
              : (match?.confidence ?? null)
            : null,
          flag_for_review: Boolean(
            entry.flag_for_review ||
              entry.flag_for_user ||
              match?.flag_for_review
          ),
          occurrences,
        });
      }

      for (const [key, item] of grouped) {
        if (!seenKeys.has(key)) {
          aggregated.push(item);
        }
      }

      return aggregated;
    }
  }

  return Array.from(grouped.values());
}

export function formatScaledRangeSafe(
  item:
    | (Pick<RecipeIngredient, "low_g" | "best_g" | "high_g" | "unit" | "is_fixed"> & {
        name?: string | null;
      })
    | null
    | undefined,
  multiplier: ServingMultiplier
): string {
  const unit = cleanText(item?.unit) || "g";
  const hasLow = isFiniteNumber(item?.low_g);
  const hasHigh = isFiniteNumber(item?.high_g);
  const hasBest = isFiniteNumber(item?.best_g);

  if (item?.is_fixed && hasBest) {
    return `${formatNumber(scaleValue(item.best_g as number, multiplier))} ${unit}`;
  }
  if (hasLow && hasHigh) {
    const low = scaleValue(item.low_g as number, multiplier);
    const high = scaleValue(item.high_g as number, multiplier);
    if (low === high) {
      return `${formatNumber(low)} ${unit}`;
    }
    return `${formatNumber(low)}–${formatNumber(high)} ${unit}`;
  }
  if (hasBest) {
    return `${formatNumber(scaleValue(item.best_g as number, multiplier))} ${unit}`;
  }
  if (hasLow) {
    return `${formatNumber(scaleValue(item.low_g as number, multiplier))} ${unit}`;
  }
  if (hasHigh) {
    return `${formatNumber(scaleValue(item.high_g as number, multiplier))} ${unit}`;
  }
  return formatUnresolvedLabel(item?.name);
}

export function formatLanguageLabel(language: LanguageMode): string {
  if (language === "english") return "English";
  if (language === "hindi") return "Hindi";
  return "Hinglish";
}

export function buildRecipeSlug(dish: string | null | undefined): string {
  const cleaned = cleanText(dish)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return cleaned || "recipe";
}

export function buildPrintCardTitle(
  dish: string | null | undefined,
  multiplier: ServingMultiplier
): string {
  return `${buildRecipeSlug(dish)}-${multiplier}x-recipe-card`;
}

export function formatShoppingListText(
  recipe: RecipeResponse,
  multiplier: ServingMultiplier,
  language: LanguageMode
): string {
  const title = cleanText(recipe.dish) || "Recipe";
  const lines: string[] = [
    `${title} (${multiplier}x)`,
    "---------------------------",
    "INGREDIENTS",
  ];

  const ingredients = aggregateIngredients(recipe);
  for (const item of ingredients) {
    const name = cleanText(item.name);
    if (!name) continue;
    const rangeText = formatScaledRangeSafe(item, multiplier);
    const phrase = cleanText(item.original_phrase);
    const phraseMatchesName =
      phrase.length > 0 && phrase.toLowerCase() === name.toLowerCase();
    const countBadge = item.occurrences > 1 ? ` (x${item.occurrences})` : "";
    const note =
      phrase.length > 0 && !phraseMatchesName ? ` (${phrase})` : "";
    lines.push(`- ${name}${countBadge}: ${rangeText}${note}`);
  }

  lines.push("");
  lines.push("KEY STEPS");

  const steps = Array.isArray(recipe?.steps) ? recipe.steps : [];
  steps.forEach((step, idx) => {
    if (!step || typeof step !== "object") return;
    const text = cleanText(getStepText(step, language));
    if (!text) return;
    const num = isFiniteNumber(step.step_number) ? step.step_number : idx + 1;
    lines.push(`${num}. ${text}`);
  });

  lines.push("");
  lines.push("Generated via Pinch to Gram");

  return lines.join("\n");
}

export function buildWhatsAppShareUrl(formattedText: string): string {
  return `https://wa.me/?text=${encodeURIComponent(formattedText)}`;
}

/* ── Refined Recipe Scaling & Export Helpers ── */

export const MIN_SCALE_FACTOR = 0.1;
export const MAX_SCALE_FACTOR = 20;

export function clampScaleFactor(value: number): number {
  if (!Number.isFinite(value) || value <= 0) return 1;
  return Math.min(MAX_SCALE_FACTOR, Math.max(MIN_SCALE_FACTOR, value));
}

export function formatScaleFactorLabel(scale: number): string {
  const safe = clampScaleFactor(scale);
  const rounded = Math.round(safe * 100) / 100;
  return `${Number.isInteger(rounded) ? rounded : rounded}x`;
}

export function getIngredientBaseGrams(
  ingredient: Pick<RefinedIngredient, "grams"> | null | undefined
): number | null {
  const grams = ingredient?.grams;
  if (!grams) return null;
  if (isFiniteNumber(grams.mid) && grams.mid > 0) return grams.mid;
  if (isFiniteNumber(grams.low) && isFiniteNumber(grams.high)) {
    const avg = (grams.low + grams.high) / 2;
    return avg > 0 ? avg : null;
  }
  if (isFiniteNumber(grams.low) && grams.low > 0) return grams.low;
  if (isFiniteNumber(grams.high) && grams.high > 0) return grams.high;
  return null;
}

export function getSmartGramStep(baseGrams: number): number {
  if (baseGrams >= 500) return 50;
  if (baseGrams >= 100) return 25;
  if (baseGrams >= 30) return 10;
  if (baseGrams >= 10) return 5;
  return 1;
}

function normalizeMatchToken(value: string | null | undefined): string {
  return cleanText(value)
    .toLowerCase()
    .replace(/\([^)]*\)/g, "")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * Dynamically detects the primary anchor ingredients for scaling with zero
 * hardcoding. Prefers rawRecipe.anchor.ingredient when present, then fills with
 * the heaviest non-optional gram-measured ingredients.
 */
export function getAnchorIngredients(
  recipe: RefinedRecipe,
  rawRecipe?: RecipeResponse | null,
  maxCount = 3
): RefinedIngredient[] {
  const ingredients = Array.isArray(recipe?.ingredients)
    ? recipe.ingredients
    : [];
  const measurable = ingredients
    .map((item) => ({ item, base: getIngredientBaseGrams(item) }))
    .filter(
      (entry): entry is { item: RefinedIngredient; base: number } =>
        entry.base !== null && entry.base > 0
    );

  if (!measurable.length) return [];

  const chosen: RefinedIngredient[] = [];
  const usedIds = new Set<string>();

  const rawAnchorToken = normalizeMatchToken(rawRecipe?.anchor?.ingredient);
  if (rawAnchorToken) {
    const match = measurable.find(({ item }) => {
      const candidates = [
        normalizeMatchToken(item.name.hinglish),
        normalizeMatchToken(item.name.english),
        normalizeMatchToken(item.name.hindi),
      ].filter(Boolean);
      return candidates.some(
        (c) => c === rawAnchorToken || c.includes(rawAnchorToken) || rawAnchorToken.includes(c)
      );
    });
    if (match) {
      chosen.push(match.item);
      usedIds.add(match.item.id);
    }
  }

  const remaining = measurable
    .filter(({ item }) => !usedIds.has(item.id))
    .sort((a, b) => {
      if (a.item.is_optional !== b.item.is_optional) {
        return a.item.is_optional ? 1 : -1;
      }
      return b.base - a.base;
    });

  for (const entry of remaining) {
    if (chosen.length >= maxCount) break;
    chosen.push(entry.item);
    usedIds.add(entry.item.id);
  }

  return chosen;
}

const STEP_MASS_RANGE_RE =
  /(\d+(?:\.\d+)?)(\s*[–-]\s*)(\d+(?:\.\d+)?)(\s*)(kg|kgs|किलोग्राम|किलो|grams|gram|gms|gm|g|ml|मिली)(?=$|[\s,.;:)!।])/gi;
const STEP_MASS_SINGLE_RE =
  /(\d+(?:\.\d+)?)(\s*)(kg|kgs|किलोग्राम|किलो|grams|gram|gms|gm|g|ml|मिली)(?=$|[\s,.;:)!।])/gi;

function formatScaledUnitNumber(value: number, unit: string): string {
  const lower = unit.toLowerCase();
  const isKg = lower === "kg" || lower === "kgs" || lower === "किलो" || lower === "किलोग्राम";
  if (isKg) {
    const rounded = Math.round(value * 100) / 100;
    return Number.isInteger(rounded) ? String(rounded) : String(rounded);
  }
  return formatRefinedGramNumber(scaleRefinedGrams(value, 1));
}

/**
 * Scales explicit mass/volume measurements inside step prose (e.g. "500 g",
 * "1 kg", "100–150 g", "1000 ग्राम") without touching minutes, temperatures,
 * or step counts.
 */
export function scaleStepMassQuantities(text: string, scale: number): string {
  const safeScale = clampScaleFactor(scale);
  if (!text || Math.abs(safeScale - 1) < 0.001) return text;

  const placeholders: string[] = [];
  const withRanges = text.replace(
    STEP_MASS_RANGE_RE,
    (_full, aStr: string, dash: string, bStr: string, space: string, unit: string) => {
      const a = Number(aStr);
      const b = Number(bStr);
      if (!Number.isFinite(a) || !Number.isFinite(b)) return _full;
      const out = `${formatScaledUnitNumber(a * safeScale, unit)}${dash}${formatScaledUnitNumber(b * safeScale, unit)}${space}${unit}`;
      const token = `__MASS_RANGE_${placeholders.length}__`;
      placeholders.push(out);
      return token;
    }
  );

  const withSingles = withRanges.replace(
    STEP_MASS_SINGLE_RE,
    (_full, nStr: string, space: string, unit: string) => {
      const n = Number(nStr);
      if (!Number.isFinite(n)) return _full;
      return `${formatScaledUnitNumber(n * safeScale, unit)}${space}${unit}`;
    }
  );

  return withSingles.replace(/__MASS_RANGE_(\d+)__/g, (_m, idxStr: string) => {
    return placeholders[Number(idxStr)] ?? _m;
  });
}

export function getLocalizedValue(
  localized: LocalizedText | null | undefined,
  language: LanguageMode
): string {
  if (!localized || typeof localized !== "object") return "";
  const hinglish = cleanText(localized.hinglish);
  const english = cleanText(localized.english);
  const hindi = cleanText(localized.hindi);
  if (language === "english") return english || hinglish || hindi;
  if (language === "hindi") return hindi || hinglish || english;
  return hinglish || english || hindi;
}

export function scaleRefinedGrams(
  value: number,
  multiplier: number
): number {
  const safe = clampScaleFactor(multiplier);
  const scaled = value * safe;
  return scaled >= 10
    ? Math.round(scaled)
    : Math.round(scaled * 10) / 10;
}

export function formatRefinedGramNumber(value: number): string {
  if (value >= 10) return String(Math.round(value));
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

export function formatRefinedIngredientQuantity(
  ingredient: Pick<RefinedIngredient, "grams" | "display_unit">,
  multiplier: number
): string {
  const grams = ingredient?.grams;
  const hasLow = isFiniteNumber(grams?.low);
  const hasMid = isFiniteNumber(grams?.mid);
  const hasHigh = isFiniteNumber(grams?.high);

  if (hasLow && hasHigh) {
    const low = scaleRefinedGrams(grams.low as number, multiplier);
    const high = scaleRefinedGrams(grams.high as number, multiplier);
    if (low === high) {
      return `${formatRefinedGramNumber(low)} g`;
    }
    return `${formatRefinedGramNumber(low)}–${formatRefinedGramNumber(high)} g`;
  }
  if (hasMid) {
    const mid = scaleRefinedGrams(grams.mid as number, multiplier);
    return `${formatRefinedGramNumber(mid)} g`;
  }
  if (hasLow) {
    const low = scaleRefinedGrams(grams.low as number, multiplier);
    return `${formatRefinedGramNumber(low)} g`;
  }
  if (hasHigh) {
    const high = scaleRefinedGrams(grams.high as number, multiplier);
    return `${formatRefinedGramNumber(high)} g`;
  }
  return cleanText(ingredient?.display_unit) || "To taste";
}

export function formatScaledServings(
  servingsBase: number | null | undefined,
  multiplier: number
): string | null {
  if (!isFiniteNumber(servingsBase) || servingsBase <= 0) return null;
  const scaled = Math.round(servingsBase * clampScaleFactor(multiplier) * 10) / 10;
  return Number.isInteger(scaled) ? String(scaled) : scaled.toFixed(1);
}

export function getScaledRefinedRecipeJson(
  recipe: RefinedRecipe,
  multiplier: number
): RefinedRecipe & { serving_multiplier: number } {
  const safeScale = clampScaleFactor(multiplier);
  const scaleOpt = (n: number | null | undefined): number | null =>
    isFiniteNumber(n) ? scaleRefinedGrams(n, safeScale) : null;

  const scaleSteps = (steps: RefinedRecipe["steps_by_language"]["hinglish"]) =>
    steps.map((step) => ({
      ...step,
      text: scaleStepMassQuantities(step.text, safeScale),
    }));

  return {
    ...recipe,
    serving_multiplier: Math.round(safeScale * 100) / 100,
    servings_base: isFiniteNumber(recipe.servings_base)
      ? Math.round(recipe.servings_base * safeScale * 10) / 10
      : null,
    ingredients: recipe.ingredients.map((item) => ({
      ...item,
      grams: {
        low: scaleOpt(item.grams?.low),
        mid: scaleOpt(item.grams?.mid),
        high: scaleOpt(item.grams?.high),
      },
      display_unit: formatRefinedIngredientQuantity(item, safeScale),
    })),
    steps_by_language: {
      hinglish: scaleSteps(recipe.steps_by_language.hinglish),
      english: scaleSteps(recipe.steps_by_language.english),
      hindi: scaleSteps(recipe.steps_by_language.hindi),
    },
  };
}

export function formatRefinedIngredientsText(
  recipe: RefinedRecipe,
  multiplier: number,
  language: LanguageMode
): string {
  const safeScale = clampScaleFactor(multiplier);
  const scaleLabel = formatScaleFactorLabel(safeScale);
  const title = getLocalizedValue(recipe.title, language) || "Recipe";
  const servings = formatScaledServings(recipe.servings_base, safeScale);
  const header = servings
    ? `${title} (${scaleLabel} · Serves ${servings})`
    : `${title} (${scaleLabel})`;

  const lines: string[] = [header, "---------------------------", "INGREDIENTS"];
  for (const item of recipe.ingredients) {
    const name = getLocalizedValue(item.name, language);
    if (!name) continue;
    const qty = formatRefinedIngredientQuantity(item, safeScale);
    const optTag = item.is_optional ? " (optional)" : "";
    const note = getLocalizedValue(item.note, language);
    const notePart = note ? ` — ${note}` : "";
    lines.push(`- ${name}${optTag}: ${qty}${notePart}`);
  }
  return lines.join("\n");
}

export function formatRefinedRecipeText(
  recipe: RefinedRecipe,
  multiplier: number,
  language: LanguageMode
): string {
  const safeScale = clampScaleFactor(multiplier);
  const scaleLabel = formatScaleFactorLabel(safeScale);
  const title = getLocalizedValue(recipe.title, language) || "Recipe";
  const servings = formatScaledServings(recipe.servings_base, safeScale);
  const metaParts: string[] = [scaleLabel, formatLanguageLabel(language)];
  if (servings) metaParts.push(`Serves ${servings}`);
  if (isFiniteNumber(recipe.prep_time_min)) {
    metaParts.push(`Prep ${recipe.prep_time_min} min`);
  }
  if (isFiniteNumber(recipe.cook_time_min)) {
    metaParts.push(`Cook ${recipe.cook_time_min} min`);
  }

  const lines: string[] = [
    title,
    metaParts.join(" · "),
    "---------------------------",
    "INGREDIENTS",
  ];

  for (const item of recipe.ingredients) {
    const name = getLocalizedValue(item.name, language);
    if (!name) continue;
    const qty = formatRefinedIngredientQuantity(item, safeScale);
    const optTag = item.is_optional ? " (optional)" : "";
    const note = getLocalizedValue(item.note, language);
    const notePart = note ? ` — ${note}` : "";
    lines.push(`- ${name}${optTag}: ${qty}${notePart}`);
  }

  const steps = recipe.steps_by_language[language] ?? recipe.steps_by_language.hinglish ?? [];
  if (steps.length > 0) {
    lines.push("");
    lines.push("STEPS");
    steps.forEach((step, idx) => {
      const text = cleanText(scaleStepMassQuantities(step.text, safeScale));
      if (!text) return;
      const num = isFiniteNumber(step.order) ? step.order : idx + 1;
      const ts = isFiniteNumber(step.timestamp_sec)
        ? ` [${formatTimestampSec(step.timestamp_sec)}]`
        : "";
      lines.push(`${num}.${ts} ${text}`);
      const cue = cleanText(step.visual_cue);
      if (cue) {
        lines.push(`   Visual cue: ${cue}`);
      }
    });
  }

  const tips = recipe.chef_tips?.[language] ?? recipe.chef_tips?.hinglish ?? [];
  if (tips.length > 0) {
    lines.push("");
    lines.push("CHEF TIPS");
    for (const tip of tips) {
      const clean = cleanText(tip);
      if (clean) lines.push(`- ${clean}`);
    }
  }

  lines.push("");
  lines.push("Generated via Pinch to Gram");
  return lines.join("\n");
}
