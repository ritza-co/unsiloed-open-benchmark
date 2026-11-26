# Document Workflow Benchmarks

Document processing APIs are sold on accuracy, but a business running one in production cares about whether its workflow works: whether extracted values can go straight into its systems or a person has to check them, whether a reviewer can find a value on the page, whether a customer waits too long, whether a packet gets filed in the right place, and whether an assistant built on parsed documents answers correctly. These benchmarks test extraction, parsing and packet splitting in those workflows, starting with whether the confidence score can be trusted to decide what a person checks.

## Start here

| Benchmark | Results | Data | Scoring |
|---|---|---|---|
| **1. Scanned documents into a database**: how many wrong values reach the database at each provider's own review setting, and how harmful they are | [Results](benchmark-1-scanned-docs-to-db/README.md#1-results) | [90 damaged documents and their ground truth](benchmark-1-scanned-docs-to-db/data/) | [SCORING.md](benchmark-1-scanned-docs-to-db/SCORING.md) |
| **2. The reviewer's screen**: whether the highlight on a value shows where it came from on the page | [Results so far](benchmark-2-review-screen/README.md#1-results) | [Benchmark 1's documents, plus word boxes](benchmark-2-review-screen/data/) | [SCORING.md](benchmark-2-review-screen/SCORING.md) |

Each benchmark folder has the same layout: `results/` (scored values, raw API responses, charts), `data/` (what goes in) and `src/` (the code). Its README covers running it and adding a provider.

## The series

Each benchmark is one business scenario with a fixed pipeline: the documents that arrive, the output the business needs, the review step and the scoring. Only the document processor changes between providers.

