import {
  formatNumber,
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

function cleanText(value: string | null | undefined): string {
  return typeof value === "string" ? value.trim() : "";
}

export function formatScaledRangeSafe(
  item: Pick<RecipeIngredient, "low_g" | "best_g" | "high_g" | "unit" | "is_fixed"> | null | undefined,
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
  return "To taste";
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

  const ingredients = Array.isArray(recipe?.ingredients) ? recipe.ingredients : [];
  for (const item of ingredients) {
    if (!item || typeof item !== "object") continue;
    const name = cleanText(item.name);
    if (!name) continue;
    const rangeText = formatScaledRangeSafe(item, multiplier);
    const phrase = cleanText(item.original_phrase);
    const phraseMatchesName =
      phrase.length > 0 && phrase.toLowerCase() === name.toLowerCase();
    const note =
      phrase.length > 0 && !phraseMatchesName ? ` (${phrase})` : "";
    lines.push(`- ${name}: ${rangeText}${note}`);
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
