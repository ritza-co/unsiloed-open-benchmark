# How Benchmark 2 is scored

This document is the full scoring process. The [README](README.md) has the results and the overview; the code is `src/score.py`.

## 1. What gets scored

Every value Benchmark 1 scores that has a printed location: 3,974 values on 90 documents. Values the ground truth expects blank, and the values marked unreadable, are left out. Every value is scored on where its highlight points, whether or not the value itself is right; `results/results.csv` records correctness too.

## 2. Where each value is printed

The documents are rendered from HTML, so every value's location is known exactly. When the dataset was built, the renderer recorded the box of each value's element and carried it through the page damage (skew, perspective, scaling) onto the damaged page. That box is narrowed to the run of printed words inside it that spells the value, since an element can be much wider than its text (a right-aligned amount in a wide table cell).

Counting the other words a highlight shows needs every word on the page, and the damaged PDFs have no text layer. `src/words.py` renders each document again from its seed, records every printed word's box and replays the same damage onto them. As a check, the value boxes this produces must match Benchmark 1's ground truth exactly, or the document is rejected. All 90 match. The result is `data/words/<id>.json`.

Boxes are compared as fractions of the damaged page, origin top left.

## 3. Outcomes

Each value gets one outcome. The CSV records its group in the `group` column.

| Outcome | Group | Meaning |
|---|---|---|
| **Usable** | Usable | The highlight covers the value and shows at most 10 other words |
| **Next row** | Misleading | The highlight covers the same field in the immediately preceding or following row of a repeating record |
| **Same line, other column** | Misleading | The highlight lands on different text along the value's line |
| **Other copy** | Misleading | The highlight misses the value but covers the same text printed elsewhere for a different field or row, such as the same description on another invoice row |
| **Elsewhere on page** | Slow | At least one highlight is on the value's page and the more specific outcomes do not apply |
| **Another page** | Slow | Every highlight is on a different page and none covers another copy |
| **No box** | Slow | A value came back with no highlight |
| **Loose** | Slow | The highlight covers the value and shows more than 10 other words, such as a block, table or page |
| **Not returned** | Slow | No value came back, so there is nothing to highlight. It counts as a miss, so returning fewer values can't raise a provider's score |

"Covers" means a highlight lands on the value, in either of two ways:

- highlights on the line of one of the value's printed words span at least 40% of that word's width, or
- a highlight is centred on one of the value's words.

A highlight is on a word's line when it overlaps it vertically by at least half the shorter of the two heights, so a box drawn tight on the ink isn't penalised for the font's line spacing, and a box on the row above or below doesn't count. A highlight on part of a value (the year of a date, the first digits of an amount) counts, since it still shows where the value is.

**Values printed more than once.** Some documents print the same field in two places: an invoice number on the payment stub and in the invoice body, a quantity under both "ordered" and "shipped", a W-2's second copy, the "from" and "to" dates of a one-day service. A highlight on either printing shows the reviewer the value, so it's judged as if it were on the recorded location. `src/reprints.py` finds these by rendering each document again with one field's value changed: every element whose text changes, and that prints exactly the recorded text, is another printing of that field. The result is `data/reprints/<id>.json`, with boxes carried through the same page damage as the words. The value is compared without its formatting, so `$814,892.95` in a summary and `814,892.95` in a table are the same printing. Where the value sits inside a longer run of text, such as a line of a fixed-width report, the changed words themselves are located. A remittance advice prints a "from" and a "to" date for each claim, and when they are the same date both count as the service date.

"Other words" are printed words whose centre falls inside the highlight, apart from the value's own words. The field's label usually falls inside a good highlight too, which the 10-word limit allows for.

For a miss, the scorer checks for another copy first. It then looks for a highlight on a value word's line, outside that word's horizontal range and containing the centre of another word on that line. For a next-row miss, the scorer finds the same ground-truth field in the preceding and following records by index. For `line_items[4].amount`, these are `line_items[3].amount` and `line_items[5].amount`. A word from either field must be on the same page, horizontally aligned with a word of the target value, and on a different line. The highlight must cover at least 40% of that neighboring word. With several highlights, the same-line outcome takes precedence over next row, and either takes precedence over elsewhere on page.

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
- "Other copy" is judged by text matching, after printings of the same field are ruled out. A highlight on a description repeated on another invoice row counts as another copy.
- Next-row scoring requires an annotated field in an adjacent record. Standalone fields and adjacent records with no printed location for that field have no next-row match.
- Same-line placement is inferred from printed word positions. A box in whitespace can count as elsewhere on page even when it is close to the value.
