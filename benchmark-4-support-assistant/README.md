# Benchmark 4: Parsing for AI Assistants

An assistant that answers questions from manuals and handbooks is only as good as the parsed text it searches. If a parser drops a footnote, shifts a column or flattens a fraction, the assistant either can't find the answer or gives a wrong one with confidence.

In this benchmark, each provider parses the same 136 scanned handbook pages. The same chunker and search pick the 10 chunks that best match each question, and Claude Haiku 5.5 answers from those chunks only. Every question has one answer printed on one page, so each answer is checked against the key with exact rules. Only the parser changes. The full scoring rules are in [SCORING.md](SCORING.md), and the results page is [results/index.html](results/index.html).

42 documents · 136 pages · 372 questions · 8 layout families · 4 providers

1. [Results](#1-results)
2. [The data](#2-the-data)
3. [Scoring](#3-scoring)
4. [Running it and adding a provider](#4-running-it-and-adding-a-provider)

## 1. Results

### How often does the assistant give a wrong answer?

Every answer is one of three things. It is correct. It is wrong, which is the worst outcome: it reads like a right answer, so the customer acts on it. Or the assistant says the text doesn't answer the question, and the customer has to ask someone.

![Wrong when it answered, left unanswered and correct, for each provider](results/charts/outcomes.png)

The bars show the first of four reader runs, with the range across the four runs under each. The reader's own answers vary a little from run to run: on the reference transcript itself it misses one or two of the 372 questions per run.

### Which layouts cause the misses?

![Questions missed by layout and provider](results/charts/by-layout.png)

## 2. The data

Every page recreates the layout of a page from a public-domain US government publication, filled with generated values:

| House style | Recreates | Documents | Layouts it carries |
|---|---|---|---|
| Maintenance practices | FAA AC 43.13-1B | 5 | Two-column text, lookup tables, footnoted tables, steps across the column break, grouped headers, tables that continue onto the next page, sideways charts |
| Weights and measures code | NIST Handbook 44 | 5 | Coded paragraphs, multi-level tolerance tables, footnoted tables, sideways tables, continued tables |
| Wire tables | NBS Handbook 100 | 5 | Two-column text with labelled formulas, small-print tables of 12 columns, footnoted tables |
| Flow tables | NACA Report 1135 | 5 | Two columns of numbered equations, 9-column tables in small type that continue without their headings |
| Engineering handbook | DOE-HDBK-1012 | 5 | Numbered equations with symbol lists, property tables with grouped headings, lookup tables |

Questions by layout family:

| Family | What the parser has to keep | Questions |
|---|---|---|
| Lookup | A value in an ordinary ruled table | 40 |
| Columns | The order of steps that run across a column break | 20 |
| Hierarchy | A value under two or three levels of headings, in a row group | 45 |
| Continuation | A row on a page whose table headings were printed on the page before | 30 |
| Dense | A value in a small-print table of near-identical numbers | 25 |
| Footnote | A marked cell whose note gives the value that applies | 30 |
| Equation | The numerator, denominator or subtracted term of a displayed formula | 38 |
| Rotation | A value in a table printed sideways | 20 |

The dataset has two sets, marked in `manifest.json`:

| Set | Documents | Pages | Questions | What it is |
|---|---|---|---|---|
| Base | 25 | 85 | 248 | All eight layout families across the five house styles |
| Hard layouts (`hard-1`) | 17 | 51 | 124 | Only the layouts where parsers differ: footnoted tables, continued tables, labelled formulas and small-print tables, in the first four house styles |

Each set is searched as its own corpus, so adding a set never changes which chunks an earlier set's questions retrieve. The questions-by-layout table above counts the base set; the hard-layouts set adds 33 continuation, 30 equation, 25 dense, 23 footnote and 13 lookup questions.

- **Exact ground truth.** Values come from a seeded generator, not from the source documents. Every printed value is read back from the rendered page and checked against the record, and each answer appears exactly once on its page.
- **Image only.** Every PDF page is one 192 dpi image with no text layer, so every provider has to read the pixels.
- **Damage capped at readable.** 36 documents carry Benchmark 1's damage (fax, photocopy, phone photo, faded toner, low-resolution scan); 6 are clean rasters. Small print and sideways tables get the milder version of each kind, as in Benchmark 1, and every damaged answer was checked for readability.
- **Real surrounding text.** The running text on each page is taken from the same public-domain source, and no passage appears twice in the dataset. It is never scored.

Files in [data/](data/): `documents/` (the PDFs), `questions.json` (every question and its answer), `reference-pages.json` (a faithful transcript of every page), `manifest.json` (each document's house style, source, damage, page count and PDF digest) and `generator/` (the code that builds it all).

## 3. Scoring

Every answer gets one of three outcomes:

| Outcome | Meaning |
|---|---|
| Correct | The answer matches the key |
| Wrong | A value, formula term or step that isn't the answer. The worst outcome, reported on its own |
| Not in the text | The assistant says the excerpts don't answer the question |

The two kinds of miss are reported separately, not combined into one weighted number.

Three controls keep the score honest:
- **A perfect parse answers almost everything.** The reference transcript goes through the same search and reader. Over four reader runs it answered 370, 371, 370 and 370 of the 372 questions, and the run fails if it loses more than 1 in 100. That is the reader's own noise; a provider's misses beyond it come from the parse.
- **The reader can't guess.** It also answers broken copies of the reference (answer deleted, table values moved one column, note or formula term removed) and is credited for almost none of them.
- **The scorer is proven first.** [src/controls.py](src/controls.py) checks that the reference transcript scores 372 of 372 at the page level and that 736 deliberate corruptions and notation checks each land in their expected outcome.

What counts as correct for each kind of question, the notations accepted, and why 10 chunks are retrieved are all in [SCORING.md](SCORING.md).

## 4. Running it and adding a provider

Python 3 with `requests`, `python-dotenv` and `numpy`; the reader needs `anthropic` (or a local Claude Code install); rebuilding the data and the chart images also needs `playwright` (Chromium), `Pillow`, `pymupdf` and `jinja2`; retrieval needs Python 3.12 with `fastembed==0.8.1`. API keys go in `.env` at the repository root.

```sh
cd src
python controls.py                       # prove the scorer on the reference transcript
python run.py unsiloed                   # parse every document with one provider
python score.py                          # page-level outcomes for every provider run
python retrieval.py --model-cache DIR --out ../results/reference-retrieval.json                                # the reference
python retrieval.py --provider unsiloed --model-cache DIR --out ../results/runs/unsiloed/retrieval.json       # each provider
python retrieval.py --set hard-1 --model-cache DIR --out ../results/reference-retrieval-hard-1.json            # the hard-layouts set: the reference,
python retrieval.py --set hard-1 --provider unsiloed --model-cache DIR --out ../results/runs/unsiloed/retrieval-hard-1.json   # and each provider
python reader.py full --backend api      # Claude Haiku 5.5 answers every question; fails if the reference loses more than 1 in 100
python reader.py full --backend api --run 2   # optional: ask again (run 3, 4, ...) to see how far the counts move between runs
python charts.py && python chart_images.py   # results/data.js for the results page, and the PNGs above
cd ../data/generator && python build.py  # rebuild the dataset (--set hard-1 rebuilds only the hard-layouts set)
```

`run.py` saves each raw response, the per-page text and the exact configuration sent in `results/runs/<provider>/`, and never overwrites a saved response. `reader.py` saves every prompt and reply in `results/reader/calls/` and never pays twice for the same call.

**To add a provider**, copy [src/providers/_template.py](src/providers/_template.py) to `src/providers/<name>.py`: set the endpoint and settings, cite the page that recommends them for accuracy-critical work in `SETTINGS_SOURCE`, and return each page's text from `pages()`. Run every document, then retrieval and the reader, and open a pull request with the adapter and the saved responses. The rules in the [repository README](../README.md#adding-a-provider-or-updating-one) apply.
