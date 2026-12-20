import type {
  FilledItem,
  RecipeAnchor,
  RecipeIngredient,
  RecipeResponse,
  RecipeStatus,
  RecipeStep,
  UploadUrlResponse,
} from "@/types/recipe";
import { formatTimestampSec, inferContentType } from "@/lib/format";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toFiniteNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function toTitleCase(value: string): string {
  return value
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word[0].toUpperCase() + word.slice(1).toLowerCase())
    .join(" ");
}

function resolveDishTitle(raw: Record<string, unknown>): string {
  const rawTitle = typeof raw.title === "string" ? raw.title.trim() : "";
  if (rawTitle.length > 0 && rawTitle.toLowerCase() !== "untitled recipe") {
    return rawTitle;
  }

  const dishObjName =
    isRecord(raw.dish) && typeof raw.dish.name === "string"
      ? raw.dish.name.trim()
      : "";
  if (dishObjName.length > 0) {
    return toTitleCase(dishObjName);
  }

  const dishNameField =
    typeof raw.dish_name === "string" ? raw.dish_name.trim() : "";
  if (dishNameField.length > 0) {
    return toTitleCase(dishNameField);
  }

  if (typeof raw.dish === "string" && raw.dish.trim().length > 0) {
    return raw.dish.trim();
  }

  return "Untitled Recipe";
}

function resolveTranscript(raw: Record<string, unknown>): string | null {
  const candidates = [
    raw.raw_transcript,
    raw.transcript,
    raw.full_transcript,
    raw.transcript_text,
  ];
  for (const candidate of candidates) {
    if (typeof candidate === "string" && candidate.trim().length > 0) {
      return candidate.trim();
    }
    if (
      isRecord(candidate) &&
      typeof candidate.text === "string" &&
      candidate.text.trim().length > 0
    ) {
      return candidate.text.trim();
    }
  }
  return null;
}

export function normalizeRecipeResponse(raw: unknown): RecipeResponse {
  if (!isRecord(raw)) {
    return {
      jobId: "",
      status: "FAILED",
      dish: null,
      anchor: null,
      ingredients: [],
      steps: [],
    };
  }

  let anchor: RecipeAnchor | null = null;
  if (isRecord(raw.anchor)) {
    const rawAnchor = raw.anchor;
    anchor = {
      ...(rawAnchor as RecipeAnchor),
      ingredient:
        typeof rawAnchor.ingredient === "string" ? rawAnchor.ingredient : null,
      weight_g:
        toFiniteNumber(rawAnchor.weight_g) ??
        toFiniteNumber(rawAnchor.grams) ??
        null,
    };
  }

  const ingredients: RecipeIngredient[] = Array.isArray(raw.ingredients)
    ? raw.ingredients.filter(isRecord).map((item) => {
        const grams = isRecord(item.grams) ? item.grams : null;
        const rawPhrase =
          typeof item.original_phrase === "string" &&
          item.original_phrase.trim().length > 0
            ? item.original_phrase
            : typeof item.cook_said === "string"
              ? item.cook_said
              : "";
        const rawName =
          typeof item.name === "string" && item.name.trim().length > 0
            ? item.name
            : typeof item.display === "string" && item.display.trim().length > 0
              ? item.display
              : "Ingredient";

        return {
          ...(item as unknown as RecipeIngredient),
          name: rawName,
          original_phrase: rawPhrase,
          low_g:
            toFiniteNumber(item.low_g) ?? toFiniteNumber(grams?.low) ?? null,
          best_g:
            toFiniteNumber(item.best_g) ?? toFiniteNumber(grams?.mid) ?? null,
          high_g:
            toFiniteNumber(item.high_g) ?? toFiniteNumber(grams?.high) ?? null,
          confidence: toFiniteNumber(item.confidence),
          flag_for_review: Boolean(
            item.flag_for_review ?? item.flag_for_user ?? false
          ),
        };
      })
    : [];

  const steps: RecipeStep[] = Array.isArray(raw.steps)
    ? raw.steps.filter(isRecord).map((step, index) => {
        const timestampSec = toFiniteNumber(step.timestamp_sec);
        const timestamp =
          typeof step.timestamp === "string" && step.timestamp.trim().length > 0
            ? step.timestamp
            : timestampSec !== null
              ? formatTimestampSec(timestampSec)
              : null;
        const textHinglish =
          typeof step.text_hinglish === "string" &&
          step.text_hinglish.trim().length > 0
            ? step.text_hinglish
            : typeof step.text === "string"
              ? step.text
              : "";
        const filledItems = Array.isArray(step.filled_items)
          ? (step.filled_items.filter(isRecord) as unknown as FilledItem[])
          : [];
        const visualCue =
          typeof step.visual_cue === "string" &&
          step.visual_cue.trim().length > 0
            ? step.visual_cue.trim()
            : typeof step.cue === "string" && step.cue.trim().length > 0
              ? step.cue.trim()
              : null;
        const frameUrl =
          typeof step.frame_url === "string" && step.frame_url.trim().length > 0
            ? step.frame_url.trim()
            : null;
        const frameS3Uri =
          typeof step.frame_s3_uri === "string" &&
          step.frame_s3_uri.trim().length > 0
            ? step.frame_s3_uri.trim()
            : null;

        return {
          ...(step as unknown as RecipeStep),
          step_number:
            toFiniteNumber(step.step_number) ??
            toFiniteNumber(step.order) ??
            index + 1,
          timestamp,
          text_hinglish: textHinglish,
          text_english:
            typeof step.text_english === "string" ? step.text_english : "",
          text_hindi:
            typeof step.text_hindi === "string" ? step.text_hindi : "",
          visual_cue: visualCue,
          ...(frameUrl ? { frame_url: frameUrl } : {}),
          ...(frameS3Uri ? { frame_s3_uri: frameS3Uri } : {}),
          filled_items: filledItems,
        };
      })
    : [];

  return {
    ...(raw as unknown as RecipeResponse),
    jobId: typeof raw.jobId === "string" ? raw.jobId : "",
    status: (typeof raw.status === "string"
      ? raw.status
      : "FAILED") as RecipeStatus,
    dish: resolveDishTitle(raw),
    raw_transcript: resolveTranscript(raw),
    anchor,
    ingredients,
    steps,
  };
}

