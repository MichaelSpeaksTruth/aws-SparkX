# Pinch to Gram Frontend

Next.js (App Router) web application for **Pinch to Gram** (browser title: `SparkX : Pinch-to-Gram`), converting spoken cooking audio/video clips into structured, timestamped recipes with normalized gram ranges, confidence scores, and visual cues.

Top-right branding displays `SparkX / Pinch to Gram` alongside a jump link to the AWS pipeline ledger.

## Stack

- Next.js 15 (App Router, `output: "standalone"` for AWS Amplify / OpenNext)
- TypeScript (strict)
- Tailwind CSS v4
- `lucide-react` icons
- Instrument Sans variable font bundled locally in `public/fonts/` (with `OFL.txt`) and loaded via `@font-face` in `src/app/globals.css`

## Environment Setup

Copy `.env.example` to `.env.local` and set your Amazon API Gateway base URL (no trailing slash):

```env
NEXT_PUBLIC_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com
```

`.env.local` is ignored by `.gitignore`. `src/lib/api.ts` reads `NEXT_PUBLIC_API_URL` (with fallback to `NEXT_PUBLIC_API_BASE_URL`).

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

For AWS Amplify Hosting (OpenNext adapter), `next.config.ts` uses `output: "standalone"` so the standalone bundle is generated at `.next/standalone/.next`. Add `NEXT_PUBLIC_API_URL` in **Amplify → App settings → Environment variables**.

## Application Flow

- **Upload & Pipeline Rail (`src/components/UploadPanel.tsx`)**:
  - Accepts `.mp4`, `.webm`, `.mp3`, `.wav`, and `.m4a` up to **25 minutes** (checked locally via media metadata before upload; longer clips are rejected inline) via drag-and-drop or keyboard/click picker with native HTML5 `<video>` / `<audio>` preview and duration readout.
  - Clicking **Process Recipe**:
    1. Calls `POST {NEXT_PUBLIC_API_URL}/upload-url` with `{ fileName, contentType }` to receive `{ jobId, uploadUrl }`.
    2. Uploads the raw media file directly to S3 with `PUT uploadUrl`.
    3. Polls `GET {NEXT_PUBLIC_API_URL}/recipe/{jobId}` every 3 seconds until status is `COMPLETED` or `FAILED`.
  - Shows a 6-stage vertical tracker (`UPLOADED`, `TRANSCRIBING`, `DETECTING`, `IMPUTING`, `SAMPLING_FRAMES`, `COMPOSING`) plus inline error handling with retry.
  - Includes **Load Demo Data** to populate the Gajar ka Halwa sample locally without calling a backend.

- **Structured Recipe Output (`src/components/RecipeOutput.tsx`)**:
  - Sticky workspace top bar (`src/components/AndaazWorkspace.tsx`) with **Hinglish | English | Hindi** toggle (sliding thumb, `ArrowLeft`/`ArrowRight` keyboard support).
  - Live serving-size multiplier (**0.5x | 1x | 1.5x | 2x**) that rescales anchor weight, inline phrase quantities, provenance stats, summary table rows, and exported JSON.
  - Expandable per-step statistical provenance (`p25`, `median`, sample size `n`, fixed pinch note) plus **Expand all stats / Collapse all stats**.
  - `Verify` badges and oxblood left border on `flag_for_review: true` items (`kaju`, `kishmish`, `n=6`).
  - Clicking any row in the ingredients summary table smoothly scrolls to its step, opens its stats, and briefly highlights the row.
  - **Copy Shopping List** copies a WhatsApp/Notes-ready plain-text recipe at the active scale (with an adjoining **WhatsApp** share link).
  - **Download Recipe Card (PDF)** prints a clean, vector 1-page recipe card via `window.print()` and `@media print` (`src/components/RecipePrintCard.tsx`), with all app chrome hidden.
  - **Raw JSON** opens a minimal modal to copy or download the scaled JSON payload.

## Data Contracts & Structure

```text
frontend/
├── public/fonts/          # Local Instrument Sans woff2, font.css, OFL.txt
├── src/
│   ├── app/
│   │   ├── globals.css    # Palette tokens, @font-face, transitions, reduced motion
│   │   ├── layout.tsx     # Root HTML metadata and body shell
│   │   └── page.tsx       # Opening, live workspace window, AWS pipeline ledger
│   ├── components/
│   │   ├── AndaazWorkspace.tsx
│   │   ├── RecipeOutput.tsx
│   │   ├── RecipePrintCard.tsx
│   │   └── UploadPanel.tsx
│   ├── data/demoRecipe.ts # 1 kg Gajar ka Halwa sample dataset & pipeline stage list
│   ├── lib/api.ts         # Presigned upload, 3s polling client, and normalizeRecipeResponse()
│   ├── lib/format.ts      # Scaling, timestamp formatting, range/provenance, and JSON export helpers
│   ├── lib/formatRecipeExport.ts # Ingredient aggregation, shopping list, WhatsApp share URL, and print card title helpers
│   └── types/recipe.ts    # TypeScript interfaces for both ComposeAgent and legacy/demo schemas
├── .env.example
├── next.config.ts         # output: "standalone" for Amplify / OpenNext
└── tsconfig.json
```

