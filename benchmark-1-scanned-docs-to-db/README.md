# Benchmark 1: Scanned Documents into a Database

A business uses a document extraction API to pull values from scanned paperwork into its database, and uses the confidence score to decide what a person checks first. A wrong value with high confidence goes into the database as incorrect data.

> At the review setting each provider's documentation recommends, how many errors reach the database, and how harmful are they?

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

90 documents, 4,027 values per provider. Each provider runs at the review setting its own documentation suggests for accuracy-critical work.

| Provider | Errors flagged for review | Errors that got into the database | of them harmful | Values sent to review | Values right | Documents entirely right |
|---|---|---|---|---|---|---|
| Unsiloed | 34 of 48 (71%) | 14 | 13 | 11.9% | 98.8% | 68 of 90 |
| Extend | 17 of 71 (24%) | 54 | 51 | 0.6% | 98.2% | 63 of 90 |
| LlamaExtract | 0 of 73 (0%) | 73 | 69 | 0.3% | 98.2% | 65 of 90 |
| Reducto | 1 of 119 (1%) | 118 | 108 | 1.6% | 97.0% | 58 of 90 |

**How many errors does the review setting catch?** Every error the confidence score flags goes to a person instead of the database.

![Share of each provider's errors sent to a person](results/charts/errors-caught.png)

**Which errors got in, and how bad are they?** Harmful errors look like valid values (a wrong digit in an amount, a look-alike character in an ID), so nothing downstream notices. Basic errors are easy to spot or fix (formatting, a blank field).

![Errors that went straight into the database, harmful and basic](results/charts/errors-got-in.png)

![Errors by type for each provider](results/charts/errors-by-type.png)

**What is the raw accuracy of each provider?** With no review at all, how many documents come through with every value right.

![Documents with every value right](results/charts/documents-right.png)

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
- **Got in or caught.** Each provider's review rule, from its own documentation, decides whether a value goes straight into the database or to a person. The rule and its source are in each adapter.

  | Provider | Review rule | Confidence signal |
  |---|---|---|
  | Unsiloed | Review anything scored below 0.90 | `score.extraction_score` |
  | Extend | Review any review-agent score of 4 or below | `reviewAgentScore` (1–5) |
  | LlamaExtract | Review anything scored below 0.80 | `field_metadata` `confidence` |
  | Reducto | Review anything Reducto labels "low" confidence | citation `confidence` label |

- **Harmful or basic.** Every error is sorted into a type by fixed rules (`src/classify.py`). Types that look like valid data are harmful; types that are easy to spot or fix are basic.
- **Not scored.** 8 values damage made unreadable to a person too.

## 4. Running it and adding a provider

The documents, schemas, ground truth and every raw response are here, so you only need access to your own provider. The scripts are in `src/` and need Python 3 with `requests`, `python-dotenv`, `Pillow` and `numpy`. API keys go in a `.env` file at the repository root.

1. Write `src/providers/<name>.py`, following an existing adapter:
   - `schema_for(target) -> dict`: the schema or configuration to send for a document type.
   - `run(pdf_path, schema) -> dict`: send one document and return the raw response, unmodified.
   - `flatten(raw) -> {path: (value, confidence)}`: one entry per extracted value, such as `line_items[2].amount`, with your documented per-field confidence scaled to 0–1, or `None` where a value has no score.
   - `automate(confidence, label=None) -> bool`, with `REVIEW_RULE` and `REVIEW_SOURCE`: the review setting your documentation recommends for accuracy-critical use, and where it says so.
2. From `src/`: `python run.py <name>` (add `--pilot` for the 20-document pilot subset). Raw responses go to `results/runs/<name>/`.
3. `python score.py`, then `python charts.py` and `python chart_images.py` to update the results page and the charts above. `python error_review.py` builds a page of sample errors with crops of the damaged pages, for checking that each error is fair.

The rules for configurations: one configuration per document type, no special-casing of individual documents, public APIs only, and schemas that describe the fields a business needs rather than the published documents. Open a pull request with the adapter and raw responses to have the results listed; we rerun every submission before the results change. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

## Limitations

- Documents are generated. Layouts follow public documents, and damage follows real scanning and copying, but real paper has more varied failure modes.
- One run per provider. Run-to-run variation isn't measured yet.
