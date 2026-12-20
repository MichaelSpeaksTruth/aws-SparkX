"use client";

import {
  formatLanguageLabel,
  formatRefinedIngredientQuantity,
  formatScaleFactorLabel,
  formatScaledServings,
  getLocalizedValue,
  scaleStepMassQuantities,
} from "@/lib/formatRecipeExport";
import type { LanguageMode, RefinedRecipe } from "@/types/recipe";

interface RecipePrintCardProps {
  recipe: RefinedRecipe;
  language: LanguageMode;
  scale: number;
  scaleSourceName?: string | null;
}

const SECTION_LABELS: Record<
  LanguageMode,
  {
    ingredients: string;
    ingredientCol: string;
    qtyCol: string;
    noteCol: string;
    steps: string;
    tips: string;
    cue: string;
    optional: string;
  }
> = {
  hinglish: {
    ingredients: "Ingredients",
    ingredientCol: "Ingredient",
    qtyCol: "Quantity",
    noteCol: "Note",
    steps: "Cooking Steps",
    tips: "Chef Tips",
    cue: "Visual cue",
    optional: "optional",
  },
  english: {
    ingredients: "Ingredients",
    ingredientCol: "Ingredient",
    qtyCol: "Quantity",
    noteCol: "Note",
    steps: "Cooking Steps",
    tips: "Chef Tips",
    cue: "Visual cue",
    optional: "optional",
  },
  hindi: {
    ingredients: "सामग्री",
    ingredientCol: "सामग्री",
    qtyCol: "मात्रा",
    noteCol: "टिप्पणी",
    steps: "बनाने की विधि",
    tips: "शेफ़ टिप्स",
    cue: "दृश्य संकेत",
    optional: "वैकल्पिक",
  },
};

export function RecipePrintCard({
  recipe,
  language,
  scale,
  scaleSourceName,
}: RecipePrintCardProps) {
  const labels = SECTION_LABELS[language];
  const title = getLocalizedValue(recipe.title, language) || "Recipe";
  const ingredients = Array.isArray(recipe.ingredients) ? recipe.ingredients : [];
  const steps =
    recipe.steps_by_language[language] ??
    recipe.steps_by_language.hinglish ??
    [];
  const tips = recipe.chef_tips?.[language] ?? recipe.chef_tips?.hinglish ?? [];
  const servings = formatScaledServings(recipe.servings_base, scale);
  const scaleLabel = formatScaleFactorLabel(scale);

  const metaParts: string[] = [
    scaleSourceName
      ? `Scale: ${scaleLabel} (from ${scaleSourceName})`
      : `Scale: ${scaleLabel}`,
    `Language: ${formatLanguageLabel(language)}`,
  ];
  if (servings) metaParts.push(`Serves: ${servings}`);
  if (
    typeof recipe.prep_time_min === "number" &&
    Number.isFinite(recipe.prep_time_min)
  ) {
    metaParts.push(`Prep: ${recipe.prep_time_min} min`);
  }
  if (
    typeof recipe.cook_time_min === "number" &&
    Number.isFinite(recipe.cook_time_min)
  ) {
    metaParts.push(`Cook: ${recipe.cook_time_min} min`);
  }

  return (
    <article
      lang={language === "hindi" ? "hi" : "en"}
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
      {ingredients.length > 0 && (
        <section className="print-section">
          <h2 className="print-section-title">{labels.ingredients}</h2>
          <table className="print-table">
            <thead>
              <tr>
                <th scope="col">{labels.ingredientCol}</th>
                <th scope="col" className="print-col-right">
                  {labels.qtyCol}
                </th>
                <th scope="col">{labels.noteCol}</th>
              </tr>
            </thead>
            <tbody>
              {ingredients.map((item, idx) => {
                const name = getLocalizedValue(item.name, language) || "Ingredient";
                const qty = formatRefinedIngredientQuantity(item, scale);
                const note = getLocalizedValue(item.note, language);
                return (
                  <tr key={item.id || `${name}-${idx}`} className="print-avoid-break">
                    <td className="print-ing-name">
                      {name}
                      {item.is_optional ? ` (${labels.optional})` : ""}
                    </td>
                    <td className="print-col-right print-mono">{qty}</td>
                    <td className="print-note">{note}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      )}

      {/* Numbered Cooking Steps */}
      <section className="print-section">
        <h2 className="print-section-title">{labels.steps}</h2>
        <ol className="print-steps">
          {steps.map((step, idx) => {
            const rawText = step.text?.trim() || "";
            if (!rawText) return null;
            const text = scaleStepMassQuantities(rawText, scale);
            const num =
              typeof step.order === "number" && Number.isFinite(step.order)
                ? step.order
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
                    <p className="print-step-cue">
                      {labels.cue}: {visualCue}
                    </p>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      {/* Chef Tips */}
      {tips.length > 0 && (
        <section className="print-section print-avoid-break">
          <h2 className="print-section-title">{labels.tips}</h2>
          <ul className="print-tips">
            {tips.map((tip, idx) => (
              <li key={idx}>{tip}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Subtle Hairline Footer */}
      <footer className="print-footer">
        <span>Pinch to Gram · Measured family recipe card</span>
        <span className="print-mono">{scaleLabel}</span>
      </footer>
    </article>
  );
}
