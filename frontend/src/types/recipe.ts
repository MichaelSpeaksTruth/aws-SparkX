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
  ingredient?: string | null;
  weight_g?: number | null;
}

export interface RecipeIngredient {
  name: string;
  original_phrase?: string | null;
  low_g?: number | null;
  best_g?: number | null;
  high_g?: number | null;
  unit?: string | null;
  confidence?: number | null;
  flag_for_review?: boolean | null;
  stat_method?: string;
  sample_size?: number;
  is_fixed?: boolean;
  stats_low_g?: number;
  stats_high_g?: number;
  review_note?: string;
}

export interface FilledItem {
  phrase: string;
  low_g?: number | null;
  best_g?: number | null;
  high_g?: number | null;
  unit?: string | null;
  confidence?: number | null;
  flag_for_review?: boolean | null;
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
  timestamp?: string | null;
  text_hinglish?: string | null;
  text_english?: string | null;
  text_hindi?: string | null;
  visual_cue?: string | null;
  filled_items?: FilledItem[] | null;
}

export interface RecipeResponse {
  jobId: string;
  status: RecipeStatus;
  dish?: string | null;
  anchor?: RecipeAnchor | null;
  ingredients?: RecipeIngredient[] | null;
  steps?: RecipeStep[] | null;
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
