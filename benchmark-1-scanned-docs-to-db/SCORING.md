# How Benchmark 1 is scored

This document is the full scoring process. The [README](README.md) has the results and the overview; the code is `src/score.py` (every value), `src/classify.py` (error types) and `src/charts.py` (the numbers on the results page).

Benchmark 1 asks two questions about the same runs:

- **With a person checking:** at the review setting each provider's own documentation recommends, how many of its errors does the confidence score send to a person, and how many, and how harmful, go straight into the database?
- **With every value accepted:** how accurate is each provider, how harmful are its errors, and how many documents come through with every value right?

## 1. What gets scored

Every field in a document's ground truth is scored, including fields that are blank on the document (an empty "amount paid" box, a bond with no ticker symbol). The ground truth is the record the document was generated from, and every printed value is checked against it when the dataset is built (`verify_printed.py`).

Each provider's response is flattened by its adapter into one `(value, confidence)` per field path, such as `line_items[2].amount`. Table rows are matched to ground-truth rows by content, not position, so a provider that lists rows in a different order isn't penalised. A row the provider leaves out leaves its values unmatched, so they count as not returned.

## 2. Is a value right?

A value is right when it means the same as the ground truth, however it's formatted:

| Rule | Example |
|---|---|
| Case, spacing, commas, `$`, `%` and a trailing period are ignored | `$1,182.05` = `1182.05` |
| Numbers are compared as numbers; accounting parentheses are negative | `(6.82)` = `-6.82` |
| Dates are compared as dates, in any common format | `04/13/25` = `2025-04-13` |
| A value the document itself labels as this field also counts | A PO that prints "Buyer Name: Dana Castellano" beside the buying department |
| An equivalent spelling the record declares counts | ICD-10 `M25561` (as the claim form prints it) = `M25.561` |
| Where one character is readable two ways on the damaged page, either reading counts (section 3) | A blurred `9005806Z` = `90058062` |
| Text plus words printed right next to it counts, unless the extra words are another value from the record | `3 Cheeseburger` = `Cheeseburger` |

Anything else is wrong, including differences that barely matter, such as a full stop for a hyphen or an O for a 0. Those are still errors, but section 5 sorts them into basic and harmful.

## 3. Blank values

Blanks need their own rules, because a blank can be right, wrong, or impossible to judge, and providers handle them differently.

| On the document | Provider returns | Every value accepted | With a person checking |
|---|---|---|---|
| A value | That value | Right | Automated or reviewed, by its score |
| A value | A blank, with a score | Wrong: the database is missing it | Automated (a missing value in the database) or reviewed, by its score |
| A value | Nothing: no value, no score | Wrong | Sent to review, since a value with no score always goes to a person. It counts as caught, although no confidence score flagged it; the results list how many errors were caught this way |
| Blank (an empty box, a bond with no ticker) | A blank | Right | Automated or reviewed, by its score; a blank with **no score goes to review** |
| Blank | A value | Wrong (for example, an address read into an empty PO number box) | Automated or reviewed, by its score |
| Obscured by damage | A blank or the correct value | Right | By its score |
| Obscured by damage | A wrong value | Wrong | By its score |

**Obscured values.** A value that damage has made impossible to see is labelled `obscured` in the ground truth. Damage is capped at "partly readable" and every value is screened before any provider runs (section 7), so this label is rare. Business-documents-v1 has none.

**Blanks without a score.** Some providers attach confidence to a citation, and a blank field has nothing on the page to cite. Reducto does this: its docs say a field's citations are empty when the value "was inferred rather than found directly in the document". Its correct blanks are still right when every value is accepted. With a person checking, they go to review, because a pipeline can't automatically trust a value that has no score. That's how the product behaves, not a scoring choice.

**Unreadable labels.** Damage can wipe out a field's label while its value survives, leaving a value nobody can place. Where a provider leaves such a field blank, the label is checked on the damaged page, and if it's unreadable the blank counts as right. These fields are listed as `label_unreadable` in the ground truth. A wrong value there is still wrong: putting a report ID in the policy number box is a confident mistake, whatever the labels look like.

