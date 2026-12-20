"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ChevronDown,
  Eye,
  FileText,
  X,
} from "lucide-react";
import { RecipePrintCard } from "@/components/RecipePrintCard";
import {
  formatBest,
  formatNumber,
  formatPercent,
  formatRange,
  getAnchorDisplay,
  getOverallConfidence,
  getProvenanceLabel,
  getScaledRecipeJson,
  getStepText,
  scaleValue,
} from "@/lib/format";
import {
  aggregateIngredients,
  buildPrintCardTitle,
  buildRecipeSlug,
  buildWhatsAppShareUrl,
  formatShoppingListText,
} from "@/lib/formatRecipeExport";
import type {
  FilledItem,
  LanguageMode,
  RecipeResponse,
  ServingMultiplier,
} from "@/types/recipe";

interface RecipeOutputProps {
  recipe: RecipeResponse | null;
  language: LanguageMode;
  multiplier: ServingMultiplier;
  onMultiplierChange: (next: ServingMultiplier) => void;
  onLoadDemo: () => void;
  onClear: () => void;
  isDemoActive: boolean;
}

const MULTIPLIERS: ServingMultiplier[] = [0.5, 1, 1.5, 2];

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function renderInlinePill(
  item: FilledItem,
  multiplier: ServingMultiplier,
  key: string,
  settleKey: string
) {
  const isFlagged = item.flag_for_review;
  const bestLabel = formatBest(item, multiplier);
  const rangeLabel = formatRange(item, multiplier);
  const isUnresolved =
    item.low_g == null && item.best_g == null && item.high_g == null;

  return (
    <span
      key={`${key}-${settleKey}`}
      className={`value-settle inline-flex flex-wrap items-baseline gap-1.5 rounded-[3px] px-1.5 py-0.5 mx-0.5 align-baseline border transition-colors duration-200 ${
        isFlagged
          ? "border-[#DEB5B2] bg-[#FAF0EF] text-[#7E1F20]"
          : "border-[#DFC99D] bg-[#F8F1E3] text-[#7C4B10]"
      }`}
    >
      <span className="font-sans text-[13px] font-medium text-[#111312]">
        {item.phrase}
      </span>
      <span className="font-mono text-[11px] tabular-nums font-medium">
        {isUnresolved
          ? rangeLabel
          : item.is_fixed
            ? bestLabel
            : `${rangeLabel} (${bestLabel})`}
      </span>
      {isFlagged && (
        <span className="inline-flex items-center rounded-[2px] border border-[#DEB5B2] bg-[#FFFFFF] px-1 py-0 text-[10px] font-sans font-medium text-[#7E1F20] self-center">
          Verify
        </span>
      )}
    </span>
  );
}

function renderStepWithInlineHighlights(
  text: string,
  filledItems: FilledItem[],
  language: LanguageMode,
  multiplier: ServingMultiplier,
  settleKey: string
): { inlineNode: React.ReactNode; unmatchedItems: FilledItem[] } {
  const validItems = filledItems.filter(
    (item): item is FilledItem => Boolean(item && typeof item.phrase === "string" && item.phrase.trim())
  );
  if (!validItems.length) {
    return { inlineNode: text, unmatchedItems: [] };
  }

  if (language !== "hinglish") {
    return { inlineNode: text, unmatchedItems: validItems };
  }

  const matchedPhrases = new Set<string>();
  const sorted = [...validItems].sort((a, b) => b.phrase.length - a.phrase.length);
  const pattern = new RegExp(
    `(${sorted.map((item) => escapeRegExp(item.phrase)).join("|")})`,
    "gi"
  );
  const segments = text.split(pattern);

  const inlineNode = segments.map((segment, idx) => {
    const match = sorted.find(
      (item) => item.phrase.toLowerCase() === segment.toLowerCase()
    );
    if (!match) return <span key={`t-${idx}`}>{segment}</span>;
    matchedPhrases.add(match.phrase.toLowerCase());
    return renderInlinePill(match, multiplier, `p-${idx}`, settleKey);
  });

  const unmatchedItems = validItems.filter(
    (item) => !matchedPhrases.has(item.phrase.toLowerCase())
  );

  return { inlineNode, unmatchedItems };
}

