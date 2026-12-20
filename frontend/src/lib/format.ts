import type {
  FilledItem,
  LanguageMode,
  RecipeAnchor,
  RecipeIngredient,
  RecipeResponse,
  RecipeStep,
  ServingMultiplier,
} from "@/types/recipe";

function isFiniteNum(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function formatNumber(value: number): string {
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

export function scaleValue(value: number, multiplier: ServingMultiplier): number {
  return Math.round(value * multiplier * 10) / 10;
}

function scaleNullable(
  value: number | null | undefined,
  multiplier: ServingMultiplier
): number | null {
  return isFiniteNum(value) ? scaleValue(value, multiplier) : null;
}

export function formatWeight(
  value: number | null | undefined,
  unit: string | null | undefined
): string {
  if (!isFiniteNum(value)) return "-";
  const safeUnit = unit?.trim() || "g";
  if (safeUnit === "g" && value >= 1000) {
    const kg = Math.round((value / 1000) * 100) / 100;
    return `${kg} kg`;
  }
  return `${formatNumber(value)} ${safeUnit}`;
}

const SEASONING_NAMES = new Set<string>([
  "namak",
  "salt",
  "mirch",
  "chilli",
  "chili",
  "lal_mirch",
  "kali_mirch",
  "elaichi",
  "cardamom",
  "cheeni",
  "sugar",
  "haldi",
  "turmeric",
  "jeera",
  "cumin",
  "hing",
  "ajwain",
  "masala",
  "garam_masala",
  "chat_masala",
]);

export function formatUnresolvedLabel(name?: string | null): string {
  const normalized =
    typeof name === "string"
      ? name.trim().toLowerCase().replace(/\s+/g, "_")
      : "";
  if (normalized && SEASONING_NAMES.has(normalized)) {
    return "To taste";
  }
  return "As needed (check video)";
}

export function formatRange(
  item: Pick<RecipeIngredient | FilledItem, "low_g" | "best_g" | "high_g" | "unit" | "is_fixed"> & {
    name?: string | null;
    ingredient_name?: string | null;
  },
  multiplier: ServingMultiplier
): string {
  const unit = item?.unit?.trim() || "g";
  const hasLow = isFiniteNum(item?.low_g);
  const hasHigh = isFiniteNum(item?.high_g);
  const hasBest = isFiniteNum(item?.best_g);

  if (hasLow && hasHigh) {
    const low = scaleValue(item.low_g as number, multiplier);
    const high = scaleValue(item.high_g as number, multiplier);
    if (item.is_fixed || low === high) {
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
  return formatUnresolvedLabel(item?.name ?? item?.ingredient_name);
}

export function formatBest(
  item: Pick<RecipeIngredient | FilledItem, "best_g" | "unit" | "is_fixed">,
  multiplier: ServingMultiplier
): string {
  if (!isFiniteNum(item?.best_g)) return "Unresolved";
  const unit = item?.unit?.trim() || "g";
  const best = scaleValue(item.best_g, multiplier);
  if (item.is_fixed) {
    return `${formatNumber(best)} ${unit} fixed`;
  }
  return `${formatNumber(best)} ${unit}`;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatPercent(confidence: number | null | undefined): string {
  if (!isFiniteNum(confidence)) return "N/A";
  return `${Math.round(confidence * 100)}%`;
}

export function getOverallConfidence(recipe: RecipeResponse): number {
  const valid = (Array.isArray(recipe?.ingredients) ? recipe.ingredients : [])
    .map((item) => item?.confidence)
    .filter(isFiniteNum);
  if (!valid.length) return 0;
  const sum = valid.reduce((acc, value) => acc + value, 0);
  return sum / valid.length;
}

export function formatTimestampSec(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function getStepText(step: RecipeStep, language: LanguageMode): string {
  const hinglish =
    typeof step?.text_hinglish === "string" ? step.text_hinglish.trim() : "";
  const english =
    typeof step?.text_english === "string" ? step.text_english.trim() : "";
  const hindi =
    typeof step?.text_hindi === "string" ? step.text_hindi.trim() : "";
  if (language === "english") return english || hinglish || hindi;
  if (language === "hindi") return hindi || hinglish || english;
  return hinglish || english || hindi;
}

export function getAnchorDisplay(
  anchor: RecipeAnchor | null | undefined,
  multiplier: ServingMultiplier
): { label: string; weightLabel: string; ingredient: string } | null {
  if (!anchor) return null;
  const ingredient =
    typeof anchor.ingredient === "string" ? anchor.ingredient.trim() : "";
  const hasWeight = isFiniteNum(anchor.weight_g);
  if (!hasWeight && !ingredient) return null;
  const weightLabel = hasWeight
    ? formatWeight(scaleValue(anchor.weight_g as number, multiplier), "g")
    : "";
  const label = [weightLabel, ingredient].filter(Boolean).join(" ");
  return { label, weightLabel, ingredient };
}

export function getScaledRecipeJson(
  recipe: RecipeResponse,
  multiplier: ServingMultiplier
): RecipeResponse & { serving_multiplier: ServingMultiplier } {
  const ingredients = Array.isArray(recipe?.ingredients) ? recipe.ingredients : [];
  const steps = Array.isArray(recipe?.steps) ? recipe.steps : [];
  const anchor = recipe?.anchor
    ? {
        ...recipe.anchor,
        weight_g: scaleNullable(recipe.anchor.weight_g, multiplier),
        ...(isFiniteNum(recipe.anchor.grams)
          ? { grams: scaleValue(recipe.anchor.grams, multiplier) }
          : {}),
      }
    : null;

  return {
    ...recipe,
    serving_multiplier: multiplier,
    anchor,
    ingredients: ingredients
      .filter((item): item is RecipeIngredient => Boolean(item && typeof item === "object"))
      .map((item) => ({
        ...item,
        low_g: scaleNullable(item?.low_g, multiplier),
        best_g: scaleNullable(item?.best_g, multiplier),
        high_g: scaleNullable(item?.high_g, multiplier),
        ...(item?.grams && typeof item.grams === "object"
          ? {
              grams: {
                ...item.grams,
                low: scaleNullable(item.grams.low, multiplier),
                mid: scaleNullable(item.grams.mid, multiplier),
                high: scaleNullable(item.grams.high, multiplier),
              },
            }
          : {}),
      })),
    steps: steps
      .filter((step): step is RecipeStep => Boolean(step && typeof step === "object"))
      .map((step) => ({
        ...step,
        filled_items: (Array.isArray(step?.filled_items) ? step.filled_items : [])
          .filter((fi): fi is FilledItem => Boolean(fi && typeof fi === "object"))
          .map((fi) => ({
            ...fi,
            low_g: scaleNullable(fi?.low_g, multiplier),
            best_g: scaleNullable(fi?.best_g, multiplier),
            high_g: scaleNullable(fi?.high_g, multiplier),
          })),
      })),
  };
}

export function getProvenanceLabel(
  item: Pick<FilledItem, "stat_method" | "sample_size" | "is_fixed" | "stats_low_g" | "stats_high_g" | "unit">,
  multiplier: ServingMultiplier
): string | null {
  const unit = item?.unit?.trim() || "g";
  if (item?.is_fixed && isFiniteNum(item.stats_low_g) && isFiniteNum(item.stats_high_g)) {
    const lo = formatNumber(scaleValue(item.stats_low_g, multiplier));
    const hi = formatNumber(scaleValue(item.stats_high_g, multiplier));
    const nPart = item.sample_size ? `, n=${item.sample_size} recipes` : "";
    return `fixed (stats: ${lo}–${hi} ${unit}${nPart})`;
  }
  const parts: string[] = [];
  if (item?.stat_method) parts.push(item.stat_method);
  if (item?.sample_size) parts.push(`n=${item.sample_size} recipes`);
  return parts.length ? parts.join(", ") : null;
}

const MIME_BY_EXT: Record<string, string> = {
  ".mp4": "video/mp4",
  ".webm": "video/webm",
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".m4a": "audio/mp4",
};

export function inferContentType(file: File): string {
  if (file.type) return file.type;
  const dot = file.name.lastIndexOf(".");
  if (dot >= 0) {
    const ext = file.name.slice(dot).toLowerCase();
    if (MIME_BY_EXT[ext]) return MIME_BY_EXT[ext];
  }
  return "application/octet-stream";
}

export function isVideoFile(file: File): boolean {
  const mime = inferContentType(file);
  return mime.startsWith("video/");
}

export const ACCEPTED_EXTENSIONS = [".mp4", ".webm", ".mp3", ".wav", ".m4a"];

export function isAcceptedMediaFile(file: File): boolean {
  const name = file.name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext));
}
