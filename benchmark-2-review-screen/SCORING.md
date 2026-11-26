# How Benchmark 2 is scored

This document is the full scoring process. The [README](README.md) has the results and the overview; the code is `src/score.py`.

## 1. What gets scored

Every value Benchmark 1 scores that has a printed location: 3,974 values on 90 documents. Values the ground truth expects blank, and the 8 values marked unreadable, are left out. Every value is scored on where its highlight points, whether or not the value itself is right; `results/results.csv` records correctness too.

## 2. Where each value is printed

The documents are rendered from HTML, so every value's location is known exactly. When the dataset was built, the renderer recorded the box of each value's element and carried it through the page damage (skew, perspective, scaling) onto the damaged page. That box is narrowed to the run of printed words inside it that spells the value, since an element can be much wider than its text (a right-aligned amount in a wide table cell).

Counting the other words a highlight shows needs every word on the page, and the damaged PDFs have no text layer. `src/words.py` renders each document again from its seed, records every printed word's box and replays the same damage onto them. As a check, the value boxes this produces must match Benchmark 1's ground truth exactly, or the document is rejected. All 90 match. The result is `data/words/<id>.json`.

Boxes are compared as fractions of the damaged page, origin top left.

## 3. Outcomes

Each value gets one outcome:

| Outcome | Meaning |
|---|---|
| **Usable** | The highlight covers the value and shows at most 10 other words |
| **Loose** | The highlight covers the value but also more than 10 other words, such as a block, table or page |
| **Other copy** | The highlight misses the value but covers the same text printed elsewhere on the page, such as a W-2's second copy or a name repeated in a footer. The text can be checked, but not that it came from the right field |
| **Wrong place** | Highlights came back but none covers the value or another copy of it |
| **No box** | A value came back with no highlight |
| **Not returned** | No value at all. Reported beside the ranking, not in it |

"Covers" means a highlight lands on the value, in either of two ways:

- highlights on the line of one of the value's printed words span at least 40% of that word's width, or
- a highlight is centred on one of the value's words.

A highlight is on a word's line when it overlaps it vertically by at least half the shorter of the two heights, so a box drawn tight on the ink isn't penalised for the font's line spacing, and a box on the row above or below doesn't count. A highlight on part of a value (the year of a date, the first digits of an amount) counts, since it still shows where the value is.

"Other words" are printed words whose centre falls inside the highlight, apart from the value's own words. The field's label usually falls inside a good highlight too, which the 10-word limit allows for.

## 4. Provider configuration

Each provider sends the same request as in Benchmark 1, from Benchmark 1's own adapter, with source locations turned on and nothing else changed. Benchmark 1's adapters have a `CITATIONS` switch (off there); Benchmark 2's adapters turn it on and add the code that reads the boxes.

| Provider | Benchmark 1 request plus | Boxes from |
|---|---|---|
| Unsiloed | `enable_citations` | `citation.bbox` divided by `page_width`/`page_height` |
| Reducto | Nothing: citations are already on in Benchmark 1, since Reducto's confidence only exists inside them, so Benchmark 1's responses are reused | `citations[].bbox` (already page fractions) |
| LlamaExtract | `cite_sources` | `citation[].bounding_boxes` divided by `page_dimensions` |
| Extend | `citationsEnabled` | `citations[].polygon` bounding rectangle, divided by page size |

A provider may choose a different way to produce boxes (a separate parse call, or anything else in its public API) through its adapter.

## 5. Limitations

- A value that wraps across lines is judged on its words, but drawn as one box around the whole span.
- The 10-word limit for "usable" is a judgement call. `results/results.csv` keeps the word count, so other limits can be applied.
- "Other copy" is judged on text alone. Where the same text fills two fields (a description repeated on two invoice rows), a highlight on the other row counts as another copy, not the wrong place.