const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  ""
).replace(/\/+$/, "");

export function getApiBaseUrl(): string {
  return API_BASE;
}

export function isApiConfigured(): boolean {
  return API_BASE.length > 0;
}

export async function requestUploadUrl(file: File): Promise<UploadUrlResponse> {
  if (!API_BASE) {
    throw new Error(
      "API endpoint is not configured (NEXT_PUBLIC_API_URL). Use Load Demo Data to inspect the sample Gajar ka Halwa recipe."
    );
  }

  const contentType = inferContentType(file);
  const res = await fetch(`${API_BASE}/upload-url`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      fileName: file.name,
      contentType,
    }),
  });

  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(
      `Could not request upload URL (${res.status}). ${body ? body.slice(0, 140) : "Check API Gateway logs and try again."}`
    );
  }

  const data = (await res.json()) as Partial<UploadUrlResponse> | null;
  if (!data || !data.jobId || !data.uploadUrl) {
    throw new Error("Upload URL response was missing jobId or uploadUrl.");
  }

  return { jobId: data.jobId, uploadUrl: data.uploadUrl };
}

export async function uploadFileToPresignedUrl(
  uploadUrl: string,
  file: File
): Promise<void> {
  const res = await fetch(uploadUrl, {
    method: "PUT",
    body: file,
    headers: {
      "Content-Type": file.type || inferContentType(file),
    },
  });

  if (!res.ok) {
    throw new Error(
      `Direct S3 upload failed (${res.status}). Check presigned URL expiry or bucket CORS policy.`
    );
  }
}

export async function fetchRecipeJob(jobId: string): Promise<RecipeResponse> {
  if (!API_BASE) {
    throw new Error("API endpoint is not configured (NEXT_PUBLIC_API_URL).");
  }

  const res = await fetch(`${API_BASE}/recipe/${encodeURIComponent(jobId)}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    cache: "no-store",
  });

  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(
      `Could not read job status (${res.status}). ${body ? body.slice(0, 140) : "Retry polling this job."}`
    );
  }

  const raw: unknown = await res.json();
  return normalizeRecipeResponse(raw);
}
