import type { RecipeResponse, UploadUrlResponse } from "@/types/recipe";
import { inferContentType } from "@/lib/format";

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

  const data = (await res.json()) as Partial<UploadUrlResponse>;
  if (!data.jobId || !data.uploadUrl) {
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

  return (await res.json()) as RecipeResponse;
}
