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
    <div className="min-h-screen bg-[#F3F1EC] text-[#111312]">
      <main id="top" className="mx-auto max-w-[1360px] px-4 sm:px-6 pb-14">
        {/* Direct, plain-language opening */}
        <section className="pt-7 pb-5 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div className="max-w-2xl space-y-1.5">
            <h1 className="ts-title text-2xl sm:text-[32px] font-medium leading-[1.14] text-[#111312] text-balance">
              Turn spoken family recipes into measured steps.
            </h1>
            <p className="text-[15px] text-[#4B4F4C] leading-relaxed">
              Upload a cooking audio or video clip to get a timestamped transcript with phrases like &ldquo;thoda sa ghee&rdquo; and &ldquo;andaaz se cheeni&rdquo; filled in with gram ranges, confidence scores, and visual cues.
            </p>
          </div>
          <a
            href="#pipeline"
            className="text-sm font-medium text-[#16382C] hover:text-[#9A6017] underline decoration-[#C5BEB2] underline-offset-4 transition-colors whitespace-nowrap self-start sm:self-end pb-0.5"
          >
            AWS pipeline
          </a>
        </section>

        {/* Primary Product Surface: One Live Two-Column App Window */}
        <section aria-label="Andaaz Se recipe converter workspace" className="pb-12">
          <AndaazWorkspace />
        </section>

        {/* Quiet technical ledger for AWS pipeline services */}
        <section
          id="pipeline"
          aria-labelledby="integrations-heading"
          className="pt-9 border-t border-[#D8D3C9] grid grid-cols-1 lg:grid-cols-[minmax(200px,24%)_minmax(0,76%)] gap-6"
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
