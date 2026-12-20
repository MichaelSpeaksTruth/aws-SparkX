"use client";

import { formatWeight, getStepText, scaleValue } from "@/lib/format";
import {
  aggregateIngredients,
  formatLanguageLabel,
  formatScaledRangeSafe,
} from "@/lib/formatRecipeExport";
import type {
  LanguageMode,
  RecipeResponse,
  ServingMultiplier,
} from "@/types/recipe";

interface RecipePrintCardProps {
  recipe: RecipeResponse;
  language: LanguageMode;
  multiplier: ServingMultiplier;
}

export function RecipePrintCard({
  recipe,
  language,
  multiplier,
}: RecipePrintCardProps) {
  const title = recipe.dish?.trim() || "Recipe";
  const ingredients = aggregateIngredients(recipe);
  const steps = Array.isArray(recipe.steps) ? recipe.steps : [];

  const anchorName = recipe.anchor?.ingredient?.trim() || "";
  const anchorWeight =
    typeof recipe.anchor?.weight_g === "number" &&
    Number.isFinite(recipe.anchor.weight_g)
      ? formatWeight(scaleValue(recipe.anchor.weight_g, multiplier), "g")
      : "";

  const metaParts: string[] = [
    `Scale: ${multiplier}x`,
    `Language: ${formatLanguageLabel(language)}`,
  ];
  if (anchorWeight && anchorName) {
    metaParts.push(`Base: ${anchorWeight} ${anchorName}`);
  }

  return (
    <article
      className="recipe-print-card hidden print:block"
      aria-label={`${title} printable recipe card`}
    >
      {/* Editorial Header */}
      <header className="print-header">
        <div className="print-header-top">
          <h1 className="print-title">{title}</h1>
          <span className="print-brand">Pinch to Gram</span>
        </div>
        <p className="print-meta">{metaParts.join("  |  ")}</p>
      </header>

      {/* Ingredients Table */}
      <section className="print-section">
        <h2 className="print-section-title">Ingredients</h2>
        <table className="print-table">
          <thead>
            <tr>
              <th scope="col">Ingredient</th>
              <th scope="col" className="print-col-right">
                Measured Range
              </th>
              <th scope="col">Note</th>
            </tr>
          </thead>
          <tbody>
            {ingredients.map((item, idx) => {
              if (!item || typeof item !== "object") return null;
              const name =
                typeof item.name === "string" && item.name.trim()
                  ? item.name.trim()
                  : "Ingredient";
              const rangeText = formatScaledRangeSafe(item, multiplier);
              const originalPhrase =
                typeof item.original_phrase === "string"
                  ? item.original_phrase.trim()
                  : "";
              const note = item.is_fixed
                ? originalPhrase
                  ? `"${originalPhrase}" (fixed pinch)`
                  : "fixed pinch"
                : originalPhrase
                  ? `"${originalPhrase}"`
                  : "";

              return (
                <tr key={`${name}-${idx}`} className="print-avoid-break">
                  <td className="print-ing-name">
                    {name}
                    {item.occurrences > 1 && (
                      <span className="print-mono"> (x{item.occurrences})</span>
                    )}
                  </td>
                  <td className="print-col-right print-mono">{rangeText}</td>
                  <td className="print-note">{note}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      {/* Numbered Cooking Steps */}
      <section className="print-section">
        <h2 className="print-section-title">Cooking Steps</h2>
        <ol className="print-steps">
          {steps.map((step, idx) => {
            if (!step || typeof step !== "object") return null;
            const text = getStepText(step, language)?.trim() || "";
            if (!text) return null;
            const num =
              typeof step.step_number === "number" &&
              Number.isFinite(step.step_number)
                ? step.step_number
                : idx + 1;
            const visualCue =
              typeof step.visual_cue === "string"
                ? step.visual_cue.trim()
                : "";

            return (
              <li key={num} className="print-step print-avoid-break">
                <span className="print-step-num">{num}.</span>
                <div className="print-step-body">
                  <p className="print-step-text">{text}</p>
                  {visualCue && (
                    <p className="print-step-cue">Cue: {visualCue}</p>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      {/* Subtle Hairline Footer */}
      <footer className="print-footer">
        <span>Pinch to Gram · Measured family recipe card</span>
        <span className="print-mono">{multiplier}x</span>
      </footer>
    </article>
  );
}
