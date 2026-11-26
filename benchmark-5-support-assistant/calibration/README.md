# Benchmark 5 calibration pack

The pilot has ten distinct source PDFs and 20 pages. Each source document appears once. Seven are digital PDFs. Three are image-only PDFs with different simulated capture conditions. The 36 questions include 32 answerable questions with evidence and four deliberate omissions. The [methods brief](methods.html) shows each of the ten scenarios, the attribution controls and the plan for a separate scored corpus of about 90 pages.

## Authoring principle

Start from a document’s ordinary job and intended reader. The dosing technician needs meter setup, acceptance limits and fields for the work record. The return clerk needs kit and depot directories, booking information and a process for held stock. Give each source its own fictional issuer, document number, release information and supporting sections. Add the benchmark question once the ordinary document can support it. Review surrounding material for hidden alternative answers and accidental clues.

## Validate the pilot before provider calls

Review the exact PDFs and questions scheduled for the run. For this pilot, two AI reviewers receive separate groups of documents in fresh contexts. They get page and section locations but do not receive the answer key, source records, or worked examples. Ask for the answer, page, supporting text or calculation, and any readability or ambiguity issue. For missing information, ask which sections they checked.

Compare the recorded answers with the source key, verify the evidence, and recompute the arithmetic. This guided check tests whether an AI reviewer can read and interpret the specified evidence. It does not measure human readability, retrieval performance, or an independent human answer baseline. Resolve any disagreement about the answer, interpretation, or legibility before sending a document to a parser provider, including a smoke test. If a question or PDF changes, have the affected items reviewed again and rerun the local reference controls on that version. Record the reviewed input hashes with the sign-off.

The [pilot readability record](readability-review.json) includes the evidence reported for all 36 questions and the hashes of the reviewed PDFs and key. The review prompted three wording edits. A fresh reviewer checked those three questions using the same PDFs.

## Reproduce the pilot

Use the repo's Python requirements, Playwright Chromium, and Poppler. From the Benchmark 5 directory:

```sh
python src/calibrate.py --build
python src/run_calibration.py --oracle --output /tmp/b5-exact-blocks.json
python src/run_calibration.py --reference --fixed-pages --output /tmp/b5-reference-fixed.json
python src/run_calibration.py --reference --output /tmp/b5-reference-retrieved.json
python src/run_calibration.py --pages /path/to/provider-pages --fixed-pages --output /tmp/b5-provider-fixed.json
python src/run_calibration.py --pages /path/to/provider-pages --output /tmp/b5-provider-retrieved.json
```

The PDF builder uses the source records in `cases.json`. For designated documents, the builder rasterizes at 192 dpi and calls the [Benchmark 1 damage generator](../../benchmark-1-scanned-docs-to-db/data/generator/damage.py). The type and random seed are recorded in `cases.json`; one seeded random sequence produces both pages for each document.

| Document | Treatment | Evidence to check on the distributed PDF |
|---|---|---|
| Arvetch runtime guide | Toner fade (`faded`) | The reserve term `E − R` and the work-order values on page 2 |
| Drelco dispatch bulletin | Phone photo (`phone`) | The amber row, its “Do not restart” instruction, and the 25-minute follow-up window |
| Vennicar calibration worksheet | Third-generation photocopy (`copy3`) | The difference between `0.075` and `0.75` L/min and the conversion factor on page 2 |

Archive the exact input PDFs for each run, since renderers may add variable metadata.

Provider page files use the source document ID as the filename, such as `power-guide.json`. Each contains an array of objects with one-based `page` and `text`. Preserve tables, formula representations and reading order as the parser returns them, without external OCR or semantic repair. Missing pages contribute no passages. Log all failures, timeouts and retries. See [Benchmark 3](../../benchmark-3-customer-waiting/) for timing boundaries.

## Separate the causes

The exact-block control sends the annotated text blocks and makes the underlying equation or cell available without retrieval. The four other commands cross faithful text and parser text with fixed evidence pages and normal retrieval. In the fixed-page arms, both versions supply the same annotated page IDs in the same order. A missing parsed page stays missing and is recorded in the audit. The two fixed-page arms and exact-block control run answerable questions only. The retrieved arms additionally evaluate abstention on omitted facts.

Normal retrieval ranks up to three pages by shared question terms and breaks ties by document ID and page. The logged page IDs are diagnostic. Inspect the returned text for content fidelity whenever the relevant page arrives but the answer is wrong.

Give a version-pinned answer model the saved system prompt and each request's question and passages in order. Use fresh contexts, a fixed input budget and generation settings, and disable tools and external retrieval. Keep the audit and key outside the model input. Archive raw calls, then save answer text as a JSON object keyed by question ID and rerun the same command with `--answers /path/to/answers.json` and a new output file. Scoring accepts equivalent decimal numbers and normalizes Unicode, case and whitespace. Missing answers count as incorrect. Report both answerable and omission results, plus page coverage and parser failures.

Before external testing, predeclare repeats and run the same schedule for every provider. A practical pilot is three independent parser runs on all ten PDFs, followed by three independent answer requests for a prespecified subset of baseline and complex questions on identical saved passages. Keep every replicate. Exact inputs and outputs allow deterministic replay of retrieval and scoring. Hosted services may vary on fresh calls.

## Freeze the scored set

Repeat the same blind review and sign-off on the scored PDFs and questions before their first provider run. For the scored run, build roughly 45 new two-page source documents and split by source family. Log provenance for reused assets, freeze settings and input files before seeing scored outputs, and publish results per challenge with document-level denominators. Treat uncertainty estimates as exploratory and keep all questions and providers together when resampling source documents.
