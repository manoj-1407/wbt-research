# Paper working files

The current manuscript is a research draft, not a submission to a named venue. It deliberately keeps author information because no double-blind submission target has been selected.

## Files

- `manuscript-v0.1.md`: editable source manuscript.
- `data/paired-results.csv`: five matched run-level comparisons. Each run value is the arithmetic mean of six reader-specific percentiles.
- `data/classification-counts.csv`: aggregated WBT timer callback counts and within-configuration shares.
- `figures/*.svg`: vector previews committed with the manuscript.
- `scripts/generate_figures.py`: regenerates PDF and PNG plots from the CSV inputs.

## Rebuild figures

From this directory:

```sh
python3 scripts/generate_figures.py
```

The script requires Python 3, matplotlib, and the standard library. It writes PDF and 300-DPI PNG versions into `figures/`.

## Formatting

Do not label this as USENIX-formatted or submission-ready. USENIX publishes its own LaTeX template and each event defines its own page limit, review anonymity, and submission rules. The current Markdown draft is venue-neutral. Once a venue is selected, copy the official template for that specific event, adapt the paper, and run the venue's formatting checks. The USENIX template index is https://www.usenix.org/conferences/author-resources/paper-templates.

## Data interpretation

The classification counts are timer callback counts, not independent workload samples. The callback totals differ between configurations (1,009 baseline and 656 modified), so comparisons should use within-configuration proportions and retain the raw totals in the caption. The five paired P99 observations are the statistical units for the paired comparison; the six reader summaries within a run are not treated as six independent pairs.
