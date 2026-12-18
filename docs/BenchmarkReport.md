# Benchmark Report

`scripts/benchmark.py` compiles a small CRM spec and prints a JSON report. Pass `--output` to
save it to a file.

```bash
python scripts/benchmark.py --output benchmark_report.json
```

## Fields

- `stages.planning_validation`: planning and rule validation time, graph integrity score, and
  error and warning counts.
- `stages.generation_and_packaging`: time for generation, build checks and packaging, and the
  deployment hash.
- `artifacts`: workspace size and deployment bundle (`dist/{project_id}/deployment_bundle.zip`) size.
- `peak_memory_mb`: peak Python memory traced by `tracemalloc` during the run.
- `total_time_s`: wall-clock time for the whole run.
- `passed` and `errors`: whether every stage finished.

## Latest result

Measured on 2026-12-18 (Milestone 43) on a Linux CI-class machine, Python 3.11, with build
verification on and model features off:

| Measure | Value |
|---|---|
| Planning and rule validation | 0.001 s, integrity score 100, 0 errors, 0 warnings |
| Generation, build checks and packaging | 1.04 s |
| Total | 1.04 s |
| Peak Python memory | 0.8 MB |
| Workspace size | 46.8 KB |
| Deployment bundle | 14.3 KB |

Most of the generation time is the build check running the generated app's own test suite.
Turning on `GENESIS_VERIFY_FRONTEND=1` adds `npm install` and `npm run build`, which take
minutes. Compare a new report with these figures; a large jump in a stage points to a regression.

## Generated app quality

The end-to-end generated app benchmark (specs A to D, build checks, generated tests and `npm run build`) is reported in [GeneratedAppBenchmark.md](GeneratedAppBenchmark.md).
