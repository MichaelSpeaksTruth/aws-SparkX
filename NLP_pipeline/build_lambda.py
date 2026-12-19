from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "build" / "lambda"
DIST_DIR = ROOT / "dist"
ZIP_PATH = DIST_DIR / "andaaz-nlp.zip"
HANDLERS = (
    "handlers.detect_handler.lambda_handler",
    "handlers.compose_handler.lambda_handler",
)


def build() -> Path:
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    BUILD_DIR.mkdir(parents=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--platform",
            "manylinux2014_x86_64",
            "--implementation",
            "cp",
            "--python-version",
            "3.12",
            "--only-binary=:all:",
            "--target",
            str(BUILD_DIR),
            "-r",
            str(ROOT / "requirements.txt"),
        ],
        check=True,
    )

    for filename in ("andaaz_nlp.py", "llm_extractor.py", "lexicon.json", "ingredient_aliases.csv"):
        shutil.copy2(ROOT / filename, BUILD_DIR / filename)
    for directory in ("handlers", "schemas", "prompts"):
        shutil.copytree(ROOT / directory, BUILD_DIR / directory)

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(BUILD_DIR.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, path.relative_to(BUILD_DIR).as_posix())

    print(f"Built {ZIP_PATH} ({ZIP_PATH.stat().st_size:,} bytes)")
    for handler in HANDLERS:
        print(handler)
    return ZIP_PATH


if __name__ == "__main__":
    build()