## Notes

- The built-in Gajar ka Halwa demo uses normalized 1 kg stats (`thoda sa ghee`, `doodh`, `andaaz se cheeni`, `chutki bhar elaichi`, `kaju`, `kishmish`).
- `normalizeRecipeResponse()` in `src/lib/api.ts` runs inside `fetchRecipeJob()` so the UI handles **both** the live `andaaz-compose-agent` schema and the legacy/demo schema without changing existing demo data:
  - `title` fallback: uses `raw.title` when non-empty and not `"Untitled Recipe"`, otherwise formats `raw.dish?.name` or `raw.dish_name` in Title Case (preserving string `raw.dish` values like `"Gajar ka Halwa"`, with `"Untitled Recipe"` only as the final fallback)
  - `anchor.grams` → `anchor.weight_g` (finite number or `null`)
  - `ingredients[].grams.{low,mid,high}` → `low_g`, `best_g`, `high_g`
  - `ingredients[].cook_said` → `original_phrase` and `flag_for_user` → `flag_for_review`
  - `ingredients[].name` (fallback `display`, then `"Ingredient"`) and finite `confidence` (or `null`)
  - `steps[].order` → `step_number`, `steps[].timestamp_sec` → `timestamp` (`MM:SS`), `steps[].text` → `text_hinglish`, and non-empty `visual_cue` (fallback `cue`, else `null`), `frame_url`, and `frame_s3_uri` are passed through safely
  - Null/undefined entries in `ingredients`, `steps`, and `filled_items` are filtered out; `getScaledRecipeJson()` scales both normalized keys and raw `grams` fields when present.
- `aggregateIngredients()` in `src/lib/formatRecipeExport.ts` deduplicates repeated transcript occurrences by normalized ingredient `name` across the UI summary table (`RecipeOutput.tsx`), printable PDF card (`RecipePrintCard.tsx`), and plain-text shopping list export (`formatShoppingListText()`):
  - Prefers backend `ingredient_totals` when it contains valid numeric entries, while keeping phrase/confidence/flag/unit metadata from `ingredients[]`.
  - Otherwise sums `low_g`, `best_g`, and `high_g` across resolved entries (`null` / `Unresolved` if none are resolved), keeps `flag_for_review = true` if any occurrence is flagged, takes the highest valid resolved confidence (`null` if all are unresolved), and joins unique `original_phrase` values with `", "`.
  - Displays a compact `xN` badge only when merged from more than 1 occurrence; single-occurrence metadata (`is_fixed`, `stat_method`, `sample_size`, `stats_low_g`, `stats_high_g`, `review_note`) is preserved for `DEMO_GAJAR_HALWA`.
- When switching to **English** or **Hindi** on a live recipe that only has `text_hinglish` (no `text_english` / `text_hindi`), `RecipeOutput.tsx` keeps falling back to `text_hinglish` and labels the view honestly with an `Original transcript` note (or per-step `Original` badge when only some steps lack translations). `DEMO_GAJAR_HALWA` continues to show real English and Hindi translations without fallback labels.
- Rendering and export helpers (`format.ts`, `RecipeOutput.tsx`, `RecipePrintCard.tsx`, `formatRecipeExport.ts`) gracefully handle nullable or missing backend fields (`anchor: null`, missing `steps`/`ingredients`/`filled_items`, whitespace-only `visual_cue`, or unresolved numeric weights/confidence), omitting unavailable metadata or showing `N/A` / `-` instead of throwing or displaying `NaN`. For unresolved weights (`low_g`, `best_g`, and `high_g` all `null`), `formatUnresolvedLabel()` returns `"To taste"` only for seasonings (`namak`, `salt`, `mirch`, `chilli`, `chili`, `lal_mirch`, `kali_mirch`, `elaichi`, `cardamom`, `cheeni`, `sugar`, `haldi`, `turmeric`, `jeera`, `cumin`, `hing`, `ajwain`, `masala`, `garam_masala`, `chat_masala`) and `"As needed (check video)"` for all other ingredients.
- All transitions honor `prefers-reduced-motion: reduce`.
