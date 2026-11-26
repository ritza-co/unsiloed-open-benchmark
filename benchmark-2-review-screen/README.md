# Benchmark 2: The Reviewer's Screen

When someone checks a value in the database, because it was flagged for review or because it looks wrong, they click it and the source document opens with the value highlighted. A highlight on the value takes seconds to confirm. A highlight around a whole table or on the wrong page sends them searching, and a highlight on a different value can make them trust the wrong one.

> When someone checks a value, does the highlight show them where it came from?

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

**In progress.** Reducto is scored on all 90 documents. Unsiloed, LlamaExtract and Extend need a run with source locations turned on, starting with a 20-document pilot.

| Provider | Values | Usable | Other copy | Loose | Wrong place | No box | Not returned |
|---|---|---|---|---|---|---|---|
| Reducto | 3,972 | 91.5% | 3.4% | 0.2% | 4.9% | 0% | 2 |

| Path | What it is |
|---|---|
| [`results/results.csv`](results/results.csv) | Every value for every provider: where it's printed, the provider's boxes, the outcome, how much of the value is covered and how many other words the highlight shows |
| [`results/runs/`](results/runs/) | Every raw API response, next to the exact schema sent |

## 2. The data

The same 90 documents and ground truth as [Benchmark 1](../benchmark-1-scanned-docs-to-db/data/). Benchmark 1's ground truth already records where every value is printed on the damaged page. This benchmark adds [`data/words/`](data/words/): the box of every printed word on every page, used to count how much else a highlight shows.

## 3. Scoring

[SCORING.md](SCORING.md) has the full rules. In short, each value gets one outcome:

| Outcome | Meaning |
|---|---|
| **Usable** | The highlight lands on the value and shows at most 10 other words |
| **Loose** | The highlight lands on the value but also takes in a block, table or page |
| **Other copy** | The highlight misses the value but covers the same text printed elsewhere, such as a W-2's second copy |
| **Wrong place** | Highlights came back but none lands on the value or another copy of it |
| **No box** | A value came back with no highlight |

The headline is the share of values with a usable highlight.

## 4. Running it and adding a provider

The scripts are in `src/`. Each provider's request is Benchmark 1's, from Benchmark 1's adapter, with source locations turned on.

1. Write `src/providers/<name>.py`: reuse Benchmark 1's `run` and `schema_for` with citations on, and add `flatten(raw) -> {path: (value, [(page, x0, y0, x1, y1), ...])}` with coordinates as page fractions, origin top left, pages from 1.
2. From `src/`: `python run.py <name>` saves raw responses to `results/runs/<name>/`.
3. `python score.py` writes `results/results.csv` and prints the summary. `python spot_check.py <name>` builds a page of sample results with the value and the highlight drawn on the damaged page, for checking by eye.

`python words.py` rebuilds `data/words/`; it needs Benchmark 1's generator dependencies.
