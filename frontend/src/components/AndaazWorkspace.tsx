"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  DEMO_GAJAR_HALWA,
  DEMO_REFINED_GAJAR_HALWA,
} from "@/data/demoRecipe";
import {
  fetchRecipeJob,
  requestUploadUrl,
  uploadFileToPresignedUrl,
} from "@/lib/api";
import {
  buildFallbackRefinedRecipe,
  readCachedRefinement,
  refineRecipe,
} from "@/lib/refineRecipe";
import { RecipeOutput } from "@/components/RecipeOutput";
import { UploadPanel, type UploadPhase } from "@/components/UploadPanel";
import type {
  LanguageMode,
  RecipeResponse,
  RecipeStatus,
  RefinedRecipe,
  RefinementStatus,
  ServingMultiplier,
} from "@/types/recipe";

const LANGUAGES: { id: LanguageMode; label: string }[] = [
  { id: "hinglish", label: "Hinglish" },
  { id: "english", label: "English" },
  { id: "hindi", label: "Hindi" },
];

const POLL_INTERVAL_MS = 3000;

interface RefinementMeta {
  model?: string;
  refinedAt?: string;
  fallbackReason?: string;
}

export function AndaazWorkspace() {
  const [language, setLanguage] = useState<LanguageMode>("hinglish");
  const [multiplier, setMultiplier] = useState<ServingMultiplier>(1);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [pipelineStatus, setPipelineStatus] = useState<RecipeStatus | null>(null);
  const [uploadPhase, setUploadPhase] = useState<UploadPhase>("idle");
  const [rawRecipe, setRawRecipe] = useState<RecipeResponse | null>(null);
  const [refinedRecipe, setRefinedRecipe] = useState<RefinedRecipe | null>(null);
  const [refinementStatus, setRefinementStatus] =
    useState<RefinementStatus>("idle");
  const [refinementMeta, setRefinementMeta] = useState<RefinementMeta>({});
  const [isDemoActive, setIsDemoActive] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  const pollTimerRef = useRef<number | null>(null);
  const refineAbortRef = useRef<AbortController | null>(null);
  const refineRequestIdRef = useRef(0);
  const mountedRef = useRef(true);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current !== null) {
      window.clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const cancelRefinement = useCallback(() => {
    refineRequestIdRef.current += 1;
    if (refineAbortRef.current) {
      refineAbortRef.current.abort();
      refineAbortRef.current = null;
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      stopPolling();
      cancelRefinement();
    };
  }, [cancelRefinement, stopPolling]);

  const runRefinement = useCallback(
    async (source: RecipeResponse, forceRefresh = false) => {
      cancelRefinement();
      const requestId = refineRequestIdRef.current;
      const controller = new AbortController();
      refineAbortRef.current = controller;

      setRefinementStatus("refining");
      setRefinementMeta({});

      try {
        const result = await refineRecipe(source, {
          forceRefresh,
          signal: controller.signal,
        });
        if (!mountedRef.current || refineRequestIdRef.current !== requestId) {
          return;
        }
        setRefinedRecipe(result.recipe);
        setRefinementStatus(result.status);
        setRefinementMeta({
          model: result.model,
          refinedAt: result.refinedAt,
          fallbackReason: result.fallbackReason,
        });
      } catch (err) {
        if (
          controller.signal.aborted ||
          !mountedRef.current ||
          refineRequestIdRef.current !== requestId
        ) {
          return;
        }
        setRefinedRecipe((prev) => prev ?? buildFallbackRefinedRecipe(source));
        setRefinementStatus("raw_fallback");
        setRefinementMeta({
          fallbackReason:
            err instanceof Error ? err.message : "Refinement failed.",
        });
      } finally {
        if (refineAbortRef.current === controller) {
          refineAbortRef.current = null;
        }
      }
    },
    [cancelRefinement]
  );

  const handleLoadDemo = useCallback(() => {
    stopPolling();
    cancelRefinement();
    setErrorMessage(null);
    setUploadPhase("idle");
    setActiveJobId(DEMO_GAJAR_HALWA.jobId);
    setPipelineStatus("COMPLETED");
    setRawRecipe(DEMO_GAJAR_HALWA);
    setIsDemoActive(true);

    const cached = readCachedRefinement(DEMO_GAJAR_HALWA.jobId);
    if (cached) {
      setRefinedRecipe(cached.recipe);
      setRefinementStatus("cached");
      setRefinementMeta({
        model: cached.model,
        refinedAt: cached.refinedAt,
      });
    } else {
      setRefinedRecipe(DEMO_REFINED_GAJAR_HALWA);
      setRefinementStatus("demo");
      setRefinementMeta({});
    }
  }, [cancelRefinement, stopPolling]);

  const handleRerefine = useCallback(() => {
    if (!rawRecipe || refinementStatus === "refining") return;
    void runRefinement(rawRecipe, true);
  }, [rawRecipe, refinementStatus, runRefinement]);

  const pollJob = useCallback(
    async (jobId: string) => {
      if (!mountedRef.current) return;
      try {
        const result = await fetchRecipeJob(jobId);
        if (!mountedRef.current) return;

        setPipelineStatus(result.status);
        setIsDemoActive(false);

        if (result.status === "COMPLETED") {
          setRawRecipe(result);
          setRefinedRecipe(null);
          setUploadPhase("idle");
          stopPolling();
          void runRefinement(result, false);
          return;
        }

        if (result.status === "FAILED") {
          setErrorMessage(
            result.error ||
              "Recipe processing failed in the AWS pipeline. Check Step Functions execution logs and retry."
          );
          setUploadPhase("idle");
          stopPolling();
          return;
        }

        pollTimerRef.current = window.setTimeout(() => {
          void pollJob(jobId);
        }, POLL_INTERVAL_MS);
      } catch (err) {
        if (!mountedRef.current) return;
        const msg =
          err instanceof Error
            ? err.message
            : "Could not reach the recipe status endpoint.";
        setErrorMessage(msg);
        setPipelineStatus("FAILED");
        setUploadPhase("idle");
        stopPolling();
      }
    },
    [runRefinement, stopPolling]
  );

  const handleProcess = useCallback(async () => {
    if (!selectedFile) return;
    stopPolling();
    cancelRefinement();
    setErrorMessage(null);
    setIsDemoActive(false);
    setRawRecipe(null);
    setRefinedRecipe(null);
    setRefinementStatus("idle");
    setRefinementMeta({});
    setPipelineStatus(null);
    setUploadPhase("requesting-url");

    try {
      const { jobId, uploadUrl } = await requestUploadUrl(selectedFile);
      if (!mountedRef.current) return;

      setActiveJobId(jobId);
      setUploadPhase("uploading");

      await uploadFileToPresignedUrl(uploadUrl, selectedFile);
      if (!mountedRef.current) return;

      setPipelineStatus("UPLOADED");
      setUploadPhase("polling");

      pollTimerRef.current = window.setTimeout(() => {
        void pollJob(jobId);
      }, POLL_INTERVAL_MS);
    } catch (err) {
      if (!mountedRef.current) return;
      const msg =
        err instanceof Error
          ? err.message
          : "Upload failed before processing could start.";
      setErrorMessage(msg);
      setUploadPhase("idle");
      setPipelineStatus((prev) => (prev ? "FAILED" : null));
    }
  }, [cancelRefinement, pollJob, selectedFile, stopPolling]);

  const handleSelectFile = useCallback(
    (file: File | null) => {
      stopPolling();
      setSelectedFile(file);
      setErrorMessage(null);
      setUploadPhase("idle");
      if (!file && !isDemoActive) {
        setPipelineStatus(null);
        setActiveJobId(null);
      }
    },
    [isDemoActive, stopPolling]
  );

  const handleClearRecipe = useCallback(() => {
    stopPolling();
    cancelRefinement();
    setRawRecipe(null);
    setRefinedRecipe(null);
    setRefinementStatus("idle");
    setRefinementMeta({});
    setIsDemoActive(false);
    setErrorMessage(null);
    setUploadPhase("idle");
    setMultiplier(1);
    if (!selectedFile) {
      setPipelineStatus(null);
      setActiveJobId(null);
    }
  }, [cancelRefinement, selectedFile, stopPolling]);

  const activeLangIndex = LANGUAGES.findIndex((l) => l.id === language);

  function handleLanguageKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const delta = e.key === "ArrowRight" ? 1 : -1;
    const nextIdx =
      (activeLangIndex + delta + LANGUAGES.length) % LANGUAGES.length;
    setLanguage(LANGUAGES[nextIdx].id);
  }

  const isProcessing = uploadPhase !== "idle";

  return (
    <div
      id="workspace"
      className="w-full rounded-[4px] border border-[#CCC6BA] border-t-2 border-t-[#16382C] bg-[#FFFFFF] shadow-[0_1px_3px_rgba(17,19,18,0.05),0_10px_28px_rgba(17,19,18,0.03)] overflow-clip print:border-0 print:shadow-none print:rounded-none print:overflow-visible"
    >
      {/* Minimal Sticky Top Bar inside the app window */}
      <div className="print:hidden sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 px-4 sm:px-5 py-3 border-b border-[#D8D3C9] bg-[#EFEDE7]/95 backdrop-blur-sm">
        <div className="flex items-baseline gap-2.5 min-w-0">
          <span className="ts-title text-[15px] font-semibold tracking-tight text-[#111312]">
            Pinch to Gram
          </span>
          <span className="text-xs text-[#4B4F4C] truncate">
            Structured Recipe Pipeline
          </span>
        </div>

        {/* Language Toggle Pill with smooth sliding obsidian thumb */}
        <div
          role="radiogroup"
          aria-label="Recipe language"
          onKeyDown={handleLanguageKeyDown}
          className="relative grid grid-cols-3 rounded-[4px] border border-[#C7C0B3] bg-[#E5E1D9] p-0.5 min-w-[216px]"
        >
          <span
            aria-hidden="true"
            className="segmented-thumb pointer-events-none absolute top-0.5 bottom-0.5 left-0.5 w-[calc((100%-4px)/3)] rounded-[2px] bg-[#111312]"
            style={{
              transform: `translateX(${activeLangIndex * 100}%)`,
            }}
          />
          {LANGUAGES.map((lang) => {
            const active = language === lang.id;
            return (
              <button
                key={lang.id}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setLanguage(lang.id)}
                className={`relative z-10 rounded-[2px] px-2.5 py-1.5 text-xs font-medium text-center transition-colors duration-200 cursor-pointer ${
                  active
                    ? "text-[#FFFFFF]"
                    : "text-[#3D413E] hover:text-[#111312]"
                }`}
              >
                {lang.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Two-Column Split Screen (38% / 62% on desktop, stacked on mobile) */}
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(310px,38%)_minmax(0,62%)] print:block">
        <UploadPanel
          selectedFile={selectedFile}
          onSelectFile={handleSelectFile}
          onProcess={() => void handleProcess()}
          onLoadDemo={handleLoadDemo}
          onRetry={() => void handleProcess()}
          pipelineStatus={pipelineStatus}
          uploadPhase={uploadPhase}
          isProcessing={isProcessing}
          isDemoActive={isDemoActive}
          errorMessage={errorMessage}
          activeJobId={activeJobId}
        />
        <RecipeOutput
          rawRecipe={rawRecipe}
          refinedRecipe={refinedRecipe}
          refinementStatus={refinementStatus}
          refinementModel={refinementMeta.model}
          fallbackReason={refinementMeta.fallbackReason}
          language={language}
          multiplier={multiplier}
          onMultiplierChange={setMultiplier}
          onLoadDemo={handleLoadDemo}
          onRerefine={handleRerefine}
          onClear={handleClearRecipe}
          isDemoActive={isDemoActive}
        />
      </div>
    </div>
  );
}
