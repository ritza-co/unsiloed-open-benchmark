# Benchmark 3: Processing Speed

A customer uploads a document during signup and waits for the form to continue. Report provider-side processing time and customer-visible wait as separate measurements. Compare parse and extract on the same signup PDFs when measuring the effect of the operation. Benchmark 5's support corpus can supply a separate parse latency cohort.

## Timing

- **Provider-side processing.** Prefer a server-reported duration with documented start and end points. A server timestamp pair can substitute if the first timestamp records job acceptance or processing start and the second records successful completion. Queue-inclusive time and execution-only time are different measures. Compare providers on a common definition and label any remaining measurements by their documented scope.
- **Customer-visible wait.** Measure from first upload attempt until a usable result arrives with a monotonic client clock. Record upload, submission, polling or delivery, result download, retries and timeouts. For polling, keep the interval fixed across providers and record the last pending observation and first terminal observation. Use the same runner location, concurrency, documents and deadline for comparisons.
- **Network.** Upload, submission and delivery checkpoints show where client time goes. A lightweight request measures a different path from a PDF upload, async polling or result download. Use network probes as diagnostics. Where equivalent server-side durations are unavailable, report customer wait and mark provider-side time unavailable.

## Reporting

Report **p50** and **p95** in seconds. A p50 of 3 seconds means half of the measured jobs finished within 3 seconds. A p95 of 12 seconds means at least 95% finished within 12 seconds. Use the nearest-rank percentile and show the sample size. A small pilot can validate instrumentation, while its p95 may be the slowest observed job.

Publish successful-result percentiles alongside the share of all attempted documents that returned a usable result by the deadline. Count failed, timed-out and unusable results in the denominator of that share. If fewer than 95% of attempts reach a usable result by the deadline, report the all-attempt p95 as not reached. Define usability for each workflow before running it, using signup field ground truth for extraction and the required parse payload for parsing.

## Reusing runs

Benchmarks 1 and 2 save `createdAt` and `updatedAt` for Extend, `created_at` and `updated_at` for LlamaExtract and Unsiloed, and `result.duration` for Reducto. Verify units, completion semantics, queue inclusion and operation for each field before using it in a comparison. The runners save successful payloads and print errors, so complete attempt counts and client timings require independent logs. Count copied Benchmark 1 responses once. Keep each citation configuration as its own cohort.

Collect the same timing and outcome fields on Benchmark 5 parse calls. Use a timed, paired signup pilot to fill extraction or parse coverage gaps after the audit.