**Unreadable values.** A few values are past partly readable: damage turned one character into another, so a person would read the same thing (a thermal 22.48 that reads 22.49). These are listed as `unreadable` in the ground truth and not scored. [The data README](data/README.md#readability-check) lists them.

**Ambiguous characters.** Where damage or handwriting leaves one character of a value readable two ways (a blurred Z that could be a 2, a handwritten 0 that could be an O), both readings count as right. The rest of the value still has to match. These are listed as `ambiguous` in the ground truth, with the other reading that is accepted, and [the data README](data/README.md#readability-check) lists them.

**Partly readable values.** A value a careful reader can make out with effort is never treated as blank. Returning a blank for it is wrong, just as a misread is.

## 4. With a person checking

Values a provider's confidence score flags go to a person who checks them against the page; the rest are written straight to the database. A business would use the review setting the provider's documentation suggests for accuracy-critical work, so each provider runs at that setting. Each adapter states it (`REVIEW_RULE`, `REVIEW_SOURCE` and `automate()` in `providers/<name>.py`), scaled to 0–1 where the score is numeric. A value with no score always goes to review.

A provider that returns no confidence score on any value has nothing to flag, so it has no review step: every value is written straight in, and every wrong value counts as one that reached the database. Sending every value to a person isn't a review setting. It is the workflow without automation, and it would score zero errors for any provider.

<!-- table:review-rules -->
| Provider | Rule | Source |
|---|---|---|
| Unsiloed | Review anything scored below 0.90 | unsiloed.ai/docs/api-reference/jobs/results, confidence scores: only 0.9-1.0 is "very likely correct" |
| Extend | Review any review-agent score of 4 or below | docs.extend.ai, Review Agent: "Score <= 4: Consider reviewing if you are extremely sensitive to accuracy" |
| LlamaExtract | Review anything scored below 0.80 | developers.llamaindex.ai, Extract extensions, confidence scores: worked example "With a review threshold of 0.8"; the docs leave the threshold to the application |
| Reducto | Review anything Reducto labels "low" confidence | docs.reducto.ai, citations: confidence "high" or "low"; no extraction threshold documented |
| LandingAI | No review step: no confidence score is returned, so every value is written straight in | docs.landing.ai/dpt3/extract-response (leaves are {value, ranges}); docs.landing.ai/dpt3/parse-response: "DPT-3 Pro does not include confidence scores" |
<!-- /table:review-rules -->

A provider can change its rule by pull request, citing its documentation.

Three numbers come out of this:

- **Errors caught:** the share of the provider's errors its setting sends to a person instead of into the database.
- **Errors that got in:** the errors written straight to the database, split into harmful and basic (section 5). Harmful errors that got in are the costliest result: a wrong value with no warning.
- **Values reviewed:** the share of all values sent to a person. Catching errors costs checking time, so this is shown next to the errors caught.

## 5. With every value accepted

No confidence scores and no one checking: every extracted value goes into the database as it is.

**Accuracy** is the share of all values that are right under sections 2 and 3.

**Error types.** Every wrong value is put in one category by rules only (`classify.py`), so the audit is repeatable. The categories fall into two kinds:

- **Basic:** wrong, but easy to spot or fix. The value still identifies the right thing, or the gap is visible.
- **Harmful:** a wrong value that looks right. It points to the wrong record, amount or name, and nothing downstream notices.

| Category | Kind | What it means |
|---|---|---|
| Formatting only | Basic | Every letter and digit is right; only punctuation or spacing differs |
| Right value plus nearby text | Basic | The whole right value, with a printed count or note next to it attached |
| Equivalent character (depends on font) | Basic | Characters drawn the same in many fonts (0/O, 1/I/l); a format check catches it |
| Left blank | Basic | Blank although the document has a value; the gap is visible in the database |
| Look-alike character in an ID | Harmful | A different character in an identifier (S/5, Z/2, B/8); it points to the wrong record |
| Wrong ID | Harmful | An identifier with characters missing, added or replaced |
| Different value | Harmful | A different value altogether, such as text from another field, or a value where the document is blank |
| Misspelled text | Harmful | Text spelled differently, often "corrected" into a more common word |
| Wrong digit in a number | Harmful | A valid-looking wrong figure in an amount, quantity or date that flows into totals |

Identifiers made only of digits (an NPI, a claim number) count as identifiers, not numbers; the schema's field type decides. The counts per category are published with the results.

## 6. Documents fully correct

The share of documents with no wrong value at all, with every value accepted. One wrong total spoils an invoice even if its other 40 values are right. So does an extra table row: a returned row that matches no row in the ground truth, such as a cash balance listed as a holding with no CUSIP, quantity or price. Extra rows don't count against value accuracy, because they have no expected value to compare with. Every one is listed in `results/extra_rows.csv`. The results page leads the every-value-accepted view with this count and shows each provider's value accuracy alongside it, since accuracy percentages tend to sit close together. Wrong values per 1,000 extracted are in the page's data appendix.

## 7. Readability check

Damage is capped at "partly readable": a careful person can still make out every value, even if a few characters take effort. Before any provider runs, every value is screened:

1. A vision model sees a crop of the damaged page with the value outlined. It's asked whether the outline reads the true value, and whether it reads a decoy with one character changed. A value passes when the model is sure of the true value and not the decoy.
2. Flagged values are checked for readability at full resolution, and the damage or template is eased when values have gone past partly readable. [The data README](data/README.md#readability-check) records what was checked and what was changed.

## 8. Provider notes

- **Unsiloed** returns `score.extraction_score` for every field, including blanks.
- **Reducto** puts its confidence inside citation objects (`granular_confidence.extract_confidence`, falling back to `parse_confidence` where that is null), so citations stay on. Blank values come back without a citation and so without a score (section 3).
- **LlamaExtract** returns `field_metadata` `confidence` for every field.
- **Extend** returns `reviewAgentScore` from 1 to 5, scaled to 0–1. Its docs describe it as the replacement for OCR and logprob confidence.
