"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronDown,
  Clock,
  Eye,
  FileText,
  Lightbulb,
  Loader2,
  Minus,
  Plus,
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
  Users,
  X,
} from "lucide-react";
import { RecipePrintCard } from "@/components/RecipePrintCard";
import { formatTimestampSec, getScaledRecipeJson } from "@/lib/format";
import {
  buildPrintCardTitle,
  buildRecipeSlug,
  buildWhatsAppShareUrl,
  clampScaleFactor,
  formatLanguageLabel,
  formatRefinedGramNumber,
  formatRefinedIngredientQuantity,
  formatRefinedIngredientsText,
  formatRefinedRecipeText,
  formatScaleFactorLabel,
  formatScaledServings,
  getAnchorIngredients,
  getIngredientBaseGrams,
  getLocalizedValue,
  getScaledRefinedRecipeJson,
  getSmartGramStep,
  scaleRefinedGrams,
  scaleStepMassQuantities,
} from "@/lib/formatRecipeExport";
import type {
  LanguageMode,
  RecipeResponse,
  RefinedIngredient,
  RefinedRecipe,
  RefinedStep,
  RefinementStatus,
  ServingMultiplier,
} from "@/types/recipe";

interface RecipeOutputProps {
  rawRecipe: RecipeResponse | null;
  refinedRecipe: RefinedRecipe | null;
  refinementStatus: RefinementStatus;
  refinementModel?: string;
  fallbackReason?: string;
  language: LanguageMode;
  onLoadDemo: () => void;
  onRerefine: () => void;
  onClear: () => void;
  isDemoActive: boolean;
}

const PRESET_SCALES: ServingMultiplier[] = [0.5, 1, 1.5, 2];

const UI_COPY: Record<
  LanguageMode,
  {
    ingredients: string;
    ingredientCol: string;
    qtyCol: string;
    steps: string;
    tips: string;
    cue: string;
    optional: string;
    serves: string;
    prep: string;
    cook: string;
    customizeBtn: string;
    customizeHint: string;
    reset: string;
    scaleLabel: string;
    scaleFrom: (ratio: string, name: string) => string;
    scaleUpNote: (ratio: string) => string;
    scaleDownNote: (ratio: string) => string;
  }
> = {
  hinglish: {
    ingredients: "Ingredients",
    ingredientCol: "Ingredient",
    qtyCol: "Quantity",
    steps: "Steps",
    tips: "Chef tips",
    cue: "Visual cue",
    optional: "Optional",
    serves: "Serves",
    prep: "Prep",
    cook: "Cook",
    customizeBtn: "Customize by anchor",
    customizeHint:
      "Kisi bhi main ingredient ki quantity badlo — poori recipe usi ratio mein scale ho jaayegi.",
    reset: "Reset",
    scaleLabel: "Scale",
    scaleFrom: (ratio, name) => `${ratio} scaled from ${name}`,
    scaleUpNote: (ratio) =>
      `${ratio} par masale aur cheeni dheere-dheere taste ke hisaab se daalein, aur pakne mein thoda extra time dein.`,
    scaleDownNote: (ratio) =>
      `${ratio} chhota batch jaldi pakta hai — aanch thodi pehle kam kar dein.`,
  },
  english: {
    ingredients: "Ingredients",
    ingredientCol: "Ingredient",
    qtyCol: "Quantity",
    steps: "Steps",
    tips: "Chef tips",
    cue: "Visual cue",
    optional: "Optional",
    serves: "Serves",
    prep: "Prep",
    cook: "Cook",
    customizeBtn: "Customize by anchor",
    customizeHint:
      "Adjust any key ingredient below to proportionally scale the entire recipe.",
    reset: "Reset",
    scaleLabel: "Scale",
    scaleFrom: (ratio, name) => `${ratio} scaled from ${name}`,
    scaleUpNote: (ratio) =>
      `At ${ratio}, add spices and sweeteners gradually to taste and allow slightly longer cooking time.`,
    scaleDownNote: (ratio) =>
      `At ${ratio}, smaller batches cook and evaporate faster — lower the heat a little earlier.`,
  },
  hindi: {
    ingredients: "सामग्री",
    ingredientCol: "सामग्री",
    qtyCol: "मात्रा",
    steps: "विधि",
    tips: "शेफ़ टिप्स",
    cue: "दृश्य संकेत",
    optional: "वैकल्पिक",
    serves: "परोसने की संख्या",
    prep: "तैयारी",
    cook: "पकाने का समय",
    customizeBtn: "मुख्य सामग्री से बदलें",
    customizeHint:
      "किसी भी मुख्य सामग्री की मात्रा बदलें — पूरी रेसिपी उसी अनुपात में अपडेट हो जाएगी।",
    reset: "रीसेट",
    scaleLabel: "स्केल",
    scaleFrom: (ratio, name) => `${name} के आधार पर ${ratio}`,
    scaleUpNote: (ratio) =>
      `${ratio} बैच में मसाले और मीठा धीरे-धीरे स्वाद अनुसार डालें और पकाने में थोड़ा ज़्यादा समय दें।`,
    scaleDownNote: (ratio) =>
      `${ratio} छोटा बैच जल्दी पकता है — आंच थोड़ी पहले धीमी कर दें।`,
  },
};

function findStepForIngredient(
  steps: RefinedStep[],
  ingredient: RefinedIngredient,
  language: LanguageMode
): number | null {
  const candidates = [
    getLocalizedValue(ingredient.name, language),
    ingredient.name.hinglish,
    ingredient.name.english,
    ingredient.name.hindi,
  ]
    .map((s) =>
      s
        .replace(/\([^)]*\)/g, "")
        .trim()
        .toLowerCase()
    )
    .filter((s) => s.length >= 2);

  for (const step of steps) {
    const lowerText = step.text.toLowerCase();
    for (const candidate of candidates) {
      if (lowerText.includes(candidate)) return step.order;
      const tokens = candidate.split(/\s+/).filter((t) => t.length >= 4);
      if (tokens.some((tok) => lowerText.includes(tok))) {
        return step.order;
      }
    }
  }
  return null;
}

