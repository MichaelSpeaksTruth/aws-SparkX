export type RecipeStatus =
  | "UPLOADED"
  | "TRANSCRIBING"
  | "DETECTING"
  | "IMPUTING"
  | "SAMPLING_FRAMES"
  | "COMPOSING"
  | "COMPLETED"
  | "FAILED";

export type LanguageMode = "hinglish" | "english" | "hindi";

export type ServingMultiplier = 0.5 | 1 | 1.5 | 2;

export interface RecipeAnchor {
  ingredient: string;
  weight_g: number;
}

export interface RecipeIngredient {
  name: string;
  original_phrase: string;
  low_g: number;
  best_g: number;
  high_g: number;
  unit: string;
  confidence: number;
  flag_for_review: boolean;
  stat_method?: string;
  sample_size?: number;
  is_fixed?: boolean;
  stats_low_g?: number;
  stats_high_g?: number;
  review_note?: string;
}

export interface FilledItem {
  phrase: string;
  low_g: number;
  best_g: number;
  high_g: number;
  unit: string;
  confidence: number;
  flag_for_review: boolean;
  ingredient_name?: string;
  stat_method?: string;
  sample_size?: number;
  is_fixed?: boolean;
  stats_low_g?: number;
  stats_high_g?: number;
  review_note?: string;
}

export interface RecipeStep {
  step_number: number;
  timestamp: string;
  text_hinglish: string;
  text_english: string;
  text_hindi: string;
  visual_cue: string | null;
  filled_items: FilledItem[];
}

export interface RecipeResponse {
  jobId: string;
  status: RecipeStatus;
  dish: string;
  anchor: RecipeAnchor;
  ingredients: RecipeIngredient[];
  steps: RecipeStep[];
  error?: string;
}

export interface UploadUrlResponse {
  jobId: string;
  uploadUrl: string;
}

export interface PipelineStageDef {
  id: Exclude<RecipeStatus, "COMPLETED" | "FAILED">;
  label: string;
  detail: string;
}
