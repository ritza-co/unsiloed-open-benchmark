# Benchmark 2: The Reviewer's Screen

When someone checks a value in the database, because it was flagged for review or because it looks wrong, they click it and the source document opens with the value highlighted. A highlight on the value takes seconds to confirm. A highlight around a whole table or on the wrong page sends them searching, and a highlight on a different value can make them trust the wrong one.

> When someone checks a value, does the highlight show them where it came from?

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

**In progress.** Unsiloed, Extend and Reducto are scored on all 90 documents. LlamaExtract is scored on the documents run so far and marked incomplete until the rest are run.

Open the [results page](results/index.html) in a browser.

<!-- table:results -->
| Provider | Documents | Values | Usable | Next row | Same line, other column | Other copy | Elsewhere on page | Another page | No box | Loose | Not returned |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Unsiloed | 90 | 3,972 | 99.5% | 0.0% | 0.0% | 0.0% | 0.4% | 0.0% | 0.0% | 0.0% | 2 |
| LlamaExtract (incomplete) | 66 | 3,003 | 96.8% | 0.0% | 0.8% | 1.5% | 0.7% | 0.0% | 0.1% | 0.0% | 0 |
| Extend | 90 | 3,968 | 95.7% | 0.0% | 1.1% | 1.8% | 0.5% | 0.0% | 0.7% | 0.2% | 6 |
| Reducto | 90 | 3,972 | 93.2% | 0.8% | 1.0% | 1.7% | 3.1% | 0.0% | 0.0% | 0.2% | 2 |
<!-- /table:results -->

![Share of values with a usable highlight](results/charts/usable-highlights.png)

This means a highlight misses once in every:

![Values checked per highlight that misses](results/charts/values-per-miss.png)

![Values with a misleading or slow highlight](results/charts/misses.png)

![Misses by type for each provider](results/charts/misses-by-type.png)

| Path | What it is |
|---|---|
| [`results/results.csv`](results/results.csv) | Every value for every provider, with its printed location, the provider's boxes, the outcome and group, the share covered and the number of other words shown |
| [`results/runs/`](results/runs/) | Every raw API response, next to the exact schema sent |

## 2. The data

The same 90 documents and ground truth as [Benchmark 1](../benchmark-1-scanned-docs-to-db/data/). Benchmark 1's ground truth already records where every value is printed on the damaged page. This benchmark adds [`data/words/`](data/words/): the box of every printed word on every page, used to count how much else a highlight shows.

## 3. Scoring

[SCORING.md](SCORING.md) defines each outcome. The headline is the share of scored values with a usable highlight.

| Group | Outcomes |
|---|---|
| **Usable** | The highlight covers the value and shows at most 10 other words |
| **Misleading** | Next row, same line in another column, or another copy of the value |
| **Slow** | Elsewhere on the page, another page, no box, or a loose highlight |

Values marked **Not returned** are counted separately from the headline share.

## 4. Running it and adding a provider

Set up as for [Benchmark 1](../benchmark-1-scanned-docs-to-db/README.md#4-running-it-and-adding-a-provider) (`pip install -r requirements.txt`, API keys in `.env`); you need your Benchmark 1 adapter first. Every command below runs from `src/`.

**1. Write the adapter.** Copy [`src/providers/_template.py`](src/providers/_template.py) to `src/providers/<name>.py`, using the same name as in Benchmark 1. It reuses your Benchmark 1 adapter's `run` and `schema_for` with its `CITATIONS` switch on, so the request is identical apart from asking for boxes. You add `flatten(raw) -> {path: (value, [box, ...])}`: the same paths as Benchmark 1, and each box as `(page, x0, y0, x1, y1)` with x and y as fractions of the page width and height, origin top left, pages from 1. An empty list means a value came back without a box.

**2. Try a few documents.** `python run.py <name> invoice-01 receipt-03`, then `python check_adapter.py <name> invoice-01 receipt-03`. The checker validates the boxes and reports how many land on the value. If most miss, the coordinates are usually in the wrong units or measured from the wrong corner.

**3. Run everything.** `python run.py <name>`, then `python score.py`, which rescores every provider into `results/results.csv` and updates the results table above. `python spot_check.py <name>` builds a page of sample results with the value and the highlight drawn on the damaged page (`results/spot-check/`, not committed).

Run `python charts.py` to update the results page data, `python examples.py` to redraw its example crops, and `python chart_images.py` to refresh the README charts. The chart images need Playwright with Chromium.

Each provider runs every document again for this benchmark, so its values can differ slightly from its Benchmark 1 run. The exception is a provider whose Benchmark 1 request already returns boxes (`REUSES_B1_RUNS = True` in its adapter, as for Reducto): its Benchmark 1 responses are reused.

**4. Submit it.** Open a pull request with the adapter, the raw responses and the regenerated results. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

`python words.py` rebuilds `data/words/` and `python reprints.py` rebuilds `data/reprints/`; both need the dataset generator's requirements (Playwright with Chromium, Jinja2).
