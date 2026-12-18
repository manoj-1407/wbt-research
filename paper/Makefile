PYTHON ?= python3

.PHONY: all validate figures pdf clean

all: pdf

validate:
	$(PYTHON) scripts/validate_paper_data.py

figures: validate
	$(PYTHON) scripts/generate_figures.py

pdf: figures
	$(PYTHON) build_paper.py

clean:
	rm -f manuscript-working.pdf .manuscript-build.md figures/*.pdf figures/*.png
