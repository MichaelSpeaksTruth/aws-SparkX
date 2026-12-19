"use client";

import { AndaazWorkspace } from "@/components/AndaazWorkspace";

const INTEGRATIONS = [
  {
    name: "Amazon S3",
    role: "Presigned direct upload for raw cooking audio and video clips",
  },
  {
    name: "Amazon Transcribe",
    role: "Speech-to-text with Indic Whisper fallback for Hindi and Hinglish",
  },
  {
    name: "Strands Agents on Bedrock",
    role: "Dish and anchor detection, multimodal frame cues, and recipe composition",
  },
  {
    name: "Amazon DynamoDB",
    role: "Normalized ingredient weight stats and job status records",
  },
  {
    name: "AWS Step Functions",
    role: "Stage orchestration from upload through final JSON output",
  },
  {
    name: "Amazon API Gateway",
    role: "Exposes POST /upload-url and GET /recipe/:jobId",
  },
  {
    name: "AWS Lambda",
    role: "Deterministic Hinglish NLP extraction and schema validation",
  },
  {
    name: "AWS Amplify",
    role: "Hosts this Next.js web application",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-[#F3F1EC] text-[#111312] print:bg-white print:min-h-0">
      <main id="top" className="mx-auto max-w-[1360px] px-4 sm:px-6 pb-14 print:max-w-none print:px-0 print:pb-0">
        {/* Clean editorial opening with SparkX / Pinch to Gram branding mark */}
        <section className="pt-7 pb-5 flex flex-col sm:flex-row sm:items-end justify-between gap-4 print:hidden">
          <h1 className="ts-title text-2xl sm:text-[32px] font-medium leading-[1.14] text-[#111312] max-w-xl text-balance">
            Turn spoken family recipes into measured steps.
          </h1>
          <div className="flex flex-col sm:items-end gap-1.5 shrink-0">
            <div className="flex items-center gap-2.5 text-[#111312]">
              <span className="h-4 w-[2px] bg-[#16382C]" aria-hidden="true" />
              <span className="ts-title text-lg font-semibold tracking-tight leading-none">
                SparkX
              </span>
              <span className="text-[#C5BEB2]" aria-hidden="true">
                /
              </span>
              <span className="text-sm font-medium text-[#16382C] leading-none">
                Pinch to Gram
              </span>
            </div>
            <a
              href="#pipeline"
              className="text-xs font-medium text-[#4B4F4C] hover:text-[#16382C] underline decoration-[#C5BEB2] underline-offset-4 transition-colors whitespace-nowrap"
            >
              AWS pipeline
            </a>
          </div>
        </section>

        {/* Primary Product Surface: One Live Two-Column App Window */}
        <section aria-label="Pinch to Gram recipe converter workspace" className="pb-12 print:pb-0">
          <AndaazWorkspace />
        </section>

        {/* Quiet technical ledger for AWS pipeline services */}
        <section
          id="pipeline"
          aria-labelledby="integrations-heading"
          className="pt-9 border-t border-[#D8D3C9] grid grid-cols-1 lg:grid-cols-[minmax(200px,24%)_minmax(0,76%)] gap-6 print:hidden"
        >
          <div className="space-y-1">
            <h2
              id="integrations-heading"
              className="text-base font-medium text-[#111312]"
            >
              AWS pipeline
            </h2>
            <p className="text-sm text-[#4B4F4C] leading-relaxed">
              Services behind upload, transcription, imputation, and recipe output.
            </p>
          </div>

          <dl className="grid grid-cols-1 sm:grid-cols-2 border-t border-[#D8D3C9]">
            {INTEGRATIONS.map((item) => (
              <div
                key={item.name}
                className="py-3.5 sm:pr-6 border-b border-[#D8D3C9] flex flex-col gap-0.5"
              >
                <dt className="text-sm font-medium text-[#111312]">
                  {item.name}
                </dt>
                <dd className="text-xs text-[#4B4F4C] leading-relaxed">
                  {item.role}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </main>
    </div>
  );
}
