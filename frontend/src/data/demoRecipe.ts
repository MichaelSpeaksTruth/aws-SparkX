import type { PipelineStageDef, RecipeResponse } from "@/types/recipe";

export const PIPELINE_STAGES: PipelineStageDef[] = [
  {
    id: "UPLOADED",
    label: "Uploaded to S3",
    detail: "Presigned PUT completed",
  },
  {
    id: "TRANSCRIBING",
    label: "Transcribing audio",
    detail: "Amazon Transcribe / Indic Whisper",
  },
  {
    id: "DETECTING",
    label: "Detecting dish and anchor weight",
    detail: "Strands Agents on Bedrock",
  },
  {
    id: "IMPUTING",
    label: "Imputing vague quantities",
    detail: "DynamoDB normalized stats",
  },
  {
    id: "SAMPLING_FRAMES",
    label: "Sampling visual cues",
    detail: "Multimodal frame checks",
  },
  {
    id: "COMPOSING",
    label: "Composing final recipe",
    detail: "JSON schema assembly",
  },
];

export const DEMO_GAJAR_HALWA: RecipeResponse = {
  jobId: "demo-gajar-halwa-1kg",
  status: "COMPLETED",
  dish: "Gajar ka Halwa",
  anchor: {
    ingredient: "Gajar",
    weight_g: 1000,
  },
  ingredients: [
    {
      name: "Gajar",
      original_phrase: "1 kg gajar",
      low_g: 1000,
      best_g: 1000,
      high_g: 1000,
      unit: "g",
      confidence: 0.99,
      flag_for_review: false,
      stat_method: "explicit anchor",
    },
    {
      name: "Ghee",
      original_phrase: "thoda sa ghee",
      low_g: 41,
      best_g: 41,
      high_g: 90,
      unit: "g",
      confidence: 0.86,
      flag_for_review: false,
      stat_method: "p25",
      sample_size: 19,
    },
    {
      name: "Doodh",
      original_phrase: "doodh",
      low_g: 900,
      best_g: 1058,
      high_g: 1455,
      unit: "g",
      confidence: 0.88,
      flag_for_review: false,
      stat_method: "median",
      sample_size: 19,
    },
    {
      name: "Cheeni",
      original_phrase: "andaaz se cheeni",
      low_g: 150,
      best_g: 210,
      high_g: 300,
      unit: "g",
      confidence: 0.89,
      flag_for_review: false,
      stat_method: "median",
      sample_size: 20,
    },
    {
      name: "Elaichi",
      original_phrase: "chutki bhar elaichi",
      low_g: 0.5,
      best_g: 0.5,
      high_g: 0.5,
      unit: "g",
      confidence: 0.84,
      flag_for_review: false,
      stat_method: "fixed pinch",
      sample_size: 14,
      is_fixed: true,
      stats_low_g: 1.6,
      stats_high_g: 2.3,
    },
    {
      name: "Kaju",
      original_phrase: "kaju",
      low_g: 17,
      best_g: 17,
      high_g: 28,
      unit: "g",
      confidence: 0.58,
      flag_for_review: true,
      stat_method: "p25",
      sample_size: 6,
      review_note: "Small sample (n=6 recipes). Confirm handful size.",
    },
    {
      name: "Kishmish",
      original_phrase: "kishmish",
      low_g: 19,
      best_g: 26,
      high_g: 36,
      unit: "g",
      confidence: 0.56,
      flag_for_review: true,
      stat_method: "median",
      sample_size: 6,
      review_note: "Small sample (n=6 recipes). Adjust to taste.",
    },
  ],
  steps: [
    {
      step_number: 1,
      timestamp: "00:18",
      text_hinglish:
        "Ek kilo laal gajar achhe se dhoke kaddukas kar lo, zyada patla nahi.",
      text_english:
        "Wash one kilo of red carrots well and grate them, not too fine.",
      text_hindi:
        "एक किलो लाल गाजर अच्छे से धोकर कद्दूकस कर लो, ज़्यादा पतला नहीं।",
      visual_cue: "Grated carrots loosely heaped in a steel thali",
      filled_items: [],
    },
    {
      step_number: 2,
      timestamp: "01:14",
      text_hinglish:
        "Bhaari kadhai mein thoda sa ghee garam karo aur gajar daal ke dheemi aanch par bhoono.",
      text_english:
        "Warm a little ghee in a heavy kadhai, add the carrots, and roast on low heat.",
      text_hindi:
        "भारी कड़ाही में थोड़ा सा घी गर्म करो और गाजर डालकर धीमी आंच पर भूनो।",
      visual_cue: "Carrots glossy and soft after light roasting",
      filled_items: [
        {
          phrase: "thoda sa ghee",
          ingredient_name: "Ghee",
          low_g: 41,
          best_g: 41,
          high_g: 90,
          unit: "g",
          confidence: 0.86,
          flag_for_review: false,
          stat_method: "p25",
          sample_size: 19,
        },
      ],
    },
    {
      step_number: 3,
      timestamp: "03:05",
      text_hinglish:
        "Ab doodh daal ke khula pakne do aur beech-beech mein chalate raho jab tak gaadha na ho jaaye.",
      text_english:
        "Pour in the milk and simmer uncovered, stirring now and then until it thickens.",
      text_hindi:
        "अब दूध डालकर खुला पकने दो और बीच-बीच में चलाते रहो जब तक गाढ़ा न हो जाए।",
      visual_cue: "Milk mostly absorbed, fine bubbles around the edge",
      filled_items: [
        {
          phrase: "doodh",
          ingredient_name: "Doodh",
          low_g: 900,
          best_g: 1058,
          high_g: 1455,
          unit: "g",
          confidence: 0.88,
          flag_for_review: false,
          stat_method: "median",
          sample_size: 19,
        },
      ],
    },
    {
      step_number: 4,
      timestamp: "05:42",
      text_hinglish:
        "Jab doodh kam ho jaaye tab andaaz se cheeni daalo aur achhe se mila lo.",
      text_english:
        "Once the milk reduces, add sugar by eye and stir until dissolved.",
      text_hindi:
        "जब दूध कम हो जाए तब अंदाज़ से चीनी डालो और अच्छे से मिला लो।",
      visual_cue: "Mixture turns deeper red and glossy as sugar melts",
      filled_items: [
        {
          phrase: "andaaz se cheeni",
          ingredient_name: "Cheeni",
          low_g: 150,
          best_g: 210,
          high_g: 300,
          unit: "g",
          confidence: 0.89,
          flag_for_review: false,
          stat_method: "median",
          sample_size: 20,
        },
      ],
    },
    {
      step_number: 5,
      timestamp: "07:10",
      text_hinglish:
        "Upar se chutki bhar elaichi powder daalo, khushboo aane tak 2 minute chalao.",
      text_english:
        "Sprinkle in a pinch of cardamom powder and stir for two minutes until fragrant.",
      text_hindi:
        "ऊपर से चुटकी भर इलायची पाउडर डालो, खुशबू आने तक 2 मिनट चलाओ।",
      visual_cue: null,
      filled_items: [
        {
          phrase: "chutki bhar elaichi",
          ingredient_name: "Elaichi",
          low_g: 0.5,
          best_g: 0.5,
          high_g: 0.5,
          unit: "g",
          confidence: 0.84,
          flag_for_review: false,
          stat_method: "fixed pinch",
          sample_size: 14,
          is_fixed: true,
          stats_low_g: 1.6,
          stats_high_g: 2.3,
        },
      ],
    },
    {
      step_number: 6,
      timestamp: "08:26",
      text_hinglish:
        "Aakhir mein kaju aur kishmish daal ke mila do aur garam serve karo.",
      text_english:
        "Finish by folding in the cashews and raisins, then serve warm.",
      text_hindi:
        "आख़िर में काजू और किशमिश डालकर मिला दो और गरम परोसो।",
      visual_cue: "Halwa leaves the sides cleanly, raisins lightly plumped",
      filled_items: [
        {
          phrase: "kaju",
          ingredient_name: "Kaju",
          low_g: 17,
          best_g: 17,
          high_g: 28,
          unit: "g",
          confidence: 0.58,
          flag_for_review: true,
          stat_method: "p25",
          sample_size: 6,
          review_note: "Small sample (n=6 recipes). Confirm amount.",
        },
        {
          phrase: "kishmish",
          ingredient_name: "Kishmish",
          low_g: 19,
          best_g: 26,
          high_g: 36,
          unit: "g",
          confidence: 0.56,
          flag_for_review: true,
          stat_method: "median",
          sample_size: 6,
          review_note: "Small sample (n=6 recipes). Confirm amount.",
        },
      ],
    },
  ],
};
