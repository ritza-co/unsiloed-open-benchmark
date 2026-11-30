# Changelog

Every change to the benchmark, a provider's configuration or the published results is recorded here. For provider changes, list who proposed it, what changed, and the result before and after.

## 2026-11-30

**Parsing re-timed under the same conditions as extraction.** Parse times used to come from Benchmark 4's parse run, which had several documents in flight per provider and checked status every 5 seconds, with Reducto re-timed alone at 1-second checks. `src/run_parse.py` now times all four the same way: one document at a time per provider, status checked every second, each upload a byte-unique copy. LlamaParse was timed on 5 of the 10 documents because our account ran out of credit.

Median parse time, before and after:

| Provider | Before | After |
|---|---|---|
| Reducto | 3.5s | 3.3s |
| Extend | 21s | 18s |
| Unsiloed | 96s | 31s |
| LlamaParse | 63s | 44s (5 documents) |
