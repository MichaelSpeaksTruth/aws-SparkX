import {
  formatNumber,
  formatUnresolvedLabel,
  getStepText,
  scaleValue,
} from "@/lib/format";
import type {
  LanguageMode,
  RecipeIngredient,
  RecipeResponse,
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
