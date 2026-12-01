# Benchmark 2: Traceability

A big selling point of document processing services is traceability. If a value gets a low confidence rating, or someone wants to find the source of a specific value, the processors provide bounding boxes that give the exact pixel coordinates the value was read from.

In this benchmark, each provider extracts the values from the same 90 damaged business documents as Benchmark 1, with source locations turned on. Every highlight is compared with where the value is printed on the page. The full scoring rules are in [SCORING.md](SCORING.md).

90 documents · 10 document types · 3,974 values per provider · 5 providers

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

### How often does the highlight show the value?

A usable highlight covers the value and shows at most 10 other words, so the reviewer can confirm it at a glance.

![A usable highlight on an account statement CUSIP](results/examples/usable.png)

**A usable highlight.** The highlight sits on the value, with little else inside it. The reviewer reads it and moves on. In every example, the teal outline is where the value is printed and the orange box is the provider's highlight.

![Share of values with a usable highlight](results/charts/usable-highlights.png)

### What does the reviewer see when the highlight misses?

A miss costs the reviewer time or trust, so misses are sorted into two kinds by fixed rules.

<!-- table:kinds -->
**Misleading: the highlight is on a different value.** The highlight lands on something that looks like the answer. A reviewer checking quickly may confirm the wrong value.

![Next row: The highlight is on the same field in the row above or below.](results/examples/next_row.png)

**Next row.** The highlight is on the same field in the row above or below.

