from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from andaaz_nlp import build_ml_request, build_recipe
from mock_ml import mock_ml_response


def main() -> None:
    parser = argparse.ArgumentParser(description="Run transcript-to-recipe locally with mock ML.")
    parser.add_argument("transcript_file", type=Path, help="UTF-8 text file containing transcript text.")
    args = parser.parse_args()

    transcript = args.transcript_file.read_text(encoding="utf-8")
    request = build_ml_request(transcript)
    response = mock_ml_response(request)
    recipe = build_recipe(request, response)
    print(json.dumps(recipe, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