function shortAnchorName(name: string): string {
  return name.replace(/\s*\([^)]*\)\s*/g, " ").trim() || name;
}

function toNearestPresetMultiplier(scale: number): ServingMultiplier {
  if (scale <= 0.75) return 0.5;
  if (scale <= 1.25) return 1;
  if (scale <= 1.75) return 1.5;
  return 2;
}

export function RecipeOutput({
  rawRecipe,
  refinedRecipe,
  refinementStatus,
  refinementModel,
  fallbackReason,
  language,
  onLoadDemo,
  onRerefine,
  onClear,
  isDemoActive,
}: RecipeOutputProps) {
  const [scale, setScale] = useState<number>(1);
  const [scaleSourceId, setScaleSourceId] = useState<string | null>(null);
  const [customizerOpen, setCustomizerOpen] = useState(false);
  const [draftInputs, setDraftInputs] = useState<Record<string, string>>({});
  const [editingRowId, setEditingRowId] = useState<string | null>(null);
  const [rowDraftValue, setRowDraftValue] = useState("");
  const [correctionsOpen, setCorrectionsOpen] = useState(false);
  const [spotlightStep, setSpotlightStep] = useState<number | null>(null);
  const [copyIngState, setCopyIngState] = useState<"idle" | "copied" | "error">("idle");
  const [copyRecipeState, setCopyRecipeState] = useState<"idle" | "copied" | "error">("idle");
  const [jsonModalOpen, setJsonModalOpen] = useState(false);
  const [jsonTab, setJsonTab] = useState<"refined" | "raw">("refined");
  const [copyJsonState, setCopyJsonState] = useState<"idle" | "copied" | "error">("idle");

  const copyIngTimerRef = useRef<number | null>(null);
  const copyRecipeTimerRef = useRef<number | null>(null);
  const copyJsonTimerRef = useRef<number | null>(null);
  const spotlightTimerRef = useRef<number | null>(null);

  const recipeKey = rawRecipe?.jobId ?? "";

  // Reset custom scaling cleanly whenever a different recipe loads
  useEffect(() => {
    setScale(1);
    setScaleSourceId(null);
    setDraftInputs({});
    setEditingRowId(null);
    setRowDraftValue("");
    setCustomizerOpen(false);
  }, [recipeKey, refinedRecipe]);

  useEffect(() => {
    return () => {
      if (copyIngTimerRef.current) window.clearTimeout(copyIngTimerRef.current);
      if (copyRecipeTimerRef.current) window.clearTimeout(copyRecipeTimerRef.current);
      if (copyJsonTimerRef.current) window.clearTimeout(copyJsonTimerRef.current);
      if (spotlightTimerRef.current) window.clearTimeout(spotlightTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!jsonModalOpen) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setJsonModalOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [jsonModalOpen]);

  const anchorIngredients = useMemo(
    () =>
      refinedRecipe
        ? getAnchorIngredients(refinedRecipe, rawRecipe, 3)
        : [],
    [refinedRecipe, rawRecipe]
  );

  const scaleSourceIngredient = useMemo(() => {
    if (!scaleSourceId || !refinedRecipe) return null;
    return (
      refinedRecipe.ingredients.find((item) => item.id === scaleSourceId) ??
      null
    );
  }, [refinedRecipe, scaleSourceId]);

  const scaleSourceLabel = scaleSourceIngredient
    ? shortAnchorName(getLocalizedValue(scaleSourceIngredient.name, language))
    : null;

  const scaleLabel = formatScaleFactorLabel(scale);
  const isCustomScale = Math.abs(scale - 1) > 0.005;
  const activePresetIndex = PRESET_SCALES.findIndex(
    (p) => Math.abs(scale - p) < 0.005
  );

  function applyPresetScale(next: ServingMultiplier) {
    setScale(next);
    setScaleSourceId(null);
    setDraftInputs({});
    setEditingRowId(null);
  }

  function applyAnchorGrams(item: RefinedIngredient, targetGrams: number) {
    const base = getIngredientBaseGrams(item);
    if (!base || !Number.isFinite(targetGrams) || targetGrams <= 0) return;
    const nextScale = clampScaleFactor(targetGrams / base);
    setScale(nextScale);
    setScaleSourceId(Math.abs(nextScale - 1) < 0.005 ? null : item.id);
    setDraftInputs({});
  }

  function stepAnchor(item: RefinedIngredient, direction: -1 | 1) {
    const base = getIngredientBaseGrams(item);
    if (!base) return;
    const current = scaleRefinedGrams(base, scale);
    const stepSize = getSmartGramStep(base);
    const nextTarget =
      direction > 0
        ? current + stepSize
        : Math.max(Math.max(0.5, Math.round(base * 0.1 * 10) / 10), current - stepSize);
    applyAnchorGrams(item, nextTarget);
  }

  function handleResetScale() {
    setScale(1);
    setScaleSourceId(null);
    setDraftInputs({});
    setEditingRowId(null);
    setRowDraftValue("");
  }

  function commitAnchorDraft(item: RefinedIngredient) {
    const rawText = draftInputs[item.id];
    if (rawText === undefined) return;
    const parsed = Number(rawText.trim());
    if (Number.isFinite(parsed) && parsed > 0) {
      applyAnchorGrams(item, parsed);
    } else {
      setDraftInputs((prev) => {
        const next = { ...prev };
        delete next[item.id];
        return next;
      });
    }
  }

  function startRowEdit(item: RefinedIngredient) {
    const base = getIngredientBaseGrams(item);
    if (!base) return;
    const current = scaleRefinedGrams(base, scale);
    setEditingRowId(item.id);
    setRowDraftValue(formatRefinedGramNumber(current));
  }

  function commitRowEdit(item: RefinedIngredient) {
    const parsed = Number(rowDraftValue.trim());
    setEditingRowId(null);
    setRowDraftValue("");
    if (Number.isFinite(parsed) && parsed > 0) {
      applyAnchorGrams(item, parsed);
    }
  }

  function handlePresetKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const baseIdx = activePresetIndex >= 0 ? activePresetIndex : 1;
    const delta = e.key === "ArrowRight" ? 1 : -1;
    const nextIdx = (baseIdx + delta + PRESET_SCALES.length) % PRESET_SCALES.length;
    applyPresetScale(PRESET_SCALES[nextIdx]);
  }

  const ingredientsText = refinedRecipe
    ? formatRefinedIngredientsText(refinedRecipe, scale, language)
    : "";
  const fullRecipeText = refinedRecipe
    ? formatRefinedRecipeText(refinedRecipe, scale, language)
    : "";
  const whatsappUrl = fullRecipeText
    ? buildWhatsAppShareUrl(fullRecipeText)
    : "";
  const activeJsonText =
    jsonTab === "raw"
      ? rawRecipe
        ? JSON.stringify(
            getScaledRecipeJson(rawRecipe, toNearestPresetMultiplier(scale)),
            null,
            2
          )
        : ""
      : refinedRecipe
        ? JSON.stringify(getScaledRefinedRecipeJson(refinedRecipe, scale), null, 2)
        : "";

  async function copyToClipboard(
    text: string,
    setState: (s: "idle" | "copied" | "error") => void,
    timerRef: React.MutableRefObject<number | null>
  ) {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("error");
    }
    if (timerRef.current) window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => setState("idle"), 2000);
  }

  function handlePrintRecipeCard() {
    if (!refinedRecipe) return;
    const previousTitle = document.title;
    const activeTitle =
      getLocalizedValue(refinedRecipe.title, "english") ||
      getLocalizedValue(refinedRecipe.title, language);
    const slug = buildRecipeSlug(activeTitle);
    document.title = `${slug}-${scaleLabel}-recipe-card`;

    const restoreTitle = () => {
      document.title = previousTitle;
      window.removeEventListener("afterprint", restoreTitle);
    };
    window.addEventListener("afterprint", restoreTitle);

    window.print();
    window.setTimeout(restoreTitle, 1500);
  }

  function handleDownloadJson() {
    if (!activeJsonText) return;
    const slugSource = refinedRecipe
      ? getLocalizedValue(refinedRecipe.title, "english") ||
        getLocalizedValue(refinedRecipe.title, language)
      : rawRecipe?.dish || "recipe";
    const blob = new Blob([activeJsonText], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download =
      jsonTab === "refined"
        ? `${buildRecipeSlug(slugSource)}-refined-${scaleLabel}.json`
        : buildPrintCardTitle(slugSource, toNearestPresetMultiplier(scale)) + ".json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  const exportFooter = (
    <div className="print:hidden flex flex-wrap items-center justify-between gap-3 px-4 sm:px-5 py-3.5 border-t border-[#D8D3C9] bg-[#FFFFFF]">
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-[#4B4F4C]">
        <span>
          <span className="font-mono font-medium text-[#111312]">
            {scaleLabel}
          </span>{" "}
          · {formatLanguageLabel(language)}
        </span>
        {refinedRecipe && (
          <>
            <span aria-hidden="true" className="text-[#C5BEB2]">
              /
            </span>
            <button
              type="button"
              onClick={() => {
                setJsonTab("refined");
                setJsonModalOpen(true);
              }}
              className="text-[#676B66] hover:text-[#111312] underline decoration-[#C5BEB2] underline-offset-4 transition-colors cursor-pointer"
            >
              JSON
            </button>
            <span aria-hidden="true" className="text-[#C5BEB2]">
              /
            </span>
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[#676B66] hover:text-[#16382C] underline decoration-[#C5BEB2] underline-offset-4 transition-colors"
            >
              WhatsApp
            </a>
          </>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() =>
            void copyToClipboard(
              ingredientsText,
              setCopyIngState,
              copyIngTimerRef
            )
          }
          disabled={!refinedRecipe}
          className="inline-flex h-[36px] items-center justify-center rounded-[4px] border border-[#BEB7AA] bg-[#FFFFFF] px-3 text-xs font-medium text-[#111312] hover:border-[#16382C] hover:text-[#16382C] active:scale-[0.98] disabled:border-[#D8D3C9] disabled:bg-[#F3F1EC] disabled:text-[#8A8D88] disabled:cursor-not-allowed transition-all duration-150 cursor-pointer whitespace-nowrap"
        >
          {copyIngState === "copied"
            ? "Copied"
            : copyIngState === "error"
              ? "Copy failed"
              : "Copy Ingredients"}
        </button>

        <button
          type="button"
          onClick={() =>
            void copyToClipboard(
              fullRecipeText,
              setCopyRecipeState,
              copyRecipeTimerRef
            )
          }
          disabled={!refinedRecipe}
          className="inline-flex h-[36px] items-center justify-center rounded-[4px] border border-[#BEB7AA] bg-[#FFFFFF] px-3 text-xs font-medium text-[#111312] hover:border-[#16382C] hover:text-[#16382C] active:scale-[0.98] disabled:border-[#D8D3C9] disabled:bg-[#F3F1EC] disabled:text-[#8A8D88] disabled:cursor-not-allowed transition-all duration-150 cursor-pointer whitespace-nowrap"
        >
          {copyRecipeState === "copied"
            ? "Copied"
            : copyRecipeState === "error"
              ? "Copy failed"
              : "Copy Recipe"}
        </button>

        <button
          type="button"
          onClick={handlePrintRecipeCard}
          disabled={!refinedRecipe}
          className="inline-flex h-[36px] items-center justify-center rounded-[4px] bg-[#16382C] px-3.5 text-xs font-medium text-[#FFFFFF] hover:bg-[#0F281F] active:scale-[0.98] disabled:border disabled:border-[#CCC6BA] disabled:bg-[#E7E3DC] disabled:text-[#676B66] disabled:cursor-not-allowed transition-all duration-150 cursor-pointer whitespace-nowrap"
        >
          Download PDF
        </button>
      </div>
    </div>
  );

  // Empty state (no job completed or demo loaded)
  if (!rawRecipe && !refinedRecipe && refinementStatus !== "refining") {
    return (
      <div className="panel-enter flex flex-col justify-between min-h-[420px] bg-[#FFFFFF] print:hidden">
        <div className="flex-1 flex flex-col items-center justify-center p-6 sm:p-10">
          <div className="max-w-md w-full rounded-[4px] border border-[#D8D3C9] bg-[#FAF9F6] p-7 text-center space-y-4">
            <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-[4px] border border-[#D8D3C9] bg-[#FFFFFF] text-[#16382C]">
              <FileText className="h-5 w-5" strokeWidth={1.6} />
            </div>
            <div className="space-y-1.5">
              <h2 className="text-base font-medium text-[#111312]">
                Your refined recipe card will appear here
              </h2>
              <p className="text-sm text-[#4B4F4C] leading-relaxed">
                Upload a cooking audio or video clip on the left to extract measured ingredients, visual cues, and crisp steps in Hinglish, English, and Hindi.
              </p>
            </div>
            <div className="pt-1 flex justify-center">
              <button
                type="button"
                onClick={onLoadDemo}
                className="inline-flex h-[38px] items-center justify-center rounded-[4px] bg-[#16382C] px-4 text-sm font-medium text-[#FFFFFF] hover:bg-[#0F281F] active:scale-[0.99] transition-all duration-150 cursor-pointer"
              >
                Load Demo Gajar ka Halwa
              </button>
            </div>
          </div>
        </div>
        {exportFooter}
      </div>
    );
  }

  // Initial refinement loading state (never flashes raw backend dump)
  if (!refinedRecipe && refinementStatus === "refining") {
    return (
      <div className="panel-enter flex flex-col justify-between min-h-[420px] bg-[#FFFFFF] print:hidden">
        <div className="flex-1 flex flex-col items-center justify-center p-6 sm:p-10">
          <div className="max-w-md w-full rounded-[4px] border border-[#DFC99D] bg-[#FAF6EE] p-7 text-center space-y-3">
            <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-[4px] border border-[#DFC99D] bg-[#FFFFFF] text-[#9A6017]">
              <Loader2 className="h-5 w-5 animate-spin" strokeWidth={1.8} />
            </div>
            <div className="space-y-1">
              <h2 className="text-base font-medium text-[#111312]">
                Refining recipe...
              </h2>
              <p className="text-sm text-[#4B4F4C] leading-relaxed">
                Cleaning transcript drift, deduplicating quantities, preserving visual cues, and preparing Hinglish, English, and Hindi.
              </p>
            </div>
          </div>
        </div>
        {exportFooter}
      </div>
    );
  }

  if (!refinedRecipe) return null;

  const copy = UI_COPY[language];
  const title = getLocalizedValue(refinedRecipe.title, language) || "Recipe";
  const ingredients = Array.isArray(refinedRecipe.ingredients)
    ? refinedRecipe.ingredients
    : [];
  const steps =
    refinedRecipe.steps_by_language[language] ??
    refinedRecipe.steps_by_language.hinglish ??
    [];
  const tips =
    refinedRecipe.chef_tips?.[language] ??
    refinedRecipe.chef_tips?.hinglish ??
    [];
  const corrections = Array.isArray(refinedRecipe.corrections_made)
    ? refinedRecipe.corrections_made
    : [];
  const scaledServings = formatScaledServings(
    refinedRecipe.servings_base,
    scale
  );
  const settleKey = `${scaleLabel}-${language}`;
  const isRefining = refinementStatus === "refining";

  const statusPill = (() => {
    if (isRefining) {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-[2px] border border-[#DFC99D] bg-[#F8F1E3] px-1.5 py-0.5 text-[11px] font-medium text-[#7C4B10]">
          <Loader2 className="h-3 w-3 animate-spin" />
          <span>Refining recipe...</span>
        </span>
      );
    }
    if (refinementStatus === "refined" || refinementStatus === "cached") {
      return (
        <span
          title={
            refinementModel
              ? `Refined with ${refinementModel}`
              : "Refined with Groq"
          }
          className="inline-flex items-center rounded-[2px] border border-[#BDD1C7] bg-[#ECF3EF] px-1.5 py-0.5 text-[11px] font-medium text-[#16382C]"
        >
          AI refined
        </span>
      );
    }
    if (refinementStatus === "raw_fallback") {
      return (
        <span
          title={fallbackReason || "Groq refinement unavailable"}
          className="inline-flex items-center gap-1.5 rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1.5 py-0.5 text-[11px] font-medium text-[#4B4F4C]"
        >
          <span
            aria-hidden="true"
            className="h-1.5 w-1.5 rounded-full bg-[#9A6017]"
          />
          <span>Using raw output</span>
        </span>
      );
    }
    if (isDemoActive) {
      return (
        <span className="rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1.5 py-0.5 text-[11px] font-medium text-[#4B4F4C]">
          Sample
        </span>
      );
    }
    return null;
  })();

  function jumpToStep(stepOrder: number) {
    const el = document.getElementById(`recipe-step-${stepOrder}`);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    setSpotlightStep(null);
    window.requestAnimationFrame(() => {
      setSpotlightStep(stepOrder);
      if (spotlightTimerRef.current) window.clearTimeout(spotlightTimerRef.current);
      spotlightTimerRef.current = window.setTimeout(
        () => setSpotlightStep(null),
        1150
      );
    });
  }

  return (
    <>
      <div
        key={rawRecipe?.jobId ?? "refined-view"}
        lang={language === "hindi" ? "hi" : "en"}
        className="panel-enter flex flex-col bg-[#FFFFFF] min-w-0 print:hidden"
      >
        {/* Recipe Header */}
        <div className="flex flex-col gap-3 p-4 sm:p-5 border-b border-[#D8D3C9]">
          <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2
                  key={`title-${language}`}
                  className="text-fade text-xl font-medium text-[#111312] tracking-tight"
                >
                  {title}
                </h2>
                {statusPill}
              </div>

              {(scaledServings ||
                refinedRecipe.prep_time_min !== null ||
                refinedRecipe.cook_time_min !== null ||
                (isCustomScale && scaleSourceLabel)) && (
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#4B4F4C]">
                  {scaledServings && (
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Users className="h-3.5 w-3.5 text-[#676B66]" />
                      <span>
                        {copy.serves}{" "}
                        <strong className="font-mono font-medium text-[#111312]">
                          {scaledServings}
                        </strong>
                      </span>
                    </span>
                  )}
                  {refinedRecipe.prep_time_min !== null && (
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Clock className="h-3.5 w-3.5 text-[#676B66]" />
                      <span>
                        {copy.prep}{" "}
                        <strong className="font-mono font-medium text-[#111312]">
                          {refinedRecipe.prep_time_min}m
                        </strong>
                      </span>
                    </span>
                  )}
                  {refinedRecipe.cook_time_min !== null && (
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Clock className="h-3.5 w-3.5 text-[#676B66]" />
                      <span>
                        {copy.cook}{" "}
                        <strong className="font-mono font-medium text-[#111312]">
                          {refinedRecipe.cook_time_min}m
                        </strong>
                      </span>
                    </span>
                  )}
                  {isCustomScale && scaleSourceLabel && (
                    <span className="inline-flex items-center rounded-[2px] border border-[#DFC99D] bg-[#F8F1E3] px-1.5 py-0 text-[11px] font-medium text-[#7C4B10]">
                      {copy.scaleFrom(scaleLabel, scaleSourceLabel)}
                    </span>
                  )}
                </div>
              )}

              {refinementStatus === "raw_fallback" && fallbackReason && (
                <p className="text-[11px] text-[#676B66]">
                  {fallbackReason}. Showing structured backend output.
                </p>
              )}
            </div>

            {/* Scale Toggle + Re-refine + Clear */}
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <span className="text-xs text-[#4B4F4C]">{copy.scaleLabel}</span>
              <div
                role="radiogroup"
                aria-label="Serving size multiplier"
                onKeyDown={handlePresetKeyDown}
                className="relative grid grid-cols-4 rounded-[4px] border border-[#C7C0B3] bg-[#EFEDE7] p-0.5 min-w-[168px]"
              >
                {activePresetIndex >= 0 && (
                  <span
                    aria-hidden="true"
                    className="segmented-thumb pointer-events-none absolute top-0.5 bottom-0.5 left-0.5 w-[calc((100%-4px)/4)] rounded-[2px] bg-[#111312]"
                    style={{
                      transform: `translateX(${activePresetIndex * 100}%)`,
                    }}
                  />
                )}
                {PRESET_SCALES.map((value) => {
                  const active = Math.abs(scale - value) < 0.005;
                  return (
                    <button
                      key={value}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => applyPresetScale(value)}
                      className={`relative z-10 rounded-[2px] px-2 py-1 font-mono text-xs tabular-nums text-center transition-colors duration-200 cursor-pointer ${
                        active
                          ? "text-[#FFFFFF] font-medium"
                          : "text-[#3D413E] hover:text-[#111312]"
                      }`}
                    >
                      {value}x
                    </button>
                  );
                })}
              </div>

              {activePresetIndex < 0 && (
                <span className="inline-flex h-[28px] items-center rounded-[3px] border border-[#DFC99D] bg-[#F8F1E3] px-2 font-mono text-xs font-medium tabular-nums text-[#7C4B10]">
                  {scaleLabel}
                </span>
              )}

              <button
                type="button"
                onClick={onRerefine}
                disabled={!rawRecipe || isRefining}
                aria-label="Re-refine recipe with Groq"
                title="Re-refine (bypass cache)"
                className="inline-flex h-[32px] w-[32px] items-center justify-center rounded-[4px] border border-[#C7C0B3] bg-[#FFFFFF] text-[#4B4F4C] hover:text-[#16382C] hover:border-[#16382C] disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${isRefining ? "animate-spin" : ""}`}
                />
              </button>

              <button
                type="button"
                onClick={onClear}
                aria-label="Clear recipe"
                title="Clear recipe"
                className="inline-flex h-[32px] w-[32px] items-center justify-center rounded-[4px] border border-[#C7C0B3] bg-[#FFFFFF] text-[#4B4F4C] hover:text-[#111312] hover:border-[#16382C] transition-colors cursor-pointer"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {/* Quick Section Navigation & Collapsible Controls */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <nav aria-label="Recipe sections" className="flex items-center gap-4">
              <a
                href="#ingredients-heading"
                className="text-[#16382C] font-medium hover:text-[#9A6017] underline decoration-[#C5BEB2] underline-offset-4 transition-colors"
              >
                {copy.ingredients} ({ingredients.length})
              </a>
              <a
                href="#steps-heading"
                className="text-[#16382C] font-medium hover:text-[#9A6017] underline decoration-[#C5BEB2] underline-offset-4 transition-colors"
              >
                {copy.steps} ({steps.length})
              </a>
              {tips.length > 0 && (
                <a
                  href="#tips-heading"
                  className="text-[#16382C] font-medium hover:text-[#9A6017] underline decoration-[#C5BEB2] underline-offset-4 transition-colors"
                >
                  {copy.tips} ({tips.length})
                </a>
              )}
            </nav>

            <div className="flex flex-wrap items-center gap-2">
              {corrections.length > 0 && (
                <button
                  type="button"
                  onClick={() => setCorrectionsOpen((open) => !open)}
                  aria-expanded={correctionsOpen}
                  className="inline-flex items-center gap-1 rounded-[3px] px-1.5 py-0.5 text-xs text-[#16382C] hover:bg-[#ECF3EF] transition-colors cursor-pointer"
                >
                  <span>AI Refinements Applied ({corrections.length})</span>
                  <ChevronDown
                    className={`h-3.5 w-3.5 transition-transform duration-200 ${
                      correctionsOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>
              )}
            </div>
          </div>

          {corrections.length > 0 && (
            <div
              data-open={correctionsOpen ? "true" : "false"}
              aria-hidden={!correctionsOpen}
              className="accordion-shell"
            >
              <div className="accordion-inner">
                <ul className="rounded-[3px] border border-[#BDD1C7] bg-[#F4F8F5] px-3 py-2 space-y-1 text-xs text-[#233A31]">
                  {corrections.map((entry, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span
                        aria-hidden="true"
                        className="mt-1.5 h-1 w-1 rounded-full bg-[#16382C] shrink-0"
                      />
                      <span>{entry}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>

        {/* Ingredients Table + Dynamic Anchor Customizer */}
        <section
          aria-labelledby="ingredients-heading"
          className="p-4 sm:p-5 pb-3 space-y-2.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3
              id="ingredients-heading"
              className="scroll-mt-16 text-sm font-medium text-[#111312]"
            >
              {copy.ingredients} ({ingredients.length})
            </h3>

            <div className="flex items-center gap-2">
              {isCustomScale && (
                <button
                  type="button"
                  onClick={handleResetScale}
                  className="inline-flex items-center gap-1 rounded-[3px] border border-[#DFC99D] bg-[#F8F1E3] px-2 py-1 text-[11px] font-medium text-[#7C4B10] hover:bg-[#F1E4CA] transition-colors cursor-pointer"
                >
                  <RotateCcw className="h-3 w-3" />
                  <span>{copy.reset}</span>
                </button>
              )}

              {anchorIngredients.length > 0 && (
                <button
                  type="button"
                  onClick={() => setCustomizerOpen((open) => !open)}
                  aria-expanded={customizerOpen}
                  className={`inline-flex items-center gap-1.5 rounded-[3px] border px-2 py-1 text-[11px] font-medium transition-colors cursor-pointer ${
                    customizerOpen
                      ? "border-[#16382C] bg-[#ECF3EF] text-[#16382C]"
                      : "border-[#C7C0B3] bg-[#FFFFFF] text-[#4B4F4C] hover:border-[#16382C] hover:text-[#16382C]"
                  }`}
                >
                  <SlidersHorizontal className="h-3 w-3" />
                  <span>{copy.customizeBtn}</span>
                </button>
              )}
            </div>
          </div>

          {/* Dynamic Anchor-Based Customizer Panel (zero hardcoding) */}
          {anchorIngredients.length > 0 && (
            <div
              data-open={customizerOpen ? "true" : "false"}
              aria-hidden={!customizerOpen}
              className="accordion-shell"
            >
              <div className="accordion-inner">
                <div className="rounded-[4px] border border-[#D8D3C9] bg-[#F7F5F0] p-3 space-y-2.5">
                  <p className="text-[11px] text-[#4B4F4C] leading-snug">
                    {copy.customizeHint}
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    {anchorIngredients.map((item) => {
                      const base = getIngredientBaseGrams(item);
                      if (!base) return null;
                      const current = scaleRefinedGrams(base, scale);
                      const displayVal =
                        draftInputs[item.id] ?? formatRefinedGramNumber(current);
                      const shortName = shortAnchorName(
                        getLocalizedValue(item.name, language)
                      );
                      const isSource = scaleSourceId === item.id;

                      return (
                        <div
                          key={item.id}
                          className={`flex flex-col gap-1.5 rounded-[3px] border px-2.5 py-2 transition-colors ${
                            isSource
                              ? "border-[#9A6017] bg-[#FBF6EB]"
                              : "border-[#D8D3C9] bg-[#FFFFFF]"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-1.5 min-w-0">
                            <label
                              htmlFor={`anchor-input-${item.id}`}
                              className="text-[11px] font-medium text-[#111312] truncate"
                              title={getLocalizedValue(item.name, language)}
                            >
                              {shortName}
                            </label>
                            <span className="font-mono text-[10px] text-[#676B66] shrink-0">
                              base {formatRefinedGramNumber(base)}g
                            </span>
                          </div>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              aria-label={`Decrease ${shortName}`}
                              onClick={() => stepAnchor(item, -1)}
                              className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[3px] border border-[#C7C0B3] bg-[#FAF9F6] text-[#4B4F4C] hover:border-[#16382C] hover:text-[#111312] transition-colors cursor-pointer"
                            >
                              <Minus className="h-3 w-3" />
                            </button>
                            <div className="relative flex-1 min-w-0">
                              <input
                                id={`anchor-input-${item.id}`}
                                type="number"
                                inputMode="decimal"
                                min={0.1}
                                step="any"
                                value={displayVal}
                                onChange={(e) =>
                                  setDraftInputs((prev) => ({
                                    ...prev,
                                    [item.id]: e.target.value,
                                  }))
                                }
                                onBlur={() => commitAnchorDraft(item)}
                                onKeyDown={(e) => {
                                  if (e.key === "Enter") {
                                    e.currentTarget.blur();
                                  } else if (e.key === "Escape") {
                                    setDraftInputs((prev) => {
                                      const next = { ...prev };
                                      delete next[item.id];
                                      return next;
                                    });
                                    e.currentTarget.blur();
                                  }
                                }}
                                className="h-7 w-full rounded-[3px] border border-[#C7C0B3] bg-[#FFFFFF] pl-2 pr-5 font-mono text-xs tabular-nums text-[#111312] focus:border-[#16382C] focus:outline-none"
                              />
                              <span
                                aria-hidden="true"
                                className="pointer-events-none absolute right-1.5 top-1/2 -translate-y-1/2 font-mono text-[10px] text-[#676B66]"
                              >
                                g
                              </span>
                            </div>
                            <button
                              type="button"
                              aria-label={`Increase ${shortName}`}
                              onClick={() => stepAnchor(item, 1)}
                              className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[3px] border border-[#C7C0B3] bg-[#FAF9F6] text-[#4B4F4C] hover:border-[#16382C] hover:text-[#111312] transition-colors cursor-pointer"
                            >
                              <Plus className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Subtle culinary note when scaled strongly up or down */}
          {(scale >= 2 || scale <= 0.5) && (
            <p className="rounded-[3px] border border-[#DFC99D] bg-[#FAF6EE] px-2.5 py-1.5 text-[11px] text-[#7C4B10]">
              {scale >= 2
                ? copy.scaleUpNote(scaleLabel)
                : copy.scaleDownNote(scaleLabel)}
            </p>
          )}

          <div className="overflow-x-auto rounded-[4px] border border-[#D8D3C9] bg-[#FFFFFF]">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#D8D3C9] bg-[#F3F1EC] text-[#4B4F4C]">
                  <th
                    scope="col"
                    className="py-2.5 px-3 font-medium whitespace-nowrap"
                  >
                    {copy.ingredientCol}
                  </th>
                  <th
                    scope="col"
                    className="py-2.5 px-3 font-medium whitespace-nowrap text-right"
                  >
                    {copy.qtyCol}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4DFD6]">
                {ingredients.map((item, idx) => {
                  const name =
                    getLocalizedValue(item.name, language) || "Ingredient";
                  const note = getLocalizedValue(item.note, language);
                  const qty = formatRefinedIngredientQuantity(item, scale);
                  const baseGrams = getIngredientBaseGrams(item);
                  const isEditingThisRow = editingRowId === item.id;
                  const isScaleSource = scaleSourceId === item.id;
                  const linkedStep = findStepForIngredient(
                    steps,
                    item,
                    language
                  );

                  return (
                    <tr
                      key={item.id || `${name}-${idx}`}
                      className={`transition-colors duration-150 hover:bg-[#FAF9F6] ${
                        isScaleSource ? "bg-[#FBF6EB]/70" : ""
                      }`}
                    >
                      <td
                        onClick={
                          linkedStep ? () => jumpToStep(linkedStep) : undefined
                        }
                        className={`py-2.5 px-3 ${
                          linkedStep ? "cursor-pointer" : ""
                        }`}
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`font-medium text-[#111312] ${
                              language === "hindi" ? "text-[13px]" : ""
                            }`}
                          >
                            {name}
                          </span>
                          {item.is_optional && (
                            <span className="inline-flex items-center rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1.5 py-0 text-[10px] font-medium text-[#4B4F4C]">
                              {copy.optional}
                            </span>
                          )}
                          {isScaleSource && (
                            <span className="inline-flex items-center rounded-[2px] border border-[#DFC99D] bg-[#F8F1E3] px-1.5 py-0 text-[10px] font-medium text-[#7C4B10]">
                              Anchor
                            </span>
                          )}
                        </div>
                        {note && (
                          <p className="mt-0.5 text-[11px] text-[#676B66] leading-snug">
                            {note}
                          </p>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right align-top whitespace-nowrap">
                        {isEditingThisRow && baseGrams !== null ? (
                          <div className="inline-flex items-center gap-1">
                            <input
                              type="number"
                              inputMode="decimal"
                              min={0.1}
                              step="any"
                              autoFocus
                              aria-label={`Set grams for ${name}`}
                              value={rowDraftValue}
                              onChange={(e) => setRowDraftValue(e.target.value)}
                              onBlur={() => commitRowEdit(item)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter") {
                                  commitRowEdit(item);
                                } else if (e.key === "Escape") {
                                  setEditingRowId(null);
                                  setRowDraftValue("");
                                }
                              }}
                              className="h-6 w-20 rounded-[3px] border border-[#16382C] bg-[#FFFFFF] px-1.5 font-mono text-[11px] tabular-nums text-right text-[#111312] focus:outline-none"
                            />
                            <span className="font-mono text-[11px] text-[#4B4F4C]">
                              g
                            </span>
                          </div>
                        ) : baseGrams !== null ? (
                          <button
                            type="button"
                            key={`${item.id}-${settleKey}`}
                            onClick={() => startRowEdit(item)}
                            title={`Edit ${shortAnchorName(name)} grams to scale entire recipe`}
                            className={`value-settle inline-block rounded-[3px] border px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums transition-colors cursor-pointer ${
                              isScaleSource
                                ? "border-[#9A6017] bg-[#F5E8CE] text-[#6B3F0B]"
                                : "border-[#DFC99D] bg-[#F8F1E3] text-[#7C4B10] hover:border-[#9A6017]"
                            }`}
                          >
                            {qty}
                          </button>
                        ) : (
                          <span className="inline-block rounded-[3px] border border-[#DFC99D] bg-[#F8F1E3] px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-[#7C4B10]">
                            {qty}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {/* Crisp Synthesized Cooking Steps */}
        <section
          aria-labelledby="steps-heading"
          className="px-4 sm:px-5 py-4 space-y-3"
        >
          <div className="flex items-center justify-between gap-2">
            <h3
              id="steps-heading"
              className="scroll-mt-16 text-sm font-medium text-[#111312]"
            >
              {copy.steps} ({steps.length})
            </h3>
            <span className="text-xs text-[#676B66]">
              {formatLanguageLabel(language)}
            </span>
          </div>

          <ol className="flex flex-col divide-y divide-[#E4DFD6] border-t border-b border-[#D8D3C9]">
            {steps.map((step, idx) => {
              const stepOrder =
                typeof step.order === "number" && Number.isFinite(step.order)
                  ? step.order
                  : idx + 1;
              const isSpotlighted = spotlightStep === stepOrder;
              const timestampLabel =
                typeof step.timestamp_sec === "number" &&
                Number.isFinite(step.timestamp_sec)
                  ? formatTimestampSec(step.timestamp_sec)
                  : null;
              const cue =
                typeof step.visual_cue === "string"
                  ? step.visual_cue.trim()
                  : "";
              const scaledStepText = scaleStepMassQuantities(step.text, scale);

              return (
                <li
                  key={stepOrder}
                  id={`recipe-step-${stepOrder}`}
                  className={`scroll-mt-20 py-3.5 sm:px-2 transition-colors duration-200 hover:bg-[#FAF9F6] ${
                    isSpotlighted ? "step-spotlight" : ""
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className="flex flex-col items-start gap-1 shrink-0 w-12 pt-0.5">
                      <span className="font-mono text-xs font-semibold text-[#16382C] tabular-nums">
                        {String(stepOrder).padStart(2, "0")}
                      </span>
                      {timestampLabel && (
                        <span className="font-mono text-[10px] font-medium text-[#9A6017] tabular-nums">
                          {timestampLabel}
                        </span>
                      )}
                    </div>

                    <div className="min-w-0 flex-1 space-y-1.5">
                      <p
                        key={`step-${stepOrder}-${settleKey}`}
                        className={`text-fade leading-relaxed text-[#111312] ${
                          language === "hindi" ? "text-[15px]" : "text-sm"
                        }`}
                      >
                        {scaledStepText}
                      </p>

                      {cue && (
                        <p className="inline-flex items-start gap-1.5 rounded-[3px] border border-[#E4DFD6] bg-[#F7F5F0] px-2 py-1 text-xs text-[#4B4F4C]">
                          <Eye className="h-3.5 w-3.5 shrink-0 mt-0.5 text-[#16382C]" />
                          <span>
                            <span className="font-medium text-[#2A2D2B]">
                              {copy.cue}:
                            </span>{" "}
                            {cue}
                          </span>
                        </p>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>
        </section>

        {/* Chef Tips */}
        {tips.length > 0 && (
          <section
            aria-labelledby="tips-heading"
            className="px-4 sm:px-5 pb-5 space-y-2.5"
          >
            <h3
              id="tips-heading"
              className="scroll-mt-16 inline-flex items-center gap-1.5 text-sm font-medium text-[#111312]"
            >
              <Lightbulb className="h-4 w-4 text-[#9A6017]" />
              <span>{copy.tips}</span>
            </h3>
            <ul className="rounded-[4px] border border-[#E4DFD6] bg-[#FAF9F6] divide-y divide-[#E4DFD6]">
              {tips.map((tip, idx) => (
                <li
                  key={`tip-${idx}-${language}`}
                  className={`text-fade px-3.5 py-2.5 text-[#2A2D2B] leading-relaxed ${
                    language === "hindi" ? "text-[14px]" : "text-xs"
                  }`}
                >
                  {tip}
                </li>
              ))}
            </ul>
          </section>
        )}

        {exportFooter}
      </div>

      {/* Vector Print-Ready Recipe Card (hidden on screen, shown on PDF/Print) */}
      <RecipePrintCard
        recipe={refinedRecipe}
        language={language}
        scale={scale}
        scaleSourceName={scaleSourceLabel}
      />

      {/* Refined vs Raw Backend JSON Modal for developers / judges */}
      {jsonModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="json-modal-title"
          className="print:hidden fixed inset-0 z-50 flex items-center justify-center bg-[#111312]/45 p-4"
          onClick={() => setJsonModalOpen(false)}
        >
          <div
            className="panel-enter w-full max-w-2xl max-h-[85vh] flex flex-col rounded-[4px] border border-[#CCC6BA] bg-[#FFFFFF] shadow-[0_12px_40px_rgba(17,19,18,0.16)] overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 border-b border-[#D8D3C9] bg-[#EFEDE7]">
              <div className="flex items-center gap-3">
                <h3
                  id="json-modal-title"
                  className="text-sm font-medium text-[#111312]"
                >
                  Recipe JSON ({scaleLabel})
                </h3>
                <div className="inline-flex rounded-[3px] border border-[#C7C0B3] bg-[#E5E1D9] p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setJsonTab("refined")}
                    className={`px-2 py-0.5 rounded-[2px] font-medium cursor-pointer transition-colors ${
                      jsonTab === "refined"
                        ? "bg-[#111312] text-[#FFFFFF]"
                        : "text-[#3D413E] hover:text-[#111312]"
                    }`}
                  >
                    Refined
                  </button>
                  <button
                    type="button"
                    onClick={() => setJsonTab("raw")}
                    disabled={!rawRecipe}
                    className={`px-2 py-0.5 rounded-[2px] font-medium cursor-pointer transition-colors disabled:opacity-40 ${
                      jsonTab === "raw"
                        ? "bg-[#111312] text-[#FFFFFF]"
                        : "text-[#3D413E] hover:text-[#111312]"
                    }`}
                  >
                    Raw backend
                  </button>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setJsonModalOpen(false)}
                aria-label="Close JSON dialog"
                className="inline-flex h-7 w-7 items-center justify-center rounded-[3px] text-[#4B4F4C] hover:text-[#111312] hover:bg-[#E5E1D9] transition-colors cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <pre className="flex-1 overflow-auto p-4 font-mono text-[11px] leading-relaxed text-[#111312] bg-[#FAF9F6]">
              {activeJsonText}
            </pre>
            <div className="flex items-center justify-end gap-2 px-4 py-3 border-t border-[#D8D3C9] bg-[#FFFFFF]">
              <button
                type="button"
                onClick={() =>
                  void copyToClipboard(
                    activeJsonText,
                    setCopyJsonState,
                    copyJsonTimerRef
                  )
                }
                className="inline-flex h-[34px] items-center justify-center rounded-[4px] border border-[#BEB7AA] bg-[#FFFFFF] px-3 text-xs font-medium text-[#111312] hover:border-[#16382C] hover:text-[#16382C] transition-colors cursor-pointer"
              >
                {copyJsonState === "copied"
                  ? "Copied"
                  : copyJsonState === "error"
                    ? "Copy failed"
                    : "Copy JSON"}
              </button>
              <button
                type="button"
                onClick={handleDownloadJson}
                className="inline-flex h-[34px] items-center justify-center rounded-[4px] bg-[#16382C] px-3 text-xs font-medium text-[#FFFFFF] hover:bg-[#0F281F] transition-colors cursor-pointer"
              >
                Download JSON
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
