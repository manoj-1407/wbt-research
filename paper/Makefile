PYTHON ?= python3

.PHONY: all figures pdf clean

all: pdf

figures:
	$(PYTHON) scripts/generate_figures.py

pdf: figures
	$(PYTHON) build_paper.py

clean:
	rm -f manuscript-working.pdf .manuscript-build.md figures/*.pdf figures/*.png
