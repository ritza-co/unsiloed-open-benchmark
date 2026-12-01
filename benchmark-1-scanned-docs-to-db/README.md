# Benchmark 1: Confidence Scores

This benchmark measures how well each provider automates data extraction. It looks at how much of a document's data can go straight into a business system without a person checking it, and how many wrong values get through when it does.

Each provider extracts the values from 90 business documents and gives each value a confidence score. Values it is confident about go straight in, and the rest are sent to a person to review. A wrong value that skips review ends up in the system as bad data. Each provider uses the review setting its own documentation recommends for high accuracy. A provider that returns no confidence score has nothing to flag, so all of its values go straight in. The full scoring rules are in [SCORING.md](SCORING.md).

90 documents · 5 business areas · 10 document types · 4,026 values per provider · 5 providers

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

### How many errors does the review setting catch?

The bar is the share of each provider's errors that were flagged for review.

![Share of each provider's errors sent to a person before reaching the database](results/charts/errors-caught.png)

#### The same review workload for every provider

Each provider's setting sends a different share of values to a person, so the bars above compare different amounts of checking. Here every provider's values are reviewed in order, lowest confidence first. The line shows how many of its errors have been caught by the time a given share of values has been checked. A score that points at the errors rises fast; one that doesn't stays near the dotted line.

![Errors caught as more values are reviewed, lowest confidence first](results/charts/errors-caught-curve.png)

Values that share a score are reviewed in random order, which draws a straight line. Extend scores from 1 to 5 and gives almost every value a 5, so its line is straight after the first 0.6%.

### Which errors got in, and how bad are they?

Not every wrong value does the same damage, so errors are sorted into two kinds by fixed rules.

<!-- table:kinds -->
**Harmful: a wrong value that looks right.** The value is valid-looking but points to the wrong record, amount or name. These are the most likely to slip into downstream systems without anything noticing.

- Look-alike character in an ID: `BDU` → `BOU`
- Wrong ID: `MYY` → `HMY`
- Different value: `` → `--`
- Misspelled text: `GS 2S22181` → `GS 2522181`
- Wrong digit in a number: `1.0` → `4`

**Basic: wrong, but easy to spot or fix.** The value still identifies the right thing, or the gap is visible. A basic set of rule checks in downstream systems will probably catch these.

- Formatting only: `68340-03` → `68340.03`
- Right value plus nearby text: `665882346704` → `6658823467041G6`
- Equivalent character (depends on font): `Adeyemi Mid Cap Value Fd I` → `ADEYEMI MID CAP VALUE FD 1`
- Left blank: `4.0` → `(blank)`
<!-- /table:kinds -->

![Errors that went straight into the database, harmful and basic](results/charts/errors-got-in.png)

![Errors that went straight into the database, by type and provider](results/charts/errors-by-type.png)

### What is the raw accuracy of each provider?

Raw accuracy is the share of all values each provider extracted correctly, before any review.

![Share of all values each provider extracted correctly](results/charts/raw-accuracy.png)

#### Documents extracted entirely right

A business that wants full automation, with no review at all, needs whole documents to come through right. The bar counts documents where every value was extracted correctly and no extra rows came back, so a single document with many errors can't skew the count.

![Documents with every value right, every value accepted](results/charts/documents-right.png)

### Benchmark data

<!-- table:appendix -->
**Outcomes at each provider's review setting**

| Outcome | Unsiloed | Extend | LlamaExtract | Reducto | LandingAI |
|---|---|---|---|---|---|
| Right values written straight in | 3,533 | 3,951 | 3,948 | 3,849 | 3,868 |
| Wrong values written straight in | 13 | 49 | 65 | 112 | 158 |
| Wrong values flagged for review | 29 | 15 | 0 | 1 | 0 |
| ↳ of which came back with no score | 2 | 4 | 0 | 1 | 0 |
| Right values flagged for review | 451 | 11 | 13 | 64 | 0 |
| Errors caught | 69.0% | 23.4% | 0.0% | 0.9% | 0.0% |
| Values sent to review | 11.9% | 0.6% | 0.3% | 1.6% | 0.0% |

**Errors caught, by type**

| Error type | Unsiloed | Extend | LlamaExtract | Reducto | LandingAI |
|---|---|---|---|---|---|
| **All errors** | **29** | **15** | **0** | **1** | **0** |
| **Harmful, total** | **26** | **11** | **0** | **0** | **0** |
| ↳ Look-alike character in an ID | 10 | 1 | 0 | 0 | 0 |
| ↳ Wrong ID | 11 | 3 | 0 | 0 | 0 |
| ↳ Different value | 0 | 1 | 0 | 0 | 0 |
| ↳ Misspelled text | 0 | 1 | 0 | 0 | 0 |
| ↳ Wrong digit in a number | 5 | 5 | 0 | 0 | 0 |
| **Basic, total** | **3** | **4** | **0** | **1** | **0** |
| ↳ Formatting only | 0 | 0 | 0 | 0 | 0 |
| ↳ Right value plus nearby text | 1 | 0 | 0 | 0 | 0 |
| ↳ Equivalent character (depends on font) | 0 | 0 | 0 | 0 | 0 |
| ↳ Left blank | 2 | 4 | 0 | 1 | 0 |

**Accuracy with every value accepted**

| Measure | Unsiloed | Extend | LlamaExtract | Reducto | LandingAI |
|---|---|---|---|---|---|
| Wrong values | 42 | 64 | 65 | 113 | 158 |
| Accuracy | 98.96% | 98.41% | 98.39% | 97.19% | 96.08% |
| Wrong values per 1,000 | 10.4 | 15.9 | 16.1 | 28.1 | 39.2 |
| Extra rows returned | 0 | 10 | 0 | 8 | 8 |
| Documents entirely right | 70 / 90 | 59 / 90 | 67 / 90 | 57 / 90 | 52 / 90 |

**Review setting sources**

- **Unsiloed**: Review anything scored below 0.90. unsiloed.ai/docs/api-reference/jobs/results, confidence scores: only 0.9-1.0 is "very likely correct"
- **Extend**: Review any review-agent score of 4 or below. docs.extend.ai, Review Agent: "Score <= 4: Consider reviewing if you are extremely sensitive to accuracy"
- **LlamaExtract**: Review anything scored below 0.80. developers.llamaindex.ai, Extract extensions, confidence scores: worked example "With a review threshold of 0.8"; the docs leave the threshold to the application
- **Reducto**: Review anything Reducto labels "low" confidence. docs.reducto.ai, citations: confidence "high" or "low"; no extraction threshold documented
- **LandingAI**: No review step: no confidence score is returned, so every value is written straight in. docs.landing.ai/dpt3/extract-response (leaves are {value, ranges}); docs.landing.ai/dpt3/parse-response: "DPT-3 Pro does not include confidence scores"
<!-- /table:appendix -->

### Result files

| Path | What it is |
|---|---|
| [`results/results.csv`](results/results.csv) | Every value for every provider: the right answer, what came back, its confidence, whether it's right, the error type and whether the review setting let it through |
| [`results/runs/`](results/runs/) | Every raw API response, next to the exact schema sent (`<id>.schema.json`) |
| [`results/index.html`](results/index.html) | The results page with the data appendix. Download the `results/` folder and open it in a browser |

## 2. The data

[`data/`](data/) holds the 90 PDFs sent to providers, one schema per document type and the ground truth for every value. [The data README](data/README.md) covers the document types, the damage, the ground truth format and the readability check.

Ten document types in five business areas (medical, finance, logistics, insurance, accounting), recreating the layouts of public documents and filled with generated values. The generated record is the ground truth, so every answer is known exactly. Pages are damaged the way paper gets damaged (fax, photocopy, phone photo, low toner, thermal paper, handwriting), up to the point where a careful person can still read every value.

## 3. Scoring

[SCORING.md](SCORING.md) has the full rules. In short:

- **Right or wrong.** A value is right if it means the same as the ground truth, however it's formatted (`$1,182.05` = `1182.05`, `04/13/25` = `2025-04-13`). Anything else is an error, even a full stop for a hyphen.
- **Got in or caught.** Each provider's review rule, from its own documentation, decides whether a value goes straight into the database or to a person. The rule and its source are in each adapter, and in the table below.
- **Harmful or basic.** Every error is sorted into a type by fixed rules (`src/classify.py`). Types that look like valid data are harmful; types that are easy to spot or fix are basic.
- **Not scored.** 9 values damage made unreadable to a person too. For 7 more, one character is readable two ways, and either reading counts.

<!-- table:review-rules -->
| Provider | Review rule | Confidence signal |
|---|---|---|
| Unsiloed | Review anything scored below 0.90 | `score.extraction_score` |
| Extend | Review any review-agent score of 4 or below | `reviewAgentScore` (1–5, divided by 5) |
| LlamaExtract | Review anything scored below 0.80 | `field_metadata` `confidence` |
| Reducto | Review anything Reducto labels "low" confidence | citation `confidence` label ("high" or "low") |
| LandingAI | No review step: no confidence score is returned, so every value is written straight in | none: Extract returns no confidence, and DPT-3 Pro returns none on parsing |
<!-- /table:review-rules -->

## 4. Running it and adding a provider

The documents, schemas, ground truth and every raw response are here, so you only need access to your own provider. Install the requirements with `pip install -r requirements.txt` from the repository root (it also lists the two tools pip can't install), and put API keys in a `.env` file at the repository root. Every command below runs from `src/`.

**1. Write the adapter.** Copy [`src/providers/_template.py`](src/providers/_template.py) to `src/providers/<name>.py`. The template documents every part:

| Part | What it does |
|---|---|
| `NAME`, `SIGNAL` | The display name, and the confidence field the review rule uses |
| `schema_for(target)` | What to send for a document type. `target` is `{'type': 'invoice', 'schema': <data/schemas/invoice.json>}` |
| `run(pdf_path, schema)` | Sends one document and returns the raw response, unmodified |
| `flatten(raw)` | Returns `{path: (value, confidence)}`: paths such as `invoice_number`, `line_items[2].amount` or `diagnosis_codes[3]`, confidence scaled to 0–1 or `None` |
| `REVIEW_RULE`, `REVIEW_SOURCE`, `automate(confidence, label=None)` | The review setting your documentation recommends for accuracy-critical work, where it says so, and the rule itself: `True` sends a value straight to the database |
| `CITATIONS` | Off here. Benchmark 2 turns it on to ask for bounding boxes |

For example, `flatten()` on an invoice returns entries like `{'invoice_number': ('Y1-70Z3S', 0.97), 'line_items[0].amount': ('2341.65', 0.88), 'purchase_order_number': (None, 0.99)}`. Rows can come back in any order, since they're matched to the ground truth by content.

**2. Try a few documents.** `python run.py <name> invoice-01 receipt-03` runs only those documents and saves the raw responses to `results/runs/<name>/`, with the exact schema sent beside each. Then `python check_adapter.py <name> invoice-01 receipt-03` checks the adapter against them: every part is there, every path is in the schema, confidences are in range, and how many values came back and how many are right.

**3. Run everything.** `python run.py <name>` runs the rest (finished documents are kept; `--pilot` runs a 20-document subset). Then:

- `python score.py` rescores every provider into `results/results.csv`. Score only complete runs: a provider with a partial run is listed beside the others.
- `python charts.py` updates the results page data and the results and review-rule tables in this README and SCORING.md.
- `python chart_images.py` updates the chart images above.
- `python error_review.py` builds a page of sample errors with crops of the damaged pages (`results/error-review/`, not committed), for checking that each error is fair.

**4. Submit it.** Open a pull request with the adapter, the raw responses and the regenerated results. We rerun every submission before the results change. The rules: one configuration per document type, no special-casing of individual documents, public APIs only, and schemas that describe the fields a business needs rather than the published documents. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

## Limitations

- Documents are generated. Layouts follow public documents, and damage follows real scanning and copying, but real paper has more varied failure modes.
- One run per provider. Run-to-run variation isn't measured yet.
