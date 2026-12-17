# Feature Update

## Current Pipeline Capabilities

- Converts a transcript string or timestamped sentence objects into a validated ML request.
- Identifies the supported dishes and their anchor ingredients, including Gajar Ka Halwa and Aloo Sabzi.
- Recognizes Roman and Devanagari Hindi, normalizes Unicode with NFC, and preserves original transcript wording.
- Extracts canonical ingredient names, exact quantities, vague quantities, raw phrases, contexts, and timestamps.
- Supports grams, kilograms, cups, tablespoons, teaspoons, katoris, glasses, and known piece sizes.
- Treats unsized spoon measurements such as "chammach" as vague instead of inventing grams.
- Uses density-based conversion for supported volume units and warns about implausible or estimated weights.
- Removes duplicate ingredient mentions while preserving the strongest vague level.
- Keeps an ingredient-specific anchor and marks count-based anchors as estimated.
- Carries ordered cooking steps and sensory/timing cues into the final recipe.
- Replaces vague cook wording in step text with the resolved ML display value without losing the original phrase.
- Validates ML requests, ML responses, and final recipes against JSON Schema contracts.
- Provides a mock ML response adapter and labelled end-to-end evaluation cases.

## Safety and Traceability

- Exact quantities come only from recognizable transcript quantities.
- Unclear, unrecognized, or implausible quantities are sent to the ML step or flagged as unresolved.
- Original wording is retained for known and vague ingredient entries.
- Missing model results remain visible as `amount unresolved` and are marked for user review.
- Plain-text transcripts use `0.0` timestamps because no reliable timing information exists.

## Known Limits

- Rule-based extraction may miss unseen Hinglish, spelling, and conversational variants.
- Real AWS/Bedrock structured extraction is deployment work, not required by the local mock pipeline.
- The mock ML ranges are placeholders until real recipe statistics or an ML endpoint are available.
