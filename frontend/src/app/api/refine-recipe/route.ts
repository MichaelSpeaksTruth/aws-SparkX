import { NextResponse } from "next/server";
import {
  DEFAULT_GROQ_MODEL,
  callGroqRefinement,
} from "@/lib/refineRecipePrompt";
import type { RefineInputPayload } from "@/types/recipe";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function isValidPayload(body: unknown): body is RefineInputPayload {
  if (!body || typeof body !== "object" || Array.isArray(body)) return false;
  const record = body as Record<string, unknown>;
  return (
    typeof record.raw_title === "string" &&
    typeof record.raw_transcript === "string" &&
    Array.isArray(record.raw_ingredients) &&
    Array.isArray(record.raw_steps)
  );
}

export async function POST(request: Request) {
  const apiKey =
    process.env.GROQ_API_KEY?.trim() ||
    process.env.NEXT_PUBLIC_GROQ_API_KEY?.trim() ||
    "";

  if (!apiKey) {
    return NextResponse.json(
      { error: "missing_key", message: "GROQ_API_KEY is not configured." },
      { status: 503 }
    );
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "invalid_json", message: "Request body must be valid JSON." },
      { status: 400 }
    );
  }

  if (!isValidPayload(body)) {
    return NextResponse.json(
      {
        error: "invalid_payload",
        message:
          "Expected raw_title, raw_transcript, raw_ingredients[], and raw_steps[].",
      },
      { status: 400 }
    );
  }

  const preferredModel =
    process.env.GROQ_MODEL_ID?.trim() ||
    process.env.NEXT_PUBLIC_GROQ_MODEL_ID?.trim() ||
    DEFAULT_GROQ_MODEL;

  try {
    const { recipe, model } = await callGroqRefinement({
      apiKey,
      input: body,
      preferredModel,
      includeUserAgent: true,
      signal: request.signal,
    });

    return NextResponse.json(
      {
        recipe,
        model,
        refinedAt: new Date().toISOString(),
      },
      { status: 200 }
    );
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Groq refinement failed.";
    const isRateLimit = message.includes("429");
    return NextResponse.json(
      {
        error: isRateLimit ? "rate_limited" : "groq_error",
        message,
      },
      { status: isRateLimit ? 429 : 502 }
    );
  }
}
