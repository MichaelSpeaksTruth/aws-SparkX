import type {
  FilledItem,
  LanguageMode,
  RecipeIngredient,
  RecipeResponse,
  RecipeStep,
  ServingMultiplier,
} from "@/types/recipe";

export function formatNumber(value: number): string {
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

export function scaleValue(value: number, multiplier: ServingMultiplier): number {
  return Math.round(value * multiplier * 10) / 10;
}

export function formatWeight(value: number, unit: string): string {
  if (unit === "g" && value >= 1000) {
    const kg = Math.round((value / 1000) * 100) / 100;
    return `${kg} kg`;
  }
  return `${formatNumber(value)} ${unit}`;
}

export function formatRange(
  item: Pick<RecipeIngredient | FilledItem, "low_g" | "best_g" | "high_g" | "unit" | "is_fixed">,
  multiplier: ServingMultiplier
): string {
  const low = scaleValue(item.low_g, multiplier);
  const high = scaleValue(item.high_g, multiplier);
  if (item.is_fixed || low === high) {
    return `${formatNumber(low)} ${item.unit}`;
  }
  return `${formatNumber(low)}–${formatNumber(high)} ${item.unit}`;
}

export function formatBest(
  item: Pick<RecipeIngredient | FilledItem, "best_g" | "unit" | "is_fixed">,
  multiplier: ServingMultiplier
): string {
  const best = scaleValue(item.best_g, multiplier);
  if (item.is_fixed) {
    return `${formatNumber(best)} ${item.unit} fixed`;
  }
  return `${formatNumber(best)} ${item.unit}`;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatPercent(confidence: number): string {
  return `${Math.round(confidence * 100)}%`;
}

export function getOverallConfidence(recipe: RecipeResponse): number {
  if (!recipe.ingredients.length) return 0;
  const sum = recipe.ingredients.reduce((acc, item) => acc + item.confidence, 0);
  return sum / recipe.ingredients.length;
}

export function getStepText(step: RecipeStep, language: LanguageMode): string {
  if (language === "english") return step.text_english;
  if (language === "hindi") return step.text_hindi;
  return step.text_hinglish;
}

export function getScaledRecipeJson(
  recipe: RecipeResponse,
  multiplier: ServingMultiplier
): RecipeResponse & { serving_multiplier: ServingMultiplier } {
  return {
    ...recipe,
    serving_multiplier: multiplier,
    anchor: {
      ...recipe.anchor,
      weight_g: scaleValue(recipe.anchor.weight_g, multiplier),
    },
    ingredients: recipe.ingredients.map((item) => ({
      ...item,
      low_g: scaleValue(item.low_g, multiplier),
      best_g: scaleValue(item.best_g, multiplier),
      high_g: scaleValue(item.high_g, multiplier),
    })),
    steps: recipe.steps.map((step) => ({
      ...step,
      filled_items: step.filled_items.map((fi) => ({
        ...fi,
        low_g: scaleValue(fi.low_g, multiplier),
        best_g: scaleValue(fi.best_g, multiplier),
        high_g: scaleValue(fi.high_g, multiplier),
      })),
    })),
  };
}

export function getProvenanceLabel(
  item: Pick<FilledItem, "stat_method" | "sample_size" | "is_fixed" | "stats_low_g" | "stats_high_g" | "unit">,
  multiplier: ServingMultiplier
): string | null {
  if (item.is_fixed && item.stats_low_g != null && item.stats_high_g != null) {
    const lo = formatNumber(scaleValue(item.stats_low_g, multiplier));
    const hi = formatNumber(scaleValue(item.stats_high_g, multiplier));
    const nPart = item.sample_size ? `, n=${item.sample_size} recipes` : "";
    return `fixed (stats: ${lo}–${hi} ${item.unit}${nPart})`;
  }
  const parts: string[] = [];
  if (item.stat_method) parts.push(item.stat_method);
  if (item.sample_size) parts.push(`n=${item.sample_size} recipes`);
  return parts.length ? parts.join(", ") : null;
}

const MIME_BY_EXT: Record<string, string> = {
  ".mp4": "video/mp4",
  ".mov": "video/quicktime",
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

export const ACCEPTED_EXTENSIONS = [".mp4", ".mov", ".webm", ".mp3", ".wav", ".m4a"];

export function isAcceptedMediaFile(file: File): boolean {
  const name = file.name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext));
}
