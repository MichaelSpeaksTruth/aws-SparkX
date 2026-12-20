"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  FileAudio,
  FileVideo,
  Loader2,
  Play,
  RotateCcw,
  Upload,
  X,
} from "lucide-react";
import { PIPELINE_STAGES } from "@/data/demoRecipe";
import {
  formatFileSize,
  isAcceptedMediaFile,
  isVideoFile,
} from "@/lib/format";
import type { RecipeStatus } from "@/types/recipe";

export type UploadPhase = "idle" | "requesting-url" | "uploading" | "polling";

interface UploadPanelProps {
  selectedFile: File | null;
  onSelectFile: (file: File | null) => void;
  onProcess: () => void;
  onLoadDemo: () => void;
  onRetry: () => void;
  pipelineStatus: RecipeStatus | null;
  uploadPhase: UploadPhase;
  isProcessing: boolean;
  isDemoActive: boolean;
  errorMessage: string | null;
  activeJobId: string | null;
}

const STAGE_ORDER: RecipeStatus[] = [
  "UPLOADED",
  "TRANSCRIBING",
  "DETECTING",
  "IMPUTING",
  "SAMPLING_FRAMES",
  "COMPOSING",
  "COMPLETED",
];

function getStageState(
  stageId: Exclude<RecipeStatus, "COMPLETED" | "FAILED">,
  currentStatus: RecipeStatus | null,
  isFailed: boolean
): "done" | "active" | "pending" | "failed" {
  if (!currentStatus) return "pending";
  if (currentStatus === "COMPLETED") return "done";
  const stageIdx = STAGE_ORDER.indexOf(stageId);
  if (isFailed) {
    return stageIdx === 0 ? "done" : stageIdx === 1 ? "failed" : "pending";
  }
  const currentIdx = STAGE_ORDER.indexOf(currentStatus);
  if (currentIdx > stageIdx) return "done";
  if (currentIdx === stageIdx) return "active";
  return "pending";
}

const MAX_MEDIA_DURATION_SEC = 25 * 60;
const DURATION_LIMIT_MESSAGE =
  "Request can't be approved as we currently can only analyse up to 25 min audio/video length.";

function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return hrs > 0 ? `${hrs}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`;
}

function probeMediaDuration(file: File): Promise<number | null> {
  return new Promise((resolve) => {
    const mediaEl = document.createElement(isVideoFile(file) ? "video" : "audio");
    const objectUrl = URL.createObjectURL(file);
    mediaEl.preload = "metadata";

    const cleanup = () => {
      mediaEl.onloadedmetadata = null;
      mediaEl.onerror = null;
      mediaEl.removeAttribute("src");
      URL.revokeObjectURL(objectUrl);
    };

    const timer = window.setTimeout(() => {
      cleanup();
      resolve(null);
    }, 5000);

    mediaEl.onloadedmetadata = () => {
      window.clearTimeout(timer);
      const duration = Number.isFinite(mediaEl.duration) ? mediaEl.duration : null;
      cleanup();
      resolve(duration);
    };

    mediaEl.onerror = () => {
      window.clearTimeout(timer);
      cleanup();
      resolve(null);
    };

    mediaEl.src = objectUrl;
  });
}