| Benchmark | Scenario | Headline metric | Status |
|---|---|---|---|
| [1. Scanned documents into a database](benchmark-1-scanned-docs-to-db/) | Values are extracted from damaged scans into database tables. Values the confidence score flags go to a person; the rest are written straight in | Wrong values that reach the database at each provider's own review setting, and how harmful they are | Results published |
| [2. The reviewer's screen](benchmark-2-review-screen/) | Someone checking a value in the database clicks it, and the source page opens with the provider's highlight on it | Share of values whose highlight lands on the value | Reducto scored; other providers pending |
| 3. The customer waiting | A customer uploads a W-2, insurance certificate or bank statement during signup, and the form waits for the extracted values. Network time to each provider is measured separately and subtracted, so only processing time counts | How each provider's p95 time to a usable result compares, with failures and timeouts counted | Planned |
| 4. The mixed packet | A 40–150 page loan or claim file arrives as one PDF. Each document in it must be found, named and routed to the right team, whether a provider does that in one call or separate split and classify steps | Documents filed in the wrong place | Planned |
| 5. The support assistant | Manuals, policies and spec sheets are parsed for an AI assistant that answers a fixed set of customer questions. The retriever and the AI model are fixed; only the document processor changes | Questions answered correctly | Planned |
| 6. The long statement | A 20–40 page bank statement or claims ledger must land in a ledger row by row. The document's printed totals check every row | Rows missing or wrong | Planned |

Every benchmark follows the same rules:

- **Exact ground truth.** Documents are generated from a known record, recreating the layout of a public document (an official form, or a document from an open benchmark). Every answer is known exactly, and every printed value is checked against the record when the dataset is built.
- **Realistic damage, capped at readable.** Pages are faxed, photocopied, photographed and faded the way paper is, up to the point where a careful person can still read every value. Anything a person couldn't read is screened out before scoring, so every miss is the provider's.
- **Each provider's own settings.** Providers are scored on the confidence signal their documentation recommends, at the review setting it recommends for accuracy-critical work, with the source cited in each adapter.
- **Every error counts, sorted by harm.** Any difference from the ground truth is an error, but errors are sorted by rules into kinds, so a stray full stop isn't reported the same way as a wrong amount.
- **Everything public.** Documents, ground truth, schemas, scoring code and every raw API response are published, next to the exact configuration that produced each response. The only edit to a response is removing the credentials from signed download links. There is no hidden test set.

## Why another benchmark

Existing document AI benchmarks mostly answer one question: how close is a model's output to a reference answer? That's useful, but it leaves out what decides whether a document workflow works in production:

- **They score the output, not the workflow.** A close match on a page doesn't show whether the confidence score catches the errors that matter (Benchmark 1), whether someone can trace a value back to the page (2), whether a customer waits too long (3), whether each document in a packet is filed in the right place (4), or whether an assistant answers correctly from the parsed text (5). Each is its own failure mode, so each gets its own benchmark.
- **They leave out the confidence score.** A provider that is right 98% of the time is only useful in production if its score points to the other 2%, so a person checks those and not everything else. Accuracy benchmarks don't measure that.
- **Parsing is scored by text similarity.** Parsed output is usually compared to a reference text, so a lost table row and a reordered heading can cost about the same. What matters downstream is whether the information survived, so Benchmark 5 scores the questions an assistant gets right from it.
- **Their ground truth is labelled, not known.** Labels written by people or models carry their own errors, and a benchmark's instructions can contradict its own answers. Generating documents from a known record removes the problem.
- **Their documents are mostly clean.** Born-digital PDFs and clean scans are where providers agree. Faxed, copied and photographed paper is where they differ, and much business paperwork still arrives that way.
- **Every error counts the same.** A single score treats a full stop where the form has a hyphen the same as one wrong digit in an amount, and a highlight one row off the same as no highlight at all. A business doesn't, so errors here are sorted by what they cost.
- **The configuration is chosen for the provider.** When one party runs every provider, the others are stuck with settings they didn't choose. Here each provider owns its configuration and can improve it.

## Adding a provider or updating one

The benchmark fixes **what** each document type needs. Each provider decides **how** to get it, in its own adapter: the schema it sends, the model, the endpoint and the settings. Each benchmark's README has the exact adapter interface and run commands; for Benchmark 1, see [Running it and adding a provider](benchmark-1-scanned-docs-to-db/README.md#4-running-it-and-adding-a-provider).

**To add a provider:**

1. Fork the repository and write `src/providers/<name>.py` in the benchmark's folder, following an existing adapter.
2. Set the review rule your documentation recommends for accuracy-critical work, and cite the page in `REVIEW_SOURCE`.
3. Run every document in the dataset, then the benchmark's score and chart scripts.
4. Open a pull request with the adapter, the raw responses and a changelog entry.

**To update an existing provider:** change its adapter, rerun every document (not a subset), and open a pull request with the raw responses and the results before and after. A provider's own team can also change its review rule, citing its documentation.

We rerun every submission ourselves before the results change. Submissions must follow these rules:

- One configuration per document type. No special-casing of individual documents.
- Public APIs only, at settings any customer can use.
- Schemas describe the fields the business needs. Instructions that name values, layouts or damage in the published documents are rejected.

Every change to a configuration or to the published results is recorded in that benchmark's `CHANGELOG.md`.

## Contributing

**Found a problem?** Open an issue for anything that looks wrong: ground truth that doesn't match the page, text damage has made unreadable, a scoring rule that marks a fair answer wrong, or a provider setting that doesn't match its documentation. Include the benchmark, the document ID, where in it the problem is (a field path such as `line_items[0].description`, a page, or a question) and what you expected. A fix that changes results is rescored for every provider and recorded in the changelog, with the results before and after.

**Want to add documents?** New documents go into a new dataset version, so published results never change underneath anyone. A contribution should:

- Recreate the layout of a public document (an official blank form, or a document from an open benchmark), credited in the manifest, filled with generated values. No real personal or company data.
- Come with a generator, so the generated record is the ground truth and everything printed is checked against it.
- Be a document type a business would realistically process in that benchmark's scenario.
- Include the expected output the benchmark scores: the fields a business needs for extraction, the questions and answers for parsing, or where each document starts and what it is for packet splitting.
- Keep any damage within "partly readable": a careful person can still make out every value.

Open an issue first describing the documents, which benchmark they're for and their business use, so we can agree the expected output before you build the generator.

**Want to suggest a scenario?** Open an issue with the workflow, what goes wrong when it fails, and the one number that would tell a business which provider to pick.

The scripts need Python 3 with `requests`, `python-dotenv`, `Pillow` and `numpy`; rebuilding a dataset also needs `jinja2`, `playwright` and ImageMagick. API keys go in a `.env` file at the repository root.