![Same line, other column: The highlight is on other text along the value's line.](results/examples/same_line_other_column.png)

**Same line, other column.** The highlight is on other text along the value's line.

![Other copy: The highlight is on the same text printed for another field or row.](results/examples/other_copy.png)

**Other copy.** The highlight is on the same text printed for another field or row.

**Slow: the reviewer has to go looking.** The highlight is vague, far away or missing. The reviewer isn't misled, but has to find the value themselves.

![Elsewhere on page: The highlight is somewhere else on the value's page.](results/examples/elsewhere_on_page.png)

**Elsewhere on page.** The highlight is somewhere else on the value's page.

**Another page.** Every highlight is on a different page.

**No box.** The value came back with no highlight.

![Loose: The highlight covers the value but takes in more than 10 other words.](results/examples/loose.png)

**Loose.** The highlight covers the value but takes in more than 10 other words.

**Not returned.** No value came back, so there is nothing to highlight.
<!-- /table:kinds -->

![Values with a misleading or slow highlight](results/charts/misses.png)

![Highlights that miss, by type and provider](results/charts/misses-by-type.png)

Each number is the count of values whose highlight missed in that way, out of about 3,970 per provider.

### Benchmark data

<!-- table:appendix -->
business-documents-v1 · results compiled 2026-12-01 · 90 documents

**Outcomes.** Each cell shows the number of values and its share of the values scored.

| Outcome | Unsiloed | LlamaExtract | Extend | Reducto | LandingAI |
|---|---|---|---|---|---|
| **Usable** | **3,954 (99.5%)** | **3,863 (97.2%)** | **3,812 (95.9%)** | **3,718 (93.6%)** | **3,634 (91.4%)** |
| **Misleading, total** | **2 (0.1%)** | **77 (1.9%)** | **101 (2.5%)** | **123 (3.1%)** | **32 (0.8%)** |
| ↳ Next row | 1 (0.0%) | 1 (0.0%) | 1 (0.0%) | 33 (0.8%) | 11 (0.3%) |
| ↳ Same line, other column | 0 (0.0%) | 26 (0.7%) | 42 (1.1%) | 38 (1.0%) | 16 (0.4%) |
| ↳ Other copy | 1 (0.0%) | 50 (1.3%) | 58 (1.5%) | 52 (1.3%) | 5 (0.1%) |
| **Slow, total** | **18 (0.5%)** | **34 (0.9%)** | **61 (1.5%)** | **133 (3.3%)** | **308 (7.8%)** |
| ↳ Elsewhere on page | 14 (0.4%) | 25 (0.6%) | 20 (0.5%) | 124 (3.1%) | 21 (0.5%) |
| ↳ Another page | 1 (0.0%) | 4 (0.1%) | 0 (0.0%) | 1 (0.0%) | 1 (0.0%) |
| ↳ No box | 0 (0.0%) | 4 (0.1%) | 28 (0.7%) | 0 (0.0%) | 6 (0.2%) |
| ↳ Loose | 1 (0.0%) | 1 (0.0%) | 7 (0.2%) | 6 (0.2%) | 266 (6.7%) |
| ↳ Not returned | 2 (0.1%) | 0 (0.0%) | 6 (0.2%) | 2 (0.1%) | 14 (0.4%) |
| Values scored | 3,974 | 3,974 | 3,974 | 3,974 | 3,974 |

**Where each provider's boxes come from**

- **Unsiloed**: `citation.bbox, divided by citation.page_width/page_height`
- **LlamaExtract**: `field_metadata citation[].bounding_boxes, divided by page_dimensions`
- **Extend**: `metadata[path].citations[].polygon, divided by page width/height`
- **Reducto**: `citations[].bbox (page fractions)`
- **LandingAI**: `Ground API: matching atomic_grounding[].box, else the block or table cell grounding.box (page fractions)`
<!-- /table:appendix -->

### Result files

| Path | What it is |
|---|---|
| [`results/results.csv`](results/results.csv) | Every value for every provider, with its printed location, the provider's boxes, the outcome and group, the share covered and the number of other words shown |
| [`results/runs/`](results/runs/) | Every raw API response, next to the exact schema sent |
| [`results/index.html`](results/index.html) | The results page with the data appendix. Download the `results/` folder and open it in a browser |

## 2. The data

The same 90 documents and ground truth as [Benchmark 1](../benchmark-1-scanned-docs-to-db/data/). Benchmark 1's ground truth already records where every value is printed on the damaged page. This benchmark adds [`data/words/`](data/words/): the box of every printed word on every page, used to count how much else a highlight shows.

## 3. Scoring

[SCORING.md](SCORING.md) defines each outcome. The headline is the share of scored values with a usable highlight.

| Group | Outcomes |
|---|---|
| **Usable** | The highlight covers the value and shows at most 10 other words |
| **Misleading** | Next row, same line in another column, or another copy of the value |
| **Slow** | Elsewhere on the page, another page, no box, a loose highlight, or no value returned |

A value that didn't come back at all counts as a slow miss.

## 4. Running it and adding a provider

Set up as for [Benchmark 1](../benchmark-1-scanned-docs-to-db/README.md#4-running-it-and-adding-a-provider) (`pip install -r requirements.txt`, API keys in `.env`); you need your Benchmark 1 adapter first. Every command below runs from `src/`.

**1. Write the adapter.** Copy [`src/providers/_template.py`](src/providers/_template.py) to `src/providers/<name>.py`, using the same name as in Benchmark 1. It reuses your Benchmark 1 adapter's `run` and `schema_for` with its `CITATIONS` switch on, so the request is identical apart from asking for boxes. You add `flatten(raw) -> {path: (value, [box, ...])}`: the same paths as Benchmark 1, and each box as `(page, x0, y0, x1, y1)` with x and y as fractions of the page width and height, origin top left, pages from 1. An empty list means a value came back without a box.

**2. Try a few documents.** `python run.py <name> invoice-01 receipt-03`, then `python check_adapter.py <name> invoice-01 receipt-03`. The checker validates the boxes and reports how many land on the value. If most miss, the coordinates are usually in the wrong units or measured from the wrong corner.

**3. Run everything.** `python run.py <name>`, then `python score.py`, which rescores every provider into `results/results.csv`. `python spot_check.py <name>` builds a page of sample results with the value and the highlight drawn on the damaged page (`results/spot-check/`, not committed).

Run `python charts.py` to update the results page data and the results above, `python examples.py` to redraw its example crops, and `python chart_images.py` to refresh the README charts. The chart images need Playwright with Chromium.

Each provider runs every document again for this benchmark, so its values can differ slightly from its Benchmark 1 run. The exception is a provider whose Benchmark 1 request already returns boxes (`REUSES_B1_RUNS = True` in its adapter, as for Reducto): its Benchmark 1 responses are reused.

**4. Submit it.** Open a pull request with the adapter, the raw responses and the regenerated results. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

`python words.py` rebuilds `data/words/` and `python reprints.py` rebuilds `data/reprints/`; both need the dataset generator's requirements (Playwright with Chromium, Jinja2).
