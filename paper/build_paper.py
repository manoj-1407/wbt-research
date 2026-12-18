#!/usr/bin/env python3
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "manuscript-v0.1.md"
TEMP = ROOT / ".manuscript-build.md"
OUTPUT = ROOT / "manuscript-working.pdf"

text = SOURCE.read_text(encoding="utf-8")
marker = "## 1. Introduction"
if marker not in text:
    raise SystemExit(f"Missing manuscript body marker: {marker}")
body = marker + text.split(marker, 1)[1]
body = body.replace("figures/reader-p99-paired.svg", "figures/reader-p99-paired.pdf")
body = body.replace("figures/wbt-classification-share.svg", "figures/wbt-classification-share.pdf")
TEMP.write_text(body, encoding="utf-8")

try:
    subprocess.run(
        [
            "pandoc",
            str(TEMP),
            "--from=markdown",
            "--standalone",
            "--pdf-engine=pdflatex",
            f"--template={ROOT / 'pandoc-template.tex'}",
            f"--metadata-file={ROOT / 'metadata.yaml'}",
            f"--resource-path={ROOT}",
            "-o",
            str(OUTPUT),
        ],
        cwd=ROOT,
        check=True,
    )
finally:
    TEMP.unlink(missing_ok=True)

print(OUTPUT)
