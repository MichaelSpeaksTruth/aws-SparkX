# Feature Update

## Current Pipeline Capabilities

- Converts a transcript string or timestamped sentence objects into a validated ML request.
- Offers a validated structured LLM extractor with injectable model callers and a visible regex fallback.
- Identifies all 29 ML statistics dishes before generic dish terms and uses their configured anchor ingredients.
- Loads the ML branch's vendored canonical ingredient aliases and supports explicit NLP dish-name variants.
- Recognizes Roman and Devanagari Hindi, normalizes Unicode with NFC, and preserves original transcript wording.
- Extracts canonical ingredient names, exact quantities, vague quantities, raw phrases, contexts, and timestamps.
- Preserves every ingredient addition as a distinct occurrence, even when the same ingredient is added multiple times; each vague occurrence receives its own ML request ID.
- Sends each vague item with both its ingredient name and a normalized `vague_word` plus ML category.
- Supports grams, kilograms, cups, tablespoons, teaspoons, katoris, glasses, and known piece sizes.
- Treats unsized spoon measurements such as "chammach" as vague instead of inventing grams.
- Uses density-based conversion for supported volume units and warns about implausible or estimated weights.
- Preserves repeated additions as distinct occurrences rather than merging their quantities.
- Keeps an ingredient-specific anchor and marks count-based anchors as estimated.
- Carries ordered cooking steps and sensory/timing cues into the final recipe.
- Preserves the original transcript lines and replaces grounded vague phrases in those lines with compact resolved ranges.
- Validates ML requests, ML responses, and final recipes against JSON Schema contracts.
- Provides a mock ML response adapter and labelled end-to-end evaluation cases.

## Safety and Traceability

- Exact quantities come only from recognizable transcript quantities.
- Unclear, unrecognized, or implausible quantities are sent to the ML step or flagged as unresolved.
- Original wording is retained for known and vague ingredient entries.
- Missing model results remain visible as `amount unresolved` and are marked for user review.
- Plain-text transcripts use `0.0` timestamps because no reliable timing information exists.
- Matches the ML vague lookup's percentile labels: low/p25, mid/p50, high/p75, fixed 0.5 g for "chutki bhar", and texture-only terms without numeric amounts.

## Known Limits

- The regex fallback may miss unseen Hinglish, spelling, and conversational variants.
- The Bedrock adapter in this repo is legacy optional code. The final live deployment replaced Amazon Bedrock with Groq.
- The mock ML ranges are placeholders until real recipe statistics or an ML endpoint are available.
