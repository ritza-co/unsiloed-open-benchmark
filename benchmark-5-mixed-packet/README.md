# Benchmark 5: Packet Splitting

A batch of documents for a loan or claim file arrives as one scanned PDF. Before anyone can work on it, each document in it has to be found, named and sent to the right team: pay stubs to income, the Closing Disclosure to disclosures, the medical bills to the medical team. A page sent to the wrong type is extracted into the wrong fields or lands in the wrong queue, where someone has to go looking for it, or a decision gets made without it.

In this benchmark, each provider gets the same four scanned packets and the same filing rules, and every page is checked against the type its document belongs to. Only the document processor changes. The full scoring rules are in [SCORING.md](SCORING.md), and the results page is [results/index.html](results/index.html).

4 packets · 124 pages · 70 documents · 37 document types · 5 providers

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

### How many pages reach the right team?

![Pages sent to the right document type, best first](results/charts/right-pages.png)

<!-- table:headline -->
|  | Extend | Reducto | LlamaSplit | LandingAI | Unsiloed |
|---|---|---|---|---|---|
| Pages sent to the right type | **100.0%** | **100.0%** | **96.8%** | **96.0%** | **87.1%** |
| Pages sent to the right type, of 124 | 124 | 124 | 120 | 119 | 108 |
| Documents with every page right, of 70 | 70 | 70 | 67 | 67 | 58 |
<!-- /table:headline -->

The packets are built around pages that are hard to route, so these shares are lower than an ordinary file would give. Each provider was run once.

### Which pages go wrong?

Every page is tagged with the main thing that makes it hard to route. The counts are the pages each provider sent to the wrong type.

![Pages sent to the wrong type, by what makes the page hard](results/charts/by-challenge.png)

<!-- table:challenges -->
| What makes the page hard | Pages | Extend | Reducto | LlamaSplit | LandingAI | Unsiloed |
|---|---|---|---|---|---|---|
| Near-miss | 13 | 0 | 0 | 0 | 4 | 7 |
| Inside page | 10 | 0 | 0 | 2 | 1 | 4 |
| Weak title | 9 | 0 | 0 | 0 | 0 | 1 |
| Fax cover sheet | 6 | 0 | 0 | 2 | 0 | 0 |
| Look-alike | 61 | 0 | 0 | 0 | 0 | 1 |
| Plain | 25 | 0 | 0 | 0 | 0 | 3 |
<!-- /table:challenges -->

### Every page that was sent wrong

<!-- table:errors -->
**LlamaSplit**

| Packet | Page | What it is | Filed as | Should be |
|---|---|---|---|---|
| loan-01 | 31 | Fax cover sheet | Other | Fax cover sheet |
| claim-02 | 23 | Fax cover sheet | Wage verification | Fax cover sheet |
| claim-02 | 33 | Demand letter: a page that looks like a medical bill on its own | Medical bill | Demand letter |
| claim-02 | 34 | Demand letter: a page that looks like a medical bill on its own | Medical bill | Demand letter |

**LandingAI**

| Packet | Page | What it is | Filed as | Should be |
|---|---|---|---|---|
| loan-01 | 12 | Classic card statement | Bank statement | Other |
| loan-01 | 13 | Classic card statement | Bank statement | Other |
| loan-01 | 32 | ALTA buyer's settlement statement | Closing Disclosure | Other |
| loan-01 | 33 | ALTA buyer's settlement statement | Closing Disclosure | Other |
| claim-02 | 33 | Demand letter: a page that looks like a medical bill on its own | Medical bill | Demand letter |

**Unsiloed**

| Packet | Page | What it is | Filed as | Should be |
|---|---|---|---|---|
| loan-01 | 2 | Verification of employment: a page that looks like a pay stub on its own | Pay stub | Verification of employment |
| loan-01 | 12 | Classic card statement | Credit report | Other |
| loan-01 | 13 | Classic card statement | Credit report | Other |
| loan-01 | 32 | ALTA buyer's settlement statement | Closing Disclosure | Other |
| loan-01 | 33 | ALTA buyer's settlement statement | Closing Disclosure | Other |
| loan-02 | 11 | Verification of employment: a page that looks like a pay stub on its own | Pay stub | Verification of employment |
| claim-01 | 12 | Closed rental invoice | Repair estimate | Other |
| claim-01 | 19 | Hospital bill | Medical bill | Hospital bill |
| claim-01 | 22 | Explanation of benefits | Medical bill | Other |
| claim-02 | 12 | Letter of representation | Fax cover sheet | Letter of representation |
| claim-02 | 19 | Explanation of benefits | Medical bill | Other |
| claim-02 | 20 | Medical bill | Hospital bill | Medical bill |
| claim-02 | 22 | Hospital bill: fed upside down | Police crash report | Hospital bill |
| claim-02 | 32 | Demand letter | Letter of representation | Demand letter |
| claim-02 | 33 | Demand letter: a page that looks like a medical bill on its own | Medical records | Demand letter |
| claim-02 | 34 | Demand letter: a page that looks like a medical bill on its own | Medical records | Demand letter |

Extend and Reducto sent every page to the right type.
<!-- /table:errors -->

Half of Unsiloed's misses are near-miss documents filed under the type they resemble. Its documentation says pages that fit no category "are still grouped under the closest match", so this is how the product is described to work. The filing rules here include an Other type for exactly these documents, and a page filed under a look-alike type still reaches the wrong team.

### Where the boundaries fell

