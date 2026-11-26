# Benchmark 5: Parsing for AI Assistants

A customer asks a question about a product, return or warranty. The assistant searches the parsed support documents and answers from the passages it finds. The headline score is the share of questions answered correctly. Change the document parser while holding the rest of the pipeline fixed.

## Local pilot

The pilot uses three synthetic support PDFs, six pages and nine questions. It covers details in prose, lookups with neighboring table rows, an exclusion and an answer that needs two pages. The corpus and accepted answers live in `data/`. The PDFs are generated from those source records.

From this directory, with the repo requirements installed, Playwright Chromium available and Poppler's `pdftotext` on the path:

```sh
python src/build.py
python src/evaluate.py --reference --output /tmp/b5-reference.json
```

The reference path reads text from the generated PDFs and checks whether the top two retrieved pages include all required evidence. The pilot uses one passage per page, ranks by shared question terms and breaks ties by document ID and page. The output includes the exact passages handed to the answer step. Evidence retrieval measures whether the right page was surfaced. The answer score also captures missing or garbled information on that page.

To evaluate a parser, save one file per document named `<document-id>.json` with an array of `{"page": 1, "text": "…"}` objects. Keep the source PDF's one-based page numbers and preserve tables and reading order as the parser returned them. Missing or empty pages contribute no passages. Use the same model version, prompt, settings and retrieval parameters for each provider. Give the answer model only the question and retrieved passages. Save its short answers as a JSON object keyed by question ID, then score them:

```sh
python src/evaluate.py --parsed-dir /path/to/pages --output /tmp/b5-passages.json
python src/evaluate.py --parsed-dir /path/to/pages --answers /path/to/answers.json --output /tmp/b5-scored.json
```

The scorer checks each short answer against the accepted forms after Unicode, case and whitespace normalization. Missing answers count as incorrect. Model selection, provider adapters and provider runs are pending. This small clean corpus is for checking the pipeline. Expand it with longer documents, readable scans and more competing passages before drawing conclusions about parser performance.

## Provider pilot

Use the same three PDFs for each provider and save the raw responses, settings and normalized pages. Check that the pilot settings return page-level content. Record one timing row per attempt with the document ID, provider and configuration, upload and submission timings, the first terminal observation, result delivery, final outcome and any documented server-side timing fields. Keep client and provider timings distinct as described in [Benchmark 3's timing plan](../benchmark-3-customer-waiting/).

## Calibration pack

The [calibration pack](calibration/README.md) is the next-stage pilot with 20 pages across ten distinct documents. The [methods brief](calibration/methods.html) explains the controls, worked formula examples, and plan for a scored run of about 90 pages.