function findStepForIngredient(
  recipe: RecipeResponse,
  name: string,
  phrases: string[]
): number | null {
  const steps = Array.isArray(recipe?.steps) ? recipe.steps : [];
  const lowerPhrases = new Set(
    phrases.map((p) => p.trim().toLowerCase()).filter(Boolean)
  );
  const lowerName = name.toLowerCase();
  const match = steps.find((step) =>
    (Array.isArray(step?.filled_items) ? step.filled_items : []).some(
      (fi) =>
        (typeof fi?.phrase === "string" &&
          lowerPhrases.has(fi.phrase.trim().toLowerCase())) ||
        fi?.ingredient_name?.toLowerCase() === lowerName
    )
  );
  if (match) return match.step_number;
  if (
    recipe?.anchor?.ingredient?.toLowerCase() === lowerName &&
    steps[0]
  ) {
    return steps[0].step_number;
  }
  return null;
}

export function RecipeOutput({
  recipe,
  language,
  multiplier,
  onMultiplierChange,
  onLoadDemo,
  onClear,
  isDemoActive,
}: RecipeOutputProps) {
  const [expandedSteps, setExpandedSteps] = useState<Record<number, boolean>>({});
  const [spotlightStep, setSpotlightStep] = useState<number | null>(null);
  const [copyListState, setCopyListState] = useState<"idle" | "copied" | "error">("idle");
  const [jsonModalOpen, setJsonModalOpen] = useState(false);
  const [copyJsonState, setCopyJsonState] = useState<"idle" | "copied" | "error">("idle");

  const copyListTimerRef = useRef<number | null>(null);
  const copyJsonTimerRef = useRef<number | null>(null);
  const spotlightTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copyListTimerRef.current) window.clearTimeout(copyListTimerRef.current);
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

  const settleKey = `${multiplier}-${language}`;
  const activeMultIndex = MULTIPLIERS.indexOf(multiplier);

  function handleMultiplierKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const delta = e.key === "ArrowRight" ? 1 : -1;
    const nextIdx = (activeMultIndex + delta + MULTIPLIERS.length) % MULTIPLIERS.length;
    onMultiplierChange(MULTIPLIERS[nextIdx]);
  }

  const shoppingListText = recipe
    ? formatShoppingListText(recipe, multiplier, language)
    : "";
  const whatsappUrl = shoppingListText
    ? buildWhatsAppShareUrl(shoppingListText)
    : "";
  const rawJsonText = recipe
    ? JSON.stringify(getScaledRecipeJson(recipe, multiplier), null, 2)
    : "";

  async function handleCopyShoppingList() {
    if (!recipe || !shoppingListText) return;
    try {
      await navigator.clipboard.writeText(shoppingListText);
      setCopyListState("copied");
    } catch {
      setCopyListState("error");
    }
    if (copyListTimerRef.current) window.clearTimeout(copyListTimerRef.current);
    copyListTimerRef.current = window.setTimeout(() => setCopyListState("idle"), 2000);
  }

  function handlePrintRecipeCard() {
    if (!recipe) return;
    const previousTitle = document.title;
    const printTitle = buildPrintCardTitle(recipe.dish, multiplier);
    document.title = printTitle;

    const restoreTitle = () => {
      document.title = previousTitle;
      window.removeEventListener("afterprint", restoreTitle);
    };
    window.addEventListener("afterprint", restoreTitle);

    window.print();
    window.setTimeout(restoreTitle, 1500);
  }

  async function handleCopyRawJson() {
    if (!rawJsonText) return;
    try {
      await navigator.clipboard.writeText(rawJsonText);
      setCopyJsonState("copied");
    } catch {
      setCopyJsonState("error");
    }
    if (copyJsonTimerRef.current) window.clearTimeout(copyJsonTimerRef.current);
    copyJsonTimerRef.current = window.setTimeout(() => setCopyJsonState("idle"), 2000);
  }

  function handleDownloadRawJson() {
    if (!recipe || !rawJsonText) return;
    const blob = new Blob([rawJsonText], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const slug = buildRecipeSlug(recipe.dish);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${slug}-${multiplier}x.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  const exportFooter = (
    <div className="print:hidden flex flex-wrap items-center justify-between gap-3 px-4 sm:px-5 py-3.5 border-t border-[#D8D3C9] bg-[#FFFFFF]">
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-[#4B4F4C]">
        <span>
          Exports reflect the active{" "}
          <span className="font-mono font-medium text-[#111312]">{multiplier}x</span>{" "}
          scale.
        </span>
        {recipe && (
          <>
            <span aria-hidden="true" className="text-[#C5BEB2]">
              /
            </span>
            <button
              type="button"
              onClick={() => setJsonModalOpen(true)}
              className="text-[#676B66] hover:text-[#111312] underline decoration-[#C5BEB2] underline-offset-4 transition-colors cursor-pointer"
            >
              Raw JSON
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
          onClick={() => void handleCopyShoppingList()}
          disabled={!recipe}
          className="inline-flex h-[36px] items-center justify-center rounded-[4px] border border-[#BEB7AA] bg-[#FFFFFF] px-3.5 text-xs font-medium text-[#111312] hover:border-[#16382C] hover:text-[#16382C] active:scale-[0.98] disabled:border-[#D8D3C9] disabled:bg-[#F3F1EC] disabled:text-[#8A8D88] disabled:cursor-not-allowed transition-all duration-150 cursor-pointer whitespace-nowrap"
        >
          {copyListState === "copied"
            ? "Copied"
            : copyListState === "error"
              ? "Copy failed"
              : "Copy Shopping List"}
        </button>

        <button
          type="button"
          onClick={handlePrintRecipeCard}
          disabled={!recipe}
          className="inline-flex h-[36px] items-center justify-center rounded-[4px] bg-[#16382C] px-3.5 text-xs font-medium text-[#FFFFFF] hover:bg-[#0F281F] active:scale-[0.98] disabled:border disabled:border-[#CCC6BA] disabled:bg-[#E7E3DC] disabled:text-[#676B66] disabled:cursor-not-allowed transition-all duration-150 cursor-pointer whitespace-nowrap"
        >
          Download Recipe Card (PDF)
        </button>
      </div>
    </div>
  );

  if (!recipe) {
    return (
      <div className="panel-enter flex flex-col justify-between min-h-[420px] bg-[#FFFFFF] print:hidden">
        <div className="flex-1 flex flex-col items-center justify-center p-6 sm:p-10">
          <div className="max-w-md w-full rounded-[4px] border border-[#D8D3C9] bg-[#FAF9F6] p-7 text-center space-y-4">
            <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-[4px] border border-[#D8D3C9] bg-[#FFFFFF] text-[#16382C]">
              <FileText className="h-5 w-5" strokeWidth={1.6} />
            </div>
            <div className="space-y-1.5">
              <h2 className="text-base font-medium text-[#111312]">
                Structured recipe output will appear here
              </h2>
              <p className="text-sm text-[#4B4F4C] leading-relaxed">
                Upload a cooking audio or video clip on the left to generate a timestamped transcript with Hinglish phrases resolved into gram ranges, confidence scores, and visual cues.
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

  const ingredients = aggregateIngredients(recipe);
  const steps = Array.isArray(recipe.steps) ? recipe.steps : [];
  const overallConfidence = getOverallConfidence(recipe);
  const flaggedCount = ingredients.filter((i) => Boolean(i?.flag_for_review)).length;
  const anchorInfo = getAnchorDisplay(recipe.anchor, multiplier);
  const scaledAnchor = anchorInfo?.weightLabel || "";
  const dishTitle = recipe.dish?.trim() || "Untitled Recipe";
  const hasTranslationForStep = (
    step: RecipeResponse["steps"] extends (infer S)[] | null | undefined ? S : never,
    lang: LanguageMode
  ): boolean => {
    if (lang === "english") {
      return typeof step?.text_english === "string" && step.text_english.trim().length > 0;
    }
    if (lang === "hindi") {
      return typeof step?.text_hindi === "string" && step.text_hindi.trim().length > 0;
    }
    return true;
  };
  const missingTranslationCount =
    language === "hinglish"
      ? 0
      : steps.filter((s) => !hasTranslationForStep(s, language)).length;
  const allMissingTranslation =
    language !== "hinglish" &&
    steps.length > 0 &&
    missingTranslationCount === steps.length;
  const someMissingTranslation =
    language !== "hinglish" &&
    missingTranslationCount > 0 &&
    missingTranslationCount < steps.length;
  const stepsWithStats = steps.filter(
    (s) => Array.isArray(s?.filled_items) && s.filled_items.length > 0
  );
  const allStatsExpanded =
    stepsWithStats.length > 0 &&
    stepsWithStats.every((s) => Boolean(expandedSteps[s.step_number]));

  function toggleStep(stepNumber: number) {
    setExpandedSteps((prev) => ({
      ...prev,
      [stepNumber]: !prev[stepNumber],
    }));
  }

  function toggleAllStats() {
    if (allStatsExpanded) {
      setExpandedSteps({});
      return;
    }
    const next: Record<number, boolean> = {};
    stepsWithStats.forEach((s) => {
      next[s.step_number] = true;
    });
    setExpandedSteps(next);
  }

  function jumpToStep(stepNumber: number) {
    const el = document.getElementById(`recipe-step-${stepNumber}`);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    setExpandedSteps((prev) => ({ ...prev, [stepNumber]: true }));
    setSpotlightStep(null);
    window.requestAnimationFrame(() => {
      setSpotlightStep(stepNumber);
      if (spotlightTimerRef.current) window.clearTimeout(spotlightTimerRef.current);
      spotlightTimerRef.current = window.setTimeout(() => setSpotlightStep(null), 1150);
    });
  }

  return (
    <>
      <div key={recipe.jobId} className="panel-enter flex flex-col bg-[#FFFFFF] min-w-0 print:hidden">
        {/* Recipe Header */}
        <div className="flex flex-col gap-3 p-4 sm:p-5 border-b border-[#D8D3C9]">
          <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-xl font-medium text-[#111312] tracking-tight">
                  {dishTitle}
                </h2>
                {isDemoActive && (
                  <span className="rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1.5 py-0.5 text-[11px] font-medium text-[#4B4F4C]">
                    Sample
                  </span>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#4B4F4C]">
                {anchorInfo && (
                  <>
                    <span>
                      Anchor:{" "}
                      <strong className="font-mono font-medium text-[#111312] tabular-nums">
                        {anchorInfo.label}
                      </strong>
                    </span>
                    <span aria-hidden="true" className="text-[#C5BEB2]">
                      /
                    </span>
                  </>
                )}
                <span>
                  Avg confidence:{" "}
                  <strong className="font-mono font-medium text-[#16382C] tabular-nums">
                    {formatPercent(overallConfidence)}
                  </strong>
                </span>
                {flaggedCount > 0 && (
                  <>
                    <span aria-hidden="true" className="text-[#C5BEB2]">
                      /
                    </span>
                    <span className="inline-flex items-center gap-1 text-[#7E1F20]">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      <span className="tabular-nums font-medium">
                        {flaggedCount} flagged to verify
                      </span>
                    </span>
                  </>
                )}
              </div>
            </div>

            {/* Serving-Size Multiplier with smooth sliding obsidian thumb + Clear */}
            <div className="flex items-center gap-2 shrink-0">
              <span className="text-xs text-[#4B4F4C]">Scale</span>
              <div
                role="radiogroup"
                aria-label="Serving size multiplier"
                onKeyDown={handleMultiplierKeyDown}
                className="relative grid grid-cols-4 rounded-[4px] border border-[#C7C0B3] bg-[#EFEDE7] p-0.5 min-w-[176px]"
              >
                <span
                  aria-hidden="true"
                  className="segmented-thumb pointer-events-none absolute top-0.5 bottom-0.5 left-0.5 w-[calc((100%-4px)/4)] rounded-[2px] bg-[#111312]"
                  style={{
                    transform: `translateX(${activeMultIndex * 100}%)`,
                  }}
                />
                {MULTIPLIERS.map((value) => {
                  const active = multiplier === value;
                  return (
                    <button
                      key={value}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => onMultiplierChange(value)}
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

          {/* Quick In-Panel Navigation */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <nav aria-label="Recipe sections" className="flex items-center gap-4">
              <a
                href="#steps-heading"
                className="text-[#16382C] font-medium hover:text-[#9A6017] underline decoration-[#C5BEB2] underline-offset-4 transition-colors"
              >
                Steps ({steps.length})
              </a>
              <a
                href="#ingredients-heading"
                className="text-[#16382C] font-medium hover:text-[#9A6017] underline decoration-[#C5BEB2] underline-offset-4 transition-colors"
              >
                Ingredients ({ingredients.length})
              </a>
            </nav>
            {stepsWithStats.length > 0 && (
              <button
                type="button"
                onClick={toggleAllStats}
                className="text-[#4B4F4C] hover:text-[#111312] transition-colors cursor-pointer"
              >
                {allStatsExpanded ? "Collapse all stats" : "Expand all stats"}
              </button>
            )}
          </div>
        </div>

        {/* Step-by-Step Transcript & Recipe List */}
        <section aria-labelledby="steps-heading" className="p-4 sm:p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3
              id="steps-heading"
              className="scroll-mt-16 text-sm font-medium text-[#111312]"
            >
              Timestamped steps ({steps.length})
            </h3>
            <span className="text-xs text-[#676B66]">
              {language === "hinglish" ? (
                "Hinglish transcript"
              ) : allMissingTranslation ? (
                <span className="inline-flex flex-wrap items-center justify-end gap-1.5">
                  <span>{language === "english" ? "English" : "Hindi"}</span>
                  <span aria-hidden="true" className="text-[#C5BEB2]">
                    ·
                  </span>
                  <span className="rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1.5 py-0.5 text-[10px] font-medium text-[#4B4F4C]">
                    Original transcript
                  </span>
                </span>
              ) : someMissingTranslation ? (
                <span className="inline-flex flex-wrap items-center justify-end gap-1.5">
                  <span>
                    {language === "english"
                      ? "English translation"
                      : "Hindi (Devanagari)"}
                  </span>
                  <span aria-hidden="true" className="text-[#C5BEB2]">
                    ·
                  </span>
                  <span className="rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1.5 py-0.5 text-[10px] font-medium text-[#4B4F4C]">
                    Some steps show original transcript
                  </span>
                </span>
              ) : language === "english" ? (
                "English translation"
              ) : (
                "Hindi (Devanagari)"
              )}
            </span>
          </div>

          <ol className="flex flex-col divide-y divide-[#E4DFD6] border-t border-b border-[#D8D3C9]">
            {steps.map((step, stepIdx) => {
              const filledItems = Array.isArray(step?.filled_items)
                ? step.filled_items.filter(
                    (fi): fi is FilledItem =>
                      Boolean(fi && typeof fi === "object")
                  )
                : [];
              const stepNumber =
                typeof step?.step_number === "number" &&
                Number.isFinite(step.step_number)
                  ? step.step_number
                  : stepIdx + 1;
              const text = getStepText(step, language);
              const { inlineNode, unmatchedItems } = renderStepWithInlineHighlights(
                text,
                filledItems,
                language,
                multiplier,
                settleKey
              );
              const hasFlagged = filledItems.some((i) => Boolean(i?.flag_for_review));
              const hasDetails = filledItems.length > 0;
              const isExpanded = Boolean(expandedSteps[stepNumber]);
              const isSpotlighted = spotlightStep === stepNumber;

              return (
                <li
                  key={stepNumber}
                  id={`recipe-step-${stepNumber}`}
                  className={`scroll-mt-20 py-3.5 sm:px-2 transition-colors duration-200 hover:bg-[#FAF9F6] ${
                    hasFlagged ? "border-l-2 border-l-[#7E1F20] pl-3 sm:pl-3" : ""
                  } ${isSpotlighted ? "step-spotlight" : ""}`}
                >
                  <div className="flex items-start gap-3">
                    {/* Step & Timestamp */}
                    <div className="flex flex-col items-start gap-1 shrink-0 w-14 pt-0.5">
                      <span className="text-xs font-medium text-[#4B4F4C] tabular-nums">
                        Step {stepNumber}
                      </span>
                      {step?.timestamp && (
                        <span className="font-mono text-[11px] font-medium text-[#9A6017] tabular-nums">
                          {step.timestamp}
                        </span>
                      )}
                      {someMissingTranslation && !hasTranslationForStep(step, language) && (
                        <span className="rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1 py-0 text-[9px] font-medium text-[#4B4F4C] leading-tight">
                          Original
                        </span>
                      )}
                    </div>

                    {/* Step Content */}
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <p
                        key={`${stepNumber}-${language}`}
                        className={`text-fade text-sm leading-relaxed text-[#111312] ${
                          language === "hindi" ? "text-[15px]" : ""
                        }`}
                      >
                        {inlineNode}
                      </p>

                      {unmatchedItems.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                          {unmatchedItems.map((item, idx) =>
                            renderInlinePill(
                              item,
                              multiplier,
                              `u-${stepNumber}-${idx}`,
                              settleKey
                            )
                          )}
                        </div>
                      )}

                      <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
                        {typeof step?.visual_cue === "string" &&
                        step.visual_cue.trim().length > 0 ? (
                          <p className="inline-flex items-start gap-1.5 text-xs text-[#4B4F4C]">
                            <Eye className="h-3.5 w-3.5 shrink-0 mt-0.5 text-[#16382C]" />
                            <span>
                              <span className="font-medium text-[#2A2D2B]">Visual cue:</span>{" "}
                              {step.visual_cue.trim()}
                            </span>
                          </p>
                        ) : (
                          <span />
                        )}

                        {hasDetails && (
                          <button
                            type="button"
                            onClick={() => toggleStep(stepNumber)}
                            aria-expanded={isExpanded}
                            aria-controls={`step-detail-${stepNumber}`}
                            className="inline-flex items-center gap-1 rounded-[3px] px-1.5 py-0.5 -mr-1.5 text-xs text-[#4B4F4C] hover:text-[#111312] hover:bg-[#EFEDE7] transition-colors cursor-pointer"
                          >
                            <span>{isExpanded ? "Hide stats" : "Stats"}</span>
                            <ChevronDown
                              className={`h-3.5 w-3.5 transition-transform duration-200 ease-out ${
                                isExpanded ? "rotate-180" : ""
                              }`}
                            />
                          </button>
                        )}
                      </div>

                      {/* Smooth CSS grid accordion for statistical provenance */}
                      {hasDetails && (
                        <div
                          id={`step-detail-${stepNumber}`}
                          data-open={isExpanded ? "true" : "false"}
                          aria-hidden={!isExpanded}
                          className="accordion-shell"
                        >
                          <div className="accordion-inner">
                            <div className="rounded-[3px] border border-[#D8D3C9] bg-[#F7F5F0] px-3 py-2 space-y-1.5">
                              {filledItems.map((item, idx) => {
                                const provenance = getProvenanceLabel(item, multiplier);
                                return (
                                  <div
                                    key={`${item?.phrase ?? "item"}-${idx}`}
                                    className="flex flex-wrap items-center justify-between gap-2 text-xs"
                                  >
                                    <div className="flex flex-wrap items-center gap-2 min-w-0">
                                      <span className="font-medium text-[#111312]">
                                        &ldquo;{item?.phrase ?? ""}&rdquo;
                                      </span>
                                      <span className="font-mono font-medium text-[#9A6017] tabular-nums">
                                        {formatRange(item, multiplier)} | best:{" "}
                                        {formatBest(item, multiplier)}
                                      </span>
                                    </div>
                                    <div className="flex flex-wrap items-center gap-2.5 text-[#4B4F4C]">
                                      {provenance && (
                                        <span className="font-mono text-[11px]">
                                          {provenance}
                                        </span>
                                      )}
                                      <span className="font-mono text-[11px] font-medium tabular-nums text-[#16382C]">
                                        {formatPercent(item?.confidence)}
                                      </span>
                                    </div>
                                  </div>
                                );
                              })}
                              {filledItems.some((i) => i?.review_note) && (
                                <p className="pt-1 border-t border-[#D8D3C9] text-[11px] text-[#7E1F20]">
                                  {filledItems
                                    .filter((i) => i?.review_note)
                                    .map(
                                      (i) =>
                                        `${i?.ingredient_name ?? i?.phrase ?? "Item"}: ${i?.review_note}`
                                    )
                                    .join(" · ")}
                                </p>
                              )}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>
        </section>

        {/* Compact Ingredients Summary Table */}
        <section
          aria-labelledby="ingredients-heading"
          className="px-4 sm:px-5 pb-4 space-y-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3
              id="ingredients-heading"
              className="scroll-mt-16 text-sm font-medium text-[#111312]"
            >
              Ingredients summary{scaledAnchor ? ` (${scaledAnchor} base)` : ""}
            </h3>
            <span className="text-xs text-[#676B66]">
              Click a row to jump to its step
            </span>
          </div>

          <div className="overflow-x-auto rounded-[4px] border border-[#D8D3C9] bg-[#FFFFFF]">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#D8D3C9] bg-[#F3F1EC] text-[#4B4F4C]">
                  <th scope="col" className="py-2.5 px-3 font-medium whitespace-nowrap">
                    Ingredient
                  </th>
                  <th scope="col" className="py-2.5 px-3 font-medium whitespace-nowrap">
                    Original Phrase
                  </th>
                  <th scope="col" className="py-2.5 px-3 font-medium whitespace-nowrap text-right">
                    Predicted Range
                  </th>
                  <th scope="col" className="py-2.5 px-3 font-medium whitespace-nowrap text-right">
                    Best Estimate
                  </th>
                  <th scope="col" className="py-2.5 px-3 font-medium whitespace-nowrap text-right">
                    Confidence
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4DFD6]">
                {ingredients.map((item, ingIdx) => {
                  const safeName = item?.name?.trim() || "Ingredient";
                  const safePhrase = item?.original_phrase?.trim() || "";
                  const flagged = Boolean(item?.flag_for_review);
                  const linkedStep = findStepForIngredient(
                    recipe,
                    safeName,
                    item.distinct_phrases.length > 0
                      ? item.distinct_phrases
                      : safePhrase
                        ? [safePhrase]
                        : []
                  );
                  const statsNote =
                    item?.is_fixed && item.stats_low_g != null && item.stats_high_g != null
                      ? `stats ${formatNumber(scaleValue(item.stats_low_g, multiplier))}–${formatNumber(scaleValue(item.stats_high_g, multiplier))} ${item.unit || "g"}, n=${item.sample_size}`
                      : item?.stat_method && item.sample_size
                        ? `${item.stat_method}, n=${item.sample_size}`
                        : item?.stat_method ?? null;

                  return (
                    <tr
                      key={`${safeName}-${safePhrase}-${ingIdx}`}
                      onClick={linkedStep ? () => jumpToStep(linkedStep) : undefined}
                      onKeyDown={
                        linkedStep
                          ? (e) => {
                              if (e.key === "Enter" || e.key === " ") {
                                e.preventDefault();
                                jumpToStep(linkedStep);
                              }
                            }
                          : undefined
                      }
                      tabIndex={linkedStep ? 0 : undefined}
                      className={`transition-colors duration-150 hover:bg-[#F3F1EC] focus-visible:bg-[#F3F1EC] ${
                        linkedStep ? "cursor-pointer" : ""
                      } ${flagged ? "border-l-2 border-l-[#7E1F20] bg-[#FAF0EF]/60" : ""}`}
                    >
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          <span className="font-medium text-[#111312]">
                            {safeName}
                          </span>
                          {item.occurrences > 1 && (
                            <span
                              title={`Merged from ${item.occurrences} transcript mentions`}
                              className="inline-flex items-center rounded-[2px] border border-[#D8D3C9] bg-[#F3F1EC] px-1 py-0 font-mono text-[10px] font-medium text-[#4B4F4C] tabular-nums"
                            >
                              x{item.occurrences}
                            </span>
                          )}
                          {flagged && (
                            <span className="inline-flex items-center rounded-[2px] border border-[#DEB5B2] bg-[#FFFFFF] px-1.5 py-0.5 text-[10px] font-medium text-[#7E1F20]">
                              Verify
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-[#4B4F4C] max-w-[260px] break-words">
                        {safePhrase ? (
                          <span className="text-[#111312]">&ldquo;{safePhrase}&rdquo;</span>
                        ) : (
                          <span className="text-[#676B66]">-</span>
                        )}
                        {statsNote && (
                          <span className="block font-mono text-[10px] text-[#676B66]">
                            {statsNote}
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-mono tabular-nums text-right text-[#111312] whitespace-nowrap">
                        {formatRange(item, multiplier)}
                      </td>
                      <td className="py-2.5 px-3 font-mono tabular-nums text-right text-[#9A6017] font-medium whitespace-nowrap">
                        {item.low_g == null &&
                        item.best_g == null &&
                        item.high_g == null ? (
                          <span className="text-[#676B66]">-</span>
                        ) : (
                          formatBest(item, multiplier)
                        )}
                      </td>
                      <td
                        className={`py-2.5 px-3 font-mono tabular-nums text-right whitespace-nowrap font-medium ${
                          flagged ? "text-[#7E1F20]" : "text-[#16382C]"
                        }`}
                      >
                        {formatPercent(item?.confidence)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {/* Upgraded Print / Shopping List Export Footer */}
        {exportFooter}
      </div>

      {/* True Vector Print-Ready 1-Page Recipe Card (hidden on screen) */}
      <RecipePrintCard
        recipe={recipe}
        language={language}
        multiplier={multiplier}
      />

      {/* Minimal Raw JSON Modal for developers / judges */}
      {jsonModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="raw-json-title"
          className="print:hidden fixed inset-0 z-50 flex items-center justify-center bg-[#111312]/45 p-4"
          onClick={() => setJsonModalOpen(false)}
        >
          <div
            className="panel-enter w-full max-w-2xl max-h-[85vh] flex flex-col rounded-[4px] border border-[#CCC6BA] bg-[#FFFFFF] shadow-[0_12px_40px_rgba(17,19,18,0.16)] overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-[#D8D3C9] bg-[#EFEDE7]">
              <h3 id="raw-json-title" className="text-sm font-medium text-[#111312]">
                Raw recipe JSON ({multiplier}x)
              </h3>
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
              {rawJsonText}
            </pre>
            <div className="flex items-center justify-end gap-2 px-4 py-3 border-t border-[#D8D3C9] bg-[#FFFFFF]">
              <button
                type="button"
                onClick={() => void handleCopyRawJson()}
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
                onClick={handleDownloadRawJson}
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