export function UploadPanel({
  selectedFile,
  onSelectFile,
  onProcess,
  onLoadDemo,
  onRetry,
  pipelineStatus,
  uploadPhase,
  isProcessing,
  isDemoActive,
  errorMessage,
  activeJobId,
}: UploadPanelProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [durationSec, setDurationSec] = useState<number | null>(null);
  const [isCheckingDuration, setIsCheckingDuration] = useState(false);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      setDurationSec(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [selectedFile]);

  function rejectOverDuration() {
    setFileError(DURATION_LIMIT_MESSAGE);
    setDurationSec(null);
    onSelectFile(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  async function handleIncomingFile(file: File | null | undefined) {
    if (!file) return;
    if (!isAcceptedMediaFile(file)) {
      setFileError(
        "Unsupported file type. Choose .mp4, .webm, .mp3, .wav, or .m4a."
      );
      if (inputRef.current) inputRef.current.value = "";
      return;
    }

    setFileError(null);
    setDurationSec(null);
    setIsCheckingDuration(true);
    const probed = await probeMediaDuration(file);
    setIsCheckingDuration(false);

    if (probed !== null && probed > MAX_MEDIA_DURATION_SEC) {
      rejectOverDuration();
      return;
    }

    setDurationSec(probed);
    onSelectFile(file);
  }

  function handlePreviewMetadata(e: React.SyntheticEvent<HTMLMediaElement>) {
    const duration = e.currentTarget.duration;
    if (!Number.isFinite(duration)) return;
    if (duration > MAX_MEDIA_DURATION_SEC) {
      rejectOverDuration();
      return;
    }
    setDurationSec(duration);
  }

  function handleProcessClick() {
    if (durationSec !== null && durationSec > MAX_MEDIA_DURATION_SEC) {
      rejectOverDuration();
      return;
    }
    onProcess();
  }

  function handleRemoveFile() {
    setFileError(null);
    setDurationSec(null);
    onSelectFile(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  const isFailed = pipelineStatus === "FAILED";
  const visibleError = fileError || errorMessage;

  const phaseLabel = isCheckingDuration
    ? "Checking length..."
    : uploadPhase === "requesting-url"
      ? "Requesting upload URL..."
      : uploadPhase === "uploading"
        ? "Uploading to S3..."
        : uploadPhase === "polling"
          ? "Processing..."
          : "Process Recipe";

  return (
    <div className="print:hidden flex flex-col gap-5 p-4 sm:p-5 border-b lg:border-b-0 lg:border-r border-[#D8D3C9] bg-[#F7F5F0]">
      {/* Media Upload Zone */}
      <section aria-labelledby="upload-heading" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5">
          <h2
            id="upload-heading"
            className="text-sm font-medium text-[#111312]"
          >
            Cooking media
          </h2>
          <span className="font-mono text-[11px] text-[#676B66]">
            .mp4 .webm .mp3 .wav .m4a
          </span>
        </div>

        <div className="relative">
          <input
            ref={inputRef}
            type="file"
            accept=".mp4,.webm,.mp3,.wav,.m4a,video/mp4,video/webm,audio/mpeg,audio/wav,audio/mp4"
            className="sr-only peer"
            id="media-file-input"
            aria-label="Upload cooking audio or video file"
            onChange={(e) => handleIncomingFile(e.target.files?.[0])}
          />

          {!selectedFile ? (
            <label
              htmlFor="media-file-input"
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                handleIncomingFile(e.dataTransfer.files?.[0]);
              }}
              className={`group flex flex-col items-center justify-center gap-2 rounded-[4px] border border-dashed px-4 py-6 text-center cursor-pointer transition-all duration-200 ease-out peer-focus-visible:outline-2 peer-focus-visible:outline-[#16382C] peer-focus-visible:outline-offset-2 ${
                isDragging
                  ? "border-[#16382C] bg-[#EAF0ED] scale-[1.01]"
                  : "border-[#BEB7AA] bg-[#FFFFFF] hover:border-[#16382C] hover:bg-[#FCFCFA]"
              }`}
            >
              <Upload
                className={`h-5 w-5 transition-all duration-200 ease-out ${
                  isDragging
                    ? "text-[#16382C] -translate-y-0.5"
                    : "text-[#4B4F4C] group-hover:text-[#16382C] group-hover:-translate-y-0.5"
                }`}
                strokeWidth={1.65}
              />
              <div className="space-y-0.5">
                <p className="text-sm font-medium text-[#111312]">
                  Drop audio or video here
                </p>
                <p className="text-xs text-[#676B66]">
                  or click / press Space to choose a file
                </p>
              </div>
            </label>
          ) : (
            <div className="panel-enter rounded-[4px] border border-[#CCC6BA] bg-[#FFFFFF] overflow-hidden">
              <div className="flex items-start justify-between gap-2 px-3 py-2.5 border-b border-[#D8D3C9]">
                <div className="flex items-start gap-2.5 min-w-0">
                  {isVideoFile(selectedFile) ? (
                    <FileVideo className="h-4 w-4 text-[#16382C] shrink-0 mt-0.5" />
                  ) : (
                    <FileAudio className="h-4 w-4 text-[#16382C] shrink-0 mt-0.5" />
                  )}
                  <div className="min-w-0">
                    <p
                      className="text-sm font-medium text-[#111312] truncate"
                      title={selectedFile.name}
                    >
                      {selectedFile.name}
                    </p>
                    <p className="font-mono text-xs text-[#676B66]">
                      {formatFileSize(selectedFile.size)}
                      {durationSec !== null ? ` · ${formatDuration(durationSec)}` : ""}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleRemoveFile}
                  disabled={isProcessing}
                  aria-label="Remove selected file"
                  className="p-1 rounded-[3px] text-[#4B4F4C] hover:text-[#111312] hover:bg-[#EFEDE7] disabled:opacity-40 transition-colors cursor-pointer"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {previewUrl && (
                <div className="bg-[#EFEDE7]/70 p-2">
                  {isVideoFile(selectedFile) ? (
                    <video
                      src={previewUrl}
                      controls
                      preload="metadata"
                      onLoadedMetadata={handlePreviewMetadata}
                      className="w-full max-h-48 rounded-[2px] bg-[#111312]"
                    />
                  ) : (
                    <audio
                      src={previewUrl}
                      controls
                      preload="metadata"
                      onLoadedMetadata={handlePreviewMetadata}
                      className="w-full h-10"
                    />
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Primary Actions */}
        <div className="flex flex-col sm:flex-row lg:flex-col xl:flex-row gap-2">
          <button
            type="button"
            onClick={handleProcessClick}
            disabled={!selectedFile || isProcessing || isCheckingDuration}
            className="flex-1 inline-flex h-[38px] items-center justify-center gap-2 rounded-[4px] bg-[#16382C] px-3.5 text-sm font-medium text-[#FFFFFF] hover:bg-[#0F281F] active:scale-[0.99] disabled:border disabled:border-[#CCC6BA] disabled:bg-[#E7E3DC] disabled:text-[#676B66] disabled:cursor-not-allowed transition-all duration-150 cursor-pointer"
          >
            {isProcessing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" strokeWidth={2} />
            )}
            <span>{phaseLabel}</span>
          </button>

          <button
            type="button"
            onClick={onLoadDemo}
            disabled={isProcessing}
            className={`inline-flex h-[38px] items-center justify-center gap-2 rounded-[4px] border px-3.5 text-sm font-medium transition-all duration-150 active:scale-[0.99] cursor-pointer disabled:opacity-40 ${
              isDemoActive
                ? "border-[#16382C]/45 bg-[#E8EFEA] text-[#16382C]"
                : "border-[#BEB7AA] bg-[#FFFFFF] text-[#111312] hover:border-[#16382C] hover:text-[#16382C]"
            }`}
          >
            <span>Load Demo Data</span>
          </button>
        </div>

        {/* Upload progress bar during direct PUT */}
        {uploadPhase === "uploading" && (
          <div className="space-y-1" aria-live="polite">
            <div className="flex items-center justify-between text-xs text-[#4B4F4C]">
              <span>Uploading directly to S3</span>
              <span className="font-mono">PUT</span>
            </div>
            <div className="h-1 w-full rounded-full bg-[#D8D3C9] overflow-hidden">
              <div className="h-full w-2/3 rounded-full bg-[#16382C] animate-pulse" />
            </div>
          </div>
        )}

        {/* Inline Error Message & Retry */}
        {visibleError && (
          <div
            role="alert"
            className="panel-enter rounded-[4px] border border-[#D8A9A9] bg-[#FCF1F1] px-3 py-2.5 text-xs text-[#7C1D1E] flex flex-col gap-2"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-[#7C1D1E]" />
              <p className="leading-relaxed">{visibleError}</p>
            </div>
            {errorMessage && selectedFile && !isProcessing && (
              <div className="flex items-center gap-2 pl-6">
                <button
                  type="button"
                  onClick={onRetry}
                  className="inline-flex items-center gap-1.5 rounded-[3px] border border-[#D8A9A9] bg-[#FFFFFF] px-2.5 py-1 text-xs font-medium text-[#111312] hover:border-[#16382C] transition-colors cursor-pointer"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Retry job</span>
                </button>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Pipeline Status Tracker */}
      <section
        aria-labelledby="pipeline-heading"
        className="flex flex-col gap-3 pt-4 border-t border-[#D8D3C9]"
      >
        <div className="flex items-center justify-between gap-2">
          <h2
            id="pipeline-heading"
            className="text-sm font-medium text-[#111312]"
          >
            Pipeline status
          </h2>
          {activeJobId && (
            <span
              className="font-mono text-[11px] text-[#676B66] truncate max-w-[165px]"
              title={activeJobId}
            >
              {activeJobId}
            </span>
          )}
        </div>

        <ol className="flex flex-col">
          {PIPELINE_STAGES.map((stage, index) => {
            const state = getStageState(stage.id, pipelineStatus, isFailed);
            const isLast = index === PIPELINE_STAGES.length - 1;
            return (
              <li key={stage.id} className="relative flex gap-3 pb-3 last:pb-0">
                {!isLast && (
                  <span
                    aria-hidden="true"
                    className={`absolute left-[9px] top-5 bottom-0 w-px transition-colors duration-300 ${
                      state === "done" ? "bg-[#16382C]/35" : "bg-[#D2CCC1]"
                    }`}
                  />
                )}
                <span
                  aria-hidden="true"
                  className={`relative z-10 mt-0.5 flex h-[19px] w-[19px] shrink-0 items-center justify-center rounded-full border transition-all duration-300 ease-out ${
                    state === "done"
                      ? "border-[#16382C] bg-[#16382C] text-[#FFFFFF]"
                      : state === "active"
                        ? "border-[#9A6017] bg-[#F8F1E3] text-[#9A6017]"
                        : state === "failed"
                          ? "border-[#7E1F20] bg-[#FAF0EF] text-[#7E1F20]"
                          : "border-[#BEB7AA] bg-[#FFFFFF] text-[#676B66]"
                  }`}
                >
                  {state === "done" ? (
                    <Check className="h-3 w-3" strokeWidth={2.5} />
                  ) : state === "active" ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : state === "failed" ? (
                    <X className="h-3 w-3" strokeWidth={2.25} />
                  ) : (
                    <span className="h-1.5 w-1.5 rounded-full bg-[#C5BEB2]" />
                  )}
                </span>
                <div className="min-w-0 leading-tight">
                  <p
                    className={`text-sm ${
                      state === "done" || state === "active"
                        ? "text-[#111312] font-medium"
                        : state === "failed"
                          ? "text-[#7E1F20] font-medium"
                          : "text-[#4B4F4C]"
                    }`}
                  >
                    {stage.label}
                  </p>
                  {stage.detail && (
                    <p className="mt-0.5 text-xs text-[#676B66]">
                      {stage.detail}
                    </p>
                  )}
                </div>
              </li>
            );
          })}
        </ol>

        <div className="mt-1 flex items-center justify-between text-xs text-[#4B4F4C] pt-2.5 border-t border-[#D8D3C9]">
          <span>Status</span>
          <span
            className={`font-mono font-medium ${
              pipelineStatus === "COMPLETED"
                ? "text-[#16382C]"
                : pipelineStatus === "FAILED"
                  ? "text-[#7E1F20]"
                  : "text-[#111312]"
            }`}
          >
            {pipelineStatus ?? "IDLE"}
          </span>
        </div>
      </section>
    </div>
  );
}
