# Pinch to Gram Frontend

Next.js (App Router) web application for **Pinch to Gram** (browser title: `SparkX : Pinch-to-Gram`), converting spoken cooking audio/video clips into publication-grade, multi-lingual recipes with scaled gram ranges, visual cues, and chef tips.

Top-right branding displays `SparkX / Pinch to Gram` alongside a jump link to the AWS pipeline ledger.

## Stack

- Next.js 15 (App Router, `output: "standalone"` for AWS Amplify / OpenNext)
- TypeScript (strict)
- Tailwind CSS v4
- `lucide-react` icons
- Local **Instrument Sans** variable font (`public/fonts/`) + Google Fonts **Noto Sans Devanagari** for crisp Hindi rendering on screen and in PDF/print output
- **Groq refinement layer** via server API route `POST /api/refine-recipe` (with optional client-side fallback for static hosting)

## Environment Setup

Copy `.env.example` to `.env.local` and configure:

```env
# Amazon API Gateway base URL (no trailing slash)
NEXT_PUBLIC_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com

# Groq Refinement Layer (prefer server-side GROQ_API_KEY in SSR/standalone Amplify)
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL_ID=openai/gpt-oss-120b

# Optional: only needed if deploying as a static site without Next.js API routes
NEXT_PUBLIC_GROQ_API_KEY=gsk_your_key_here
NEXT_PUBLIC_GROQ_MODEL_ID=openai/gpt-oss-120b
```

`.env.local` is ignored by `.gitignore`. `src/lib/api.ts` reads `NEXT_PUBLIC_API_URL` (with fallback to `NEXT_PUBLIC_API_BASE_URL`).

- Do **not** set `NEXT_PUBLIC_GROQ_API_KEY` on SSR/standalone Amplify deployments where `/api/refine-recipe` is active — using server-side `GROQ_API_KEY` keeps the secret out of the browser bundle.
- If `GROQ_API_KEY` is omitted or Groq returns an error / 429, the UI does not crash: it shows a subtle `Using raw output` pill and renders the normalized raw backend recipe.

## Local Development

```bash
cd frontend
npm install
npm run dev
```

Useful checks:

```bash
npm run typecheck
npm run build
```

For AWS Amplify Hosting (OpenNext adapter), `next.config.ts` uses `output: "standalone"` so the standalone bundle is generated at `.next/standalone/.next`. Add `NEXT_PUBLIC_API_URL`, `GROQ_API_KEY`, and optionally `GROQ_MODEL_ID` in **Amplify → App settings → Environment variables**.

## Application Flow

- **Upload & Pipeline Rail (`src/components/UploadPanel.tsx`)**:
  - Accepts `.mp4`, `.webm`, `.mp3`, `.wav`, and `.m4a` up to **25 minutes** (checked locally via media metadata before upload; longer clips are rejected inline) via drag-and-drop or keyboard/click picker with native HTML5 `<video>` / `<audio>` preview and duration readout.
  - Clicking **Process Recipe**:
    1. Calls `POST {NEXT_PUBLIC_API_URL}/upload-url` with `{ fileName, contentType }` to receive `{ jobId, uploadUrl }`.
    2. Uploads the raw media file directly to S3 with `PUT uploadUrl`.
    3. Polls `GET {NEXT_PUBLIC_API_URL}/recipe/{jobId}` every 3 seconds until status is `COMPLETED` or `FAILED`.
  - Shows a 6-stage vertical tracker (`UPLOADED`, `TRANSCRIBING`, `DETECTING`, `IMPUTING`, `SAMPLING_FRAMES`, `COMPOSING`) plus inline error handling with retry.
  - Includes **Load Demo Data** to load the pre-structured `DEMO_REFINED_GAJAR_HALWA` sample instantaneously with zero API calls (clicking **Re-refine** runs a live Groq pass over `DEMO_GAJAR_HALWA`).

- **Groq Recipe Refinement (`src/lib/refineRecipe.ts`, `src/lib/refineRecipePrompt.ts`, `src/app/api/refine-recipe/route.ts`)**:
  - Runs **once** per completed `jobId` and caches the refined JSON in `localStorage` under `andaaz_refined_v3:${jobId}` (`version: 3`, automatically bypassing stale v1/v2 entries).
  - Keeps raw backend transcripts and noisy ingredient estimates out of the default UI. Displays a calm `Refining recipe...` state while refining, then switches to `AI refined` (or `Using raw output` on graceful fallback).
  - Uses `max_tokens: 4096`, `temperature: 0.15`, and `response_format: { type: "json_object" }` with model fallback order `openai/gpt-oss-120b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-20b` (stops immediately on HTTP `401`).
  - Repairs Whisper ASR drift/hallucinations, drops non-recipe chatter, removes negated ingredients, deduplicates repeated ingredient mentions into realistic `grams: { low, mid, high }` ranges, extracts detailed step-by-step instructions from prep to garnish (typically 8–14 steps for 3–5 min recipes), preserves all `visual_cue` values via `source_order` / timestamp matching, and returns strictly separated `hinglish`, `english`, and `hindi` arrays in one JSON call.
  - Validates completeness and language integrity (`>= 4` steps when `raw_steps.length >= 4`, exact step-count parity across all 3 languages, Devanagari script verification on all Hindi steps and chef tips via `isMostlyDevanagari()`, Hinglish leak detection in English steps, no Devanagari script leaks in `english`/`hinglish`, no silent Hinglish fallback on steps or chef tips, and localized `visual_cue` instructions) and automatically retries once with a stricter reminder before trying the next fallback model.
  - Protects against stale async responses using `AbortController` and request sequence IDs when users switch jobs, clear, or click **Re-refine**.

