# Benchmark 3: Processing Speed

How long a document processor takes to return results once a document reaches its API. Extraction and parsing are timed separately, on a sample of documents from Benchmarks 1 and 4.

9 extraction documents · 10 parsing documents · 4 providers

## What's measured

The time from the provider's API accepting the document to the result being back with the client. Upload time is left out because it depends on the client's connection, not the provider. Each provider runs with the configuration it uses in Benchmark 1 (extraction) or Benchmark 4 (parsing), so speed is reported for the same setup as accuracy.

- **Extraction** uses three of Benchmark 1's document types (W-2, account statement, certificate of insurance), each with three kinds of damage: a hard fax, a flatbed scan and a phone photo. Timed by [`src/run.py`](src/run.py) through Benchmark 1's adapters, one document at a time per provider, checking status every second. Each upload is a byte-unique copy of the PDF ([`src/fresh.py`](src/fresh.py)), so no provider can answer from a cache.
- **Parsing** uses two documents from each of Benchmark 4's five source collections (3–5 pages each). Timed by [`src/run_parse.py`](src/run_parse.py) through Benchmark 4's adapters in the same way: one document at a time per provider, checking status every second, each upload a byte-unique copy.

The sample is in [`data/scenario.json`](data/scenario.json).

## Results

The full results page is [`results/index.html`](results/index.html), with every document's time and extraction by document type.

### Extraction

<!-- table:extract -->
| Provider | Median | Fastest | Slowest | Failed |
|---|---|---|---|---|
| Unsiloed | 35s | 22s | 70s | 0 of 9 |
| Reducto | 38s | 19s | 69s | 0 of 9 |
| Extend | 57s | 21s | 110s | 0 of 9 |
| LlamaExtract | 101s | 63s | 202s | 0 of 9 |
<!-- /table:extract -->

<details><summary>Each document</summary>

<!-- table:extract-documents -->
| Document | Unsiloed | Extend | LlamaExtract | Reducto |
|---|---|---|---|---|
| w2-01 | 22s | 52s | 164s | 19s |
| w2-05 | 36s | 23s | 202s | 19s |
| w2-07 | 25s | 21s | 189s | 33s |
| account-statement-01 | 45s | 110s | 121s | 60s |
| account-statement-05 | 58s | 77s | 80s | 69s |
| account-statement-07 | 70s | 101s | 63s | 67s |
| insurance-certificate-01 | 33s | 55s | 65s | 35s |
| insurance-certificate-05 | 34s | 57s | 73s | 38s |
| insurance-certificate-07 | 35s | 62s | 101s | 43s |
<!-- /table:extract-documents -->

</details>

### Parsing

<!-- table:parse -->
| Provider | Median | Fastest | Slowest | Failed |
|---|---|---|---|---|
| Reducto | 3.3s | 3.3s | 6.7s | 0 of 10 |
| Extend | 18s | 10s | 64s | 0 of 10 |
| Unsiloed | 31s | 13s | 44s | 0 of 10 |
| LlamaParse | 44s | 42s | 77s | 0 of 5 |
<!-- /table:parse -->

<details><summary>Each document</summary>

<!-- table:parse-documents -->
| Document | Unsiloed | Extend | LlamaParse | Reducto |
|---|---|---|---|---|
| mp-43-7c | 29s | 12s | 42s | 3.6s |
| mp-43-4d | 17s | 37s | 77s | 6.7s |
| hb-133-scales | 21s | 10s | 44s | 3.3s |
| hb-133-moisture | 13s | 12s | 44s | 3.4s |
| nbs-121-copper | 44s | 44s | 73s | 3.4s |
| nbs-121-thermocouple | 32s | 21s | not run | 3.3s |
| naca-r1290-subsonic | 44s | 64s | not run | 3.3s |
| naca-r1292-shock | 43s | 16s | not run | 3.3s |
| doe-1012-turbines | 18s | 20s | not run | 3.3s |
| doe-1012-conduction | 44s | 14s | not run | 3.3s |
<!-- /table:parse-documents -->

</details>

Every attempt is in [`results/extract.csv`](results/extract.csv) and [`results/parse.csv`](results/parse.csv), with the raw responses and request logs in `results/runs/`.

## How to run it

```
python run.py         # times extraction for every provider on the sample
python run_parse.py   # times parsing for every provider on the sample
python score.py       # fills the tables above
```

## Limitations

- **LlamaParse was timed on 5 of the 10 parsing documents.** Our account ran out of credit partway through, so the other five show as not run. They are not failures.

- **One run from one location.** Each document was timed once, and provider queues vary with time of day and load.
- **Generated documents**, as in Benchmarks 1 and 4.