Not part of the score. A page still reaches the right team when two neighbouring documents of one type come back as one piece, or when one document comes back in two.

<!-- table:boundaries -->
|  | Extend | Reducto | LlamaSplit | LandingAI | Unsiloed |
|---|---|---|---|---|---|
| Documents sharing a piece with a neighbour of the same type | 0 | 0 | 0 | 2 | 6 |
| Documents spread over several pieces of their own type | 1 | 1 | 1 | 10 | 0 |
<!-- /table:boundaries -->

### Result files

| Path | What it is |
|---|---|
| [`results/results.csv`](results/results.csv) | Every page for every provider: its document, type and challenge, the type it was filed as, and the outcome |
| [`results/runs/`](results/runs/) | Every raw API response, next to the exact configuration sent (`<packet>.config.json`) and its score (`<packet>.score.json`) |
| [`results/index.html`](results/index.html) | The results page. Download the `results/` folder and open it in a browser |

## 2. The data

[4 packets, 124 pages, 70 documents](data/): two batches of documents for mortgage loan files and two for auto claim files. Every document in a packet belongs to the same case, so the documents read as one file. [The data README](data/README.md) covers the packets, the damage, the ground truth format and the readability check.

The business's filing rules are fixed: the document types in each kind of file, what each one is, and the team it goes to ([`data/taxonomy.json`](data/taxonomy.json)). There are 20 loan types and 17 claim types, and every provider gets all of them.

The batches are built around the pages that are hard to route, and every page is tagged with what makes it hard:
- look-alike types side by side, such as a pay stub, a W-2 and a verification of employment, or a CMS-1500 and a UB-04
- near-miss documents that match no type and go to intake review, such as a 1099 or an explanation of benefits
- pages inside a document that look like another document, such as a bank statement's check images
- titles covered by a sticky note or a stamp, or cut off by the fax
- fax transmissions with cover sheets, and a page fed upside down

All values are generated and fictional.

## 3. Scoring

[SCORING.md](SCORING.md) has the full rules. In short:

- **The headline is the share of pages sent to the right type.** Each type in the filing rules is one schema and one team's queue. A page is right when the piece holding it has the page's document type.
- **Three ways to be wrong.** The piece has another type, the provider returns no type the rules know, or the page isn't in any piece.
- **Boundaries don't count.** Two pay stubs returned as one pay-stub piece still reach the pay-stub schema. The two boundary counts above are reported for information only.
- **Not scored.** Blank pages.

## 4. Running it and adding a provider

From `src/`, with the API keys in the `.env` file at the repository root:

```sh
python tests/test_score.py            # the scorer gives the right answer on the ground truth and on known mistakes
python check_adapter.py <provider>    # checks an adapter offline; --run also sends the pilot
python run.py <provider> --pilot      # the pilot: claim-01's 4-page emergency room record, cut out on its own
python run.py <provider>              # every packet in paths.PACKETS
python score.py [provider ...]        # add --pilot to score the pilot
python charts.py && python chart_images.py   # results.csv, the results page data, the tables above and the PNGs
```

Raw responses are saved unmodified to `results/runs/<provider>/`, next to the exact configuration sent. The only edit is cutting the signed query strings, which carry temporary credentials, from S3 links.

Each provider owns its adapter in `src/providers/<name>.py`, following `_template.py`. The adapter chooses the endpoint, whether to split and classify in one call or two, the category names and descriptions it sends, and the settings. It turns the response into page ranges with a type from the filing rules. One configuration per kind of file, with nothing specific to a packet. The rules in the [repository README](../README.md#adding-a-provider-or-updating-one) apply.

How each provider was called:

<!-- table:methods -->
- **Extend**: One async split run: split and classify with splitClassifications. docs.extend.ai/splitting/overview ("loan packages, claim files"); docs.extend.ai/api-reference/endpoints/split/create-split-run
- **Reducto**: One call: /split_async with Deep Split, one section per type, partition_key per document. docs.reducto.ai/split (partition_key for repeating sections, async); docs.reducto.ai/configs/split/deep-split (claim packets, loan files); docs.reducto.ai/classify/overview ("Split works best when you have multi-document packets")
- **LlamaSplit**: One call: Split with our categories (agentic parse tier). developers.llamaindex.ai/llamaparse/split/ (overview), /llamaparse/split/response-format/, /reference/python/resources/split/methods/create/, /llamaparse/parse/guides/tiers/ (agentic for scanned pages)
- **LandingAI**: Two calls: a Parse Job, then Split on its Markdown, one Split Type per type with an identifier. docs.landing.ai/dpt3/split (Split Rules, identifiers, 19 Split Types, `uncategorized`); docs.landing.ai/dpt3/overview ("Use when one file contains several documents")
- **Unsiloed**: One call: /splitter splits and labels each part. unsiloed.ai/docs/api-reference/splitting/split-document; unsiloed.ai/docs/document-processing/splitting/quickstart (pages that fit no category go to the closest match)
<!-- /table:methods -->

Each adapter's docstring cites the documentation behind every choice.

## Limitations

- **Four packets.** Two providers sent every page right, so this dataset can't tell them apart, and one difficult document can move another provider's count by several pages.
- **Hard pages on purpose.** Most pages test something, so the error counts say which kinds of page a provider gets wrong, not how often it would be wrong on an ordinary file.
- **One run per provider.** Run-to-run variation isn't measured.
- **Documents are generated,** as in the other benchmarks.
