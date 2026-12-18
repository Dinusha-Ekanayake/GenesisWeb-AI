# Benchmark Report Format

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

## Generated app quality

The end-to-end generated app benchmark (specs A to D, build checks, generated tests and `npm run build`) is reported in [GeneratedAppBenchmark.md](GeneratedAppBenchmark.md).
