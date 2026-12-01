# Document Workflow Benchmarks

Document processing APIs are sold on accuracy, but a business running one in production cares about whether its workflow works: whether extracted values can go straight into its systems or a person has to check them, whether a reviewer can find a value on the page, whether a customer waits too long, and whether an assistant built on parsed documents answers correctly. These benchmarks test extraction and parsing in those workflows, starting with whether the confidence score can be trusted to decide what a person checks.

## Results at a glance

One or two headline numbers from each benchmark. These are summaries: the last column links to each benchmark's full results, which show what sits behind the number, the charts, and every document and answer.

<!-- table:headline -->
| Benchmark | Headline | Unsiloed | Extend | LandingAI | LlamaIndex | Reducto | Full results |
|---|---|---|---|---|---|---|---|
| **1. Confidence scores** | Wrong values that reached the database, of 4,026 (fewer is better) | 13 | 49 | 158 | 65 | 112 | [**Which errors got in, by type, and how each score holds up at the same review workload →**](benchmark-1-scanned-docs-to-db/README.md#1-results) |
|  | Share of each provider's errors its review setting caught | 69% | 23% | 0% | 0% | 1% |  |
|  | Values sent to a person to review | 11.9% | 0.6% | no confidence score | 0.3% | 1.6% |  |
| **2. Traceability** | Values whose highlight shows the value | 99.5% | 95.9% | 91.4% | 97.2% | 93.6% | [**What the reviewer sees when a highlight misses, with examples →**](benchmark-2-review-screen/README.md#1-results) |
| **3. Processing speed** | Median time to extract a document | 35s | 57s | 34s | 101s | 38s | [**Fastest, slowest and every document's time →**](benchmark-3-customer-waiting/README.md#results) |
|  | Median time to parse a document | 31s | 18s | 13s | 44s | 3.3s |  |
| **4. Parsing for AI assistants** | Wrong answers, of 372 questions (fewer is better; range over 4 reader runs) | 3 (2 to 4) | 1 (1 to 4) | 7 (7 to 10) | 9 (9 to 10) | 10 (7 to 10) | [**Which page layouts cause the misses →**](benchmark-4-support-assistant/README.md#1-results) |
|  | Questions left unanswered (fewer is better) | 38 | 31 | 54 | 14 | 9 |  |
|  | Questions answered correctly | 89.0% | 91.4% | 83.6% | 93.8% | 94.9% |  |
| **5. Packet splitting** | Pages sent to the right document type, of 124 | 87.1% | 100.0% | 96.0% | 96.8% | 100.0% | [**Every misrouted page and what made it hard →**](benchmark-5-mixed-packet/README.md#1-results) |
<!-- /table:headline -->

LlamaIndex was tested as LlamaExtract for extraction, LlamaParse for parsing and LlamaSplit for splitting. Every provider ran at the settings its own documentation recommends. No single row ranks the providers overall: they lead on different measures.

## Start here

| Benchmark | Results | Data | Scoring |
|---|---|---|---|
| **1. Confidence scores**: how many wrong values reach the database at each provider's own review setting, and how harmful they are | [Results](benchmark-1-scanned-docs-to-db/README.md#1-results) | [90 damaged documents and their ground truth](benchmark-1-scanned-docs-to-db/data/) | [SCORING.md](benchmark-1-scanned-docs-to-db/SCORING.md) |
| **2. Traceability**: whether the highlight on a value shows where it came from on the page | [Results](benchmark-2-review-screen/README.md#1-results) | [Benchmark 1's documents, plus word boxes](benchmark-2-review-screen/data/) | [SCORING.md](benchmark-2-review-screen/SCORING.md) |
| **3. Processing speed**: how long each provider takes to return results, for extraction and parsing | [Results](benchmark-3-customer-waiting/README.md#results) | [The timed sample](benchmark-3-customer-waiting/data/scenario.json) | [What's measured](benchmark-3-customer-waiting/README.md#whats-measured) |
| **4. Parsing for AI assistants**: whether an assistant answers correctly from each provider's parsed text | [Results](benchmark-4-support-assistant/README.md#1-results) | [42 scanned handbook documents and their questions](benchmark-4-support-assistant/data/) | [SCORING.md](benchmark-4-support-assistant/SCORING.md) |
| **5. Packet splitting**: whether each page of a scanned loan or claim file is sent to the right document type | [Results](benchmark-5-mixed-packet/README.md#1-results) | [4 scanned packets and their ground truth](benchmark-5-mixed-packet/data/) | [SCORING.md](benchmark-5-mixed-packet/SCORING.md) |

Each benchmark folder has the same layout: `results/` (scored values, raw API responses, charts), `data/` (what goes in) and `src/` (the code). Its README covers running it and adding a provider.

## The series

Each benchmark is one business scenario with a fixed pipeline: the documents that arrive, the output the business needs, the review step and the scoring. Only the document processor changes between providers.

| Benchmark | Scenario | Headline metric | Status |
|---|---|---|---|
| [1. Confidence scores](benchmark-1-scanned-docs-to-db/) | Values are extracted from damaged scans into database tables. Values the confidence score flags go to a person; the rest are written straight in | Wrong values that reach the database at each provider's own review setting, and how harmful they are | Results published |
| [2. Traceability](benchmark-2-review-screen/) | Someone checking a value in the database clicks it, and the source page opens with the provider's highlight on it | Share of values whose highlight lands on the value | Unsiloed, LlamaExtract, Extend and Reducto scored |
| [3. Processing speed](benchmark-3-customer-waiting/) | How long each provider takes to return results once a document reaches its API, for extraction and parsing, at the same configuration as Benchmarks 1 and 4. Upload time is left out | Median seconds from the document being accepted to the result | Results published |
| [4. Parsing for AI assistants](benchmark-4-support-assistant/) | Scanned handbooks are parsed, searched and answered from by an assistant. Only the parser changes, and each answer is checked against a known key | Wrong answers the assistant gives, with the questions it couldn't answer reported beside them | Unsiloed, LlamaParse, Extend and Reducto scored |
| [5. Packet splitting](benchmark-5-mixed-packet/) | A scanned loan or claim file holding many documents is split, and each page is sent to a document type under the business's fixed filing rules | Share of pages sent to the right document type | Unsiloed, LlamaSplit, Extend and Reducto scored |

Every benchmark follows the same five rules, which spell PROOF:

- **Public.** Documents, ground truth, schemas, scoring code and every raw API response are published, next to the exact configuration that produced each response. The only edit to a response is removing the credentials from signed download links. There is no hidden test set.
- **Realistic.** Pages are faxed, photocopied, photographed and faded the way paper is, up to the point where a careful person can still read every value. Values a person couldn't read aren't scored, and where one character can be read two ways either reading counts, so every miss is the provider's.
- **Own settings.** Providers are scored on the confidence signal their documentation recommends, at the review setting it recommends for accuracy-critical work, with the source cited in each adapter.
- **Outcomes.** Each benchmark scores what the business ends up with, not how close the output is to a reference. Any difference from the ground truth is an error, but errors are sorted by rules into kinds, so a stray full stop isn't reported the same way as a wrong amount.
- **Fixed truth.** Documents are generated from a known record, recreating the layout of a public document (an official form, or a document from an open benchmark). Every answer is known exactly, and every printed value is checked against the record when the dataset is built.

## Why another benchmark

Existing document AI benchmarks mostly answer one question: how close is a model's output to a reference answer? That's useful, but it leaves out what decides whether a document workflow works in production:

- **They score the output, not the workflow.** A close match on a page doesn't show whether the confidence score catches the errors that matter (Benchmark 1), whether someone can trace a value back to the page (2), whether a customer waits too long (3), whether an assistant can answer correctly from the parsed text (4), or whether each page of a mixed file reaches the right team (5). Each is its own failure mode, so each gets its own benchmark.
- **They leave out the confidence score.** A provider that is right 98% of the time is only useful in production if its score points to the other 2%, so a person checks those and not everything else. Accuracy benchmarks don't measure that.
- **Parsing is scored by text similarity.** Parsed output is usually compared to a reference text, so a lost table row and a reordered heading can cost about the same. What matters downstream is whether the information survived, so Benchmark 4 checks whether an assistant can still answer each question correctly from the parsed text, which needs each value still attached to its row, column, footnote or formula.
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
- Include the expected output the benchmark scores: the fields a business needs for extraction, or the questions and answers for parsing.
- Keep any damage within "partly readable": a careful person can still make out every value.

Open an issue first describing the documents, which benchmark they're for and their business use, so we can agree the expected output before you build the generator.

**Want to suggest a scenario?** Open an issue with the workflow, what goes wrong when it fails, and the one number that would tell a business which provider to pick.

The scripts need Python 3 with `requests`, `python-dotenv`, `Pillow` and `numpy`; rebuilding a dataset also needs `jinja2`, `playwright` and ImageMagick. API keys go in a `.env` file at the repository root.

## Licence

These benchmarks are built and run by [Ritza](https://ritza.co) for [Unsiloed](https://www.unsiloed.ai). The other providers were configured from their public documentation, and any provider can submit its own configuration (see [Adding a provider or updating one](#adding-a-provider-or-updating-one)).

- **Code** (everything in each benchmark's `src/` and `data/generator/`, and `headline.py`) is under the [MIT License](LICENSE).
- **Data** (the generated documents, ground truth, schemas, questions, scores and charts in each benchmark's `data/` and `results/`) is under [Creative Commons Attribution 4.0](LICENSE-DATA). Credit "Unsiloed Open Benchmark" with a link to this repository.

The raw API responses in `results/runs/` are each provider's own output, published here unmodified for checking. Page layouts follow public documents, credited in each benchmark's data README. The running text in Benchmark 4's pages comes from public-domain US government publications.
