PANDOC ?= pandoc
PYTHON ?= python3

.PHONY: all figures pdf clean

all: pdf

figures:
	$(PYTHON) scripts/generate_figures.py

pdf: figures
	sed -e 's|figures/reader-p99-paired.svg|figures/reader-p99-paired.pdf|g' -e 's|figures/wbt-classification-share.svg|figures/wbt-classification-share.pdf|g' manuscript-v0.1.md > .manuscript-build.md
	$(PANDOC) .manuscript-build.md --standalone --pdf-engine=pdflatex -V papersize=letter -V classoption=twocolumn -V fontsize=10pt -V geometry:letterpaper,left=0.75in,right=0.75in,top=1in,bottom=1in,columnsep=0.33in -H latex-header.tex -o manuscript-working.pdf
	rm -f .manuscript-build.md

clean:
	rm -f manuscript-working.pdf .manuscript-build.md figures/*.pdf figures/*.png
