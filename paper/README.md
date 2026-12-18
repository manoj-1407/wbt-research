# Paper working files

The current manuscript is a research draft, not a submission to a named venue. It deliberately keeps author information because no double-blind submission target has been selected.

## Files

- `manuscript-v0.1.md`: editable source manuscript.
- `research-talk-track.md`: presentation explanation and likely reviewer questions; not part of the paper.
- `data/paired-results.csv`: five matched run-level comparisons. Each run value is the arithmetic mean of six reader-specific percentiles.
- `data/classification-counts.csv`: aggregated WBT timer callback counts and within-configuration shares.
- `figures/*.svg`: vector previews committed with the manuscript.
- `scripts/generate_figures.py`: regenerates PDF and PNG plots from the CSV inputs.
- `scripts/validate_paper_data.py`: checks the committed tables against the ten raw benchmark logs before plotting.

## Rebuild figures

From this directory:

```sh
python3 scripts/validate_paper_data.py
python3 scripts/generate_figures.py
```

The validation script checks all ten logs, recomputes the six-reader run summaries, compares all paired latency and writer values with the CSV, and checks the WBT status counts and proportions.

The script requires Python 3, matplotlib, and the standard library. It writes PDF and 300-DPI PNG versions into `figures/`.

## Build a working PDF

Install Pandoc, a LaTeX distribution with `pdflatex`, the `newtx` fonts, and Python with matplotlib. From this directory run:

```sh
make pdf
```

The build converts the Markdown body to a two-column, US-letter working PDF with 10-point Times-compatible text, a 7-by-9-inch text block, and a 0.33-inch column gap. This is a generic working layout, not the official style file of a particular conference. The build has not yet been executed in CI; do not describe the PDF as compiled until a successful local build is recorded.

## Formatting

Do not label this as USENIX-formatted or submission-ready. USENIX publishes its own LaTeX template and each event defines its own page limit, review anonymity, and submission rules. The current Markdown draft is venue-neutral. Once a venue is selected, copy the official template for that specific event, adapt the paper, and run the venue's formatting checks. The USENIX template index is https://www.usenix.org/conferences/author-resources/paper-templates.

## Data interpretation

The classification counts are timer callback counts, not independent workload samples. The callback totals differ between configurations (1,009 baseline and 656 modified), so comparisons should use within-configuration proportions and retain the raw totals in the caption. The five paired P99 observations are the statistical units for the paired comparison; the six reader summaries within a run are not treated as six independent pairs.
