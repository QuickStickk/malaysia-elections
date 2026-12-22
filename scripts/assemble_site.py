#!/usr/bin/env python3
"""Stage the deployable site in _site/.

Run after build_data.py, build_index.py and build_boundaries.py. Copies only what
the browser needs: the app, the compiled data, the boundary snapshots and the docs.
The preserved source CSVs stay in the repository but are not published.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_docs import page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_site"

FILES = ["index.html", "LICENSE", ".nojekyll"]
# Markdown docs are published as themed HTML (GitHub Pages with .nojekyll serves .md as a download).
DOCS = {"README.md": "README.html", "DATA_LICENSE.md": "DATA_LICENSE.html"}
DIRS = ["css", "js", "methodology"]
DATA_FILES = ["successors.json", "source-corrections.json", "federal/unelected-1964.json", "boundaries/catalogue.json",
              "boundaries/source-lock.json", "boundaries/assets-manifest.json"]
DATA_DIRS = ["build", "boundaries/assets"]


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for name in FILES:
        shutil.copy2(ROOT / name, OUT / name)
    for name in DIRS:
        shutil.copytree(ROOT / name, OUT / name, ignore=shutil.ignore_patterns("*.md"))
    for src_name, dest_name in DOCS.items():
        (OUT / dest_name).write_text(page((ROOT / src_name).read_text(encoding="utf-8"), ""), encoding="utf-8")
    for md in sorted((ROOT / "methodology").glob("*.md")):
        (OUT / "methodology" / (md.stem + ".html")).write_text(
            page(md.read_text(encoding="utf-8"), "../"), encoding="utf-8")
    for name in DATA_FILES:
        src = ROOT / "data" / name
        if not src.is_file():
            raise SystemExit(f"Missing {src.relative_to(ROOT)}; run the build scripts first.")
        dest = OUT / "data" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    for name in DATA_DIRS:
        src = ROOT / "data" / name
        if not src.is_dir():
            raise SystemExit(f"Missing {src.relative_to(ROOT)}; run the build scripts first.")
        shutil.copytree(src, OUT / "data" / name)
    print(f"Staged {sum(1 for _ in OUT.rglob('*') if _.is_file())} files in _site/")


if __name__ == "__main__":
    main()
