"""Build a clean distribution from the project's source and public assets."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "ai",
    "database",
    "ml",
    "modules",
    "recommendations",
    "scripts",
    "services",
    "tests",
    "vision",
)
PATTERNS = [
    "studio.py",
    "*.bat",
    "README.md",
    "START-HERE.txt",
    "requirements*.txt",
    "pytest.ini",
    "ruff.toml",
    "Dockerfile",
    ".dockerignore",
    ".env.example",
    ".github/workflows/*.yml",
    ".gitignore",
    "data/guide.json",
    "data/indian.json",
    "data/usda.csv",
    "data/nutrition_knowledge/*.md",
    "docs/*.txt",
    "docs/*.md",
    "docs/*.pdf",
    "docs/images/*.png",
    "static/*.js",
    "static/*.css",
    "static/*.webp",
    "static/*.woff2",
    "static/icon*.png",
    "static/index.html",
    "static/manifest.webmanifest",
    "static/LICENSES.txt",
    "static/ocr/*",
    *(folder + "/**/*.py" for folder in SOURCES),
]


def build(output):
    files = {p for pattern in PATTERNS for p in ROOT.glob(pattern) if p.is_file()}
    for path in files:
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(ROOT)
            or path.suffix in {".db", ".sqlite", ".env", ".log", ".pem"}
        ):
            raise ValueError("Unexpected release file: " + str(path))
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=7) as bundle:
        for path in sorted(files):
            bundle.write(path, "NutriTrack/" + path.relative_to(ROOT).as_posix())
    with ZipFile(output) as bundle:
        if bundle.testzip():
            raise ValueError("Damaged archive")
        for name in [
            "studio.py",
            "static/quick.js",
            "static/sw.js",
            "static/index.html",
            "static/ocr/eng.traineddata.gz",
            "data/usda.csv",
            "Start-NutriTrack.bat",
            "START-HERE.txt",
        ]:
            bundle.getinfo("NutriTrack/" + name)
    print(f"{len(files)} files written to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, nargs="?", default=ROOT / "dist" / "NutriTrack_8.0_Studio.zip"
    )
    build(parser.parse_args().output)