- **Refined Recipe Output (`src/components/RecipeOutput.tsx`, `src/components/RecipePrintCard.tsx`)**:
  - **Hinglish | English | Hindi** toggle (sliding thumb, `ArrowLeft`/`ArrowRight` keyboard support) immediately switches title, ingredient names & notes, cooking steps, visual cue labels, and chef tips with **zero extra API calls** while preserving the active custom scale.
  - **Scale (`0.5x | 1x | 1.5x | 2x`)** presets plus **Customize by anchor** (dynamically selects up to 3 primary gram-measured ingredients from the loaded recipe, preferring `rawRecipe.anchor.ingredient` — zero hardcoding). Adjusting any anchor item's grams or clicking any gram-measured row's quantity pill proportionally scales the entire recipe (ingredient ranges, servings, explicit mass quantities in step prose, exports, WhatsApp share, JSON, and PDF print card) with a 1-click **Reset**.
  - Compact collapsible **AI Refinements Applied** drawer showing `corrections_made` (clean typography, no sparkle emoji).
  - Clicking an ingredient name smoothly jumps to and highlights the matching cooking step.
  - **Copy Ingredients**, **Copy Recipe**, **WhatsApp** share link, **Re-refine** (bypasses `localStorage` cache), and **Download PDF** (vector print card via `window.print()` with `Noto Sans Devanagari` support).
  - **JSON** modal includes **Refined** and **Raw backend** tabs for inspection and download.

## Data Contracts & Structure

```text
frontend/
├── public/fonts/                 # Local Instrument Sans woff2, font.css, OFL.txt
├── src/
│   ├── app/
│   │   ├── api/refine-recipe/
│   │   │   └── route.ts          # Server POST /api/refine-recipe handler (keeps GROQ_API_KEY private)
│   │   ├── globals.css           # Palette tokens, @font-face, Devanagari & print styles, reduced motion
│   │   ├── layout.tsx            # Root metadata and Google Fonts Noto Sans Devanagari link
│   │   └── page.tsx              # Opening, live workspace window, AWS pipeline ledger
│   ├── components/
│   │   ├── AndaazWorkspace.tsx   # Job polling, refinement orchestration, caching & abort handling
│   │   ├── RecipeOutput.tsx      # Refined recipe UI, toggles, AI refinements drawer, copy/share/JSON modal
│   │   ├── RecipePrintCard.tsx   # Vector print card for PDF export (Hinglish/English/Hindi + chef tips)
│   │   └── UploadPanel.tsx       # Media picker, 25-min duration guard, presigned upload, 6-stage tracker
│   ├── data/demoRecipe.ts        # DEMO_GAJAR_HALWA raw sample & DEMO_REFINED_GAJAR_HALWA curated card
│   ├── lib/
│   │   ├── api.ts                # Presigned upload, 3s polling client, and normalizeRecipeResponse()
│   │   ├── format.ts             # Legacy/raw scaling, timestamp formatting, provenance, JSON helpers
│   │   ├── formatRecipeExport.ts # Refined scaling/rounding, servings, Copy/WhatsApp formatters, raw aggregation
│   │   ├── refineRecipe.ts       # localStorage cache, API route call, static fallback, raw-to-refined adapter
│   │   └── refineRecipePrompt.ts # Shared system prompt, payload compaction, JSON parser, visual-cue backfill
│   └── types/recipe.ts           # Raw backend and Groq-refined multi-lingual TypeScript interfaces
├── .env.example
├── next.config.ts                # output: "standalone" for Amplify / OpenNext
└── tsconfig.json
```

## Notes

- `normalizeRecipeResponse()` in `src/lib/api.ts` preserves compatibility with both the live `andaaz-compose-agent` schema and legacy/demo payloads, and captures `raw_transcript` / `transcript` / `full_transcript` when present so Groq receives the full spoken transcript.
- When `localStorage` already holds a cached refinement for `DEMO_GAJAR_HALWA.jobId` (from a prior **Re-refine** click), **Load Demo Data** reuses it; otherwise it displays `DEMO_REFINED_GAJAR_HALWA` immediately with zero network calls.
- All transitions honor `prefers-reduced-motion: reduce`.
