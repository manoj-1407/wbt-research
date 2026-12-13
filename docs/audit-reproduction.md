# Reproducing the WBT Raw-Log Audit

This procedure runs the repository's independent parser against the ten committed raw logs. It does not rerun the QEMU benchmark; it verifies the archived measurements and recalculates the published summaries.

## Requirements

- Git
- Python 3.10 or newer
- No third-party Python packages

## Clean-checkout procedure

From a new terminal:

```bash
git clone --branch research/validated-wbt-study https://github.com/manoj-1407/wbt-research.git
cd wbt-research
git status --short
python3 --version
python3 scripts/independent_benchmark_audit.py
```

The script reads:

```
results/controlled_benchmark/baseline_rep1.log
...
results/controlled_benchmark/baseline_rep5.log
results/controlled_benchmark/v5_rep1.log
...
results/controlled_benchmark/v5_rep5.log
```

It writes:

```
results/independent_audit/independent_audit_summary.json
```

The JSON output is a generated audit artifact. Review it before committing it; do not overwrite the committed evidence without comparing the regenerated result.

## Expected invariants

A successful run should report:

- `all_logs_valid: true`
- 10 run records
- 5 paired comparisons
- Six reader probe records and one writer record per run
- Zero writer and fsync errors
- Matching filename, `LABEL`, `REP`, `DEV=sda`, and `WBT_LAT=150` metadata
- At least one WBT timer trace event per run
- Five positive paired P99 deltas
- Two-sided exact sign-test p-value of 0.0625

The recalculated mean paired P99 delta should be approximately +1763.467 µs. The reported P99 is the unweighted arithmetic mean of six per-reader P99 values per run; it is not a pooled request-level percentile.

## Integrity and limitations

The parser calculates SHA-256 from each exact raw file byte sequence. Preserve those hashes with the output. The parser checks structural consistency and selected metadata, but it cannot establish that the original benchmark environment was configured as described, that the logs were not altered before being committed, or that the experiment is representative of physical hardware or other workloads.

A clean parser run is not an independent benchmark rerun. Reproducing the performance experiment requires rebuilding the relevant kernel and rerunning the workload under the documented QEMU/KVM configuration.

## Current execution status

The clean-checkout procedure was successfully executed by the repository author in WSL2 Ubuntu on 2026-12-13, using branch `research/validated-wbt-study` at commit `154c958` (the audit-report commit). The run reported `all_logs_valid: true`, 10 runs, 5 paired comparisons, and an empty `failures` array. The regenerated JSON passed `python3 -m json.tool`; `python3 -m py_compile scripts/independent_benchmark_audit.py` also succeeded, and `git diff --check` reported no whitespace errors. The regenerated audit JSON was committed and pushed in commit `154c958`. This validates clean-checkout parsing and recalculation of the archived logs; it is not an independent rerun of the benchmark.
