# Scoring

**The test behind every rule:** given what the parser returned, would a careful reader answer the question correctly? A rule may accept a different way of writing the same information. It may never fill in information the parser lost.

Every rule below came from reading provider output by hand. If you think a rule credits an answer that an assistant couldn't get right, or fails one that it could, open an issue with the question id and the provider output.

![Parse, retrieve, answer and check: only the parse changes between providers](docs/scoring/pipeline.png)

Every question has one answer, printed once on one page. [data/questions.json](data/questions.json) stores what the scorer needs to find it: the value and unit, the row and column headings, the table, and for other kinds of question the footnote mark, the step before, or the formula part.

## 1. The score

![Each answer is correct, wrong or not in the text; a wrong answer is the worst](docs/scoring/outcomes.png)

The score is the assistant's answer to each question (section 6), sorted into three outcomes:
- **Correct:** the answer matches the key.
- **Wrong:** a value, term or step that isn't the answer. This is the worst outcome, because the customer has no reason to doubt it, so it is reported on its own.
- **Not in the text:** the assistant says it can't answer. The customer is left to ask someone, but isn't misled.

The two kinds of miss are reported separately, not combined into one weighted number, because any weight would be arbitrary.

The reference transcript goes through the same pipeline and answers all but one or two of the 372 questions in each reader run (section 7). A provider's misses beyond that come from a difference in the parse.

**Diagnostics.** The parse is also checked on its own, page by page ([src/scoring.py](src/scoring.py)), and so are the retrieved chunks (section 5). These checks are published to help explain the misses, but they aren't part of the score: the page check reads a table more leniently than an assistant can, for example by searching every table on the page when a caption has come loose. Each check gives one outcome:

| Outcome | Meaning |
|---|---|
| `correct` | The answer is there, tied to the right row and column, note, formula label or step |
| `value_missing` | The value isn't in the text (dropped or misread) |
| `wrong_association` | The value is in the text but not tied to the question's row, column, note or label |
| `reading_order` | Every step is there, in the wrong order |
| `formula_lost` | The formula's terms are under its label, but its fraction, root or subscripts are lost |
| `unscoreable` | Output the scorer can't read (an unclosed table, two values under the same labels); a person checks these |

## 2. What counts as correct

The value alone isn't enough: it has to stay tied to whatever says what it means. The checks read only the provider's text for the answer's page (plus the page before, for a continued table), and never use the answer to repair a broken link.

| Kind | Correct when | Why |
|---|---|---|
| Table value | Exactly one cell sits in the question's row and under its column headings, and equals the value | A number in the wrong row or column is a different fact |
| Unit | The unit is in the cell, its headings or the caption | Confirms it's the right table |
| Footnote | The cell keeps its mark, and the note starting with that mark gives the value and condition | Both notes under a table name the same condition, so only the mark says which one applies |
| Steps | The step asked about comes straight after the step named, under the procedure's heading | Reading a two-column page across the columns gives the wrong next step |
| Formula | The asked part (numerator, denominator or subtracted term) matches exactly, under the formula's label | A flattened fraction no longer says what is divided by what |
| Continued table | Rows on the next page take their column headings from the parser's own table on the page before | The page check asks whether the information is in the parse at all. Retrieval doesn't join pages (section 5) |

When a table's caption has come apart from its grid, the named table is searched first, then the others on the page.

## 3. Same information, different notation

Each notation below was seen in provider output and accepted because it keeps the meaning. Each has a control ([src/controls.py](src/controls.py)): the notation must score `correct`, and the same output with a wrong value must not.

| Notation | Example | Read as |
|---|---|---|
| Math delimiters | `$$…$$`, `\[…\]`, `\(…\)`, MathML, a slash fraction, bare LaTeX | The formula |
| Equation numbers and tags | `\tag{44}`, `\eqno (70)`, `(1-20)`, `\quad [\text{perf}]` | Removed: page furniture |
| Spaced LaTeX | `A _ { c u }` | `A_cu` |
| Look-alike subscript letter | `M꜀` | `M_c` (no Unicode subscript c exists) |
| Label styles | `## Heat rate`, `*Clad fraction*`, `Heat rate.`, `Nozzle-velocity` | The label |
| Heading run into its steps | `### Cable Inspection (1) Move …` | Heading, then step 1 |
| HTML and Markdown tables | `colspan`/`rowspan`, stacked header rows, JSON cells | Heading paths |
| Heading row with an empty corner | `<td></td><th>Design</th>…` | A heading row |
| Heading wrapped onto two levels | `Aluminum tubing › maximum` | The same heading, if the words and order match |
| Banner row across every column | "TORQUE VALUES APPLY TO CADMIUM-PLATED NUTS" | Removed: it names no column |
| Caption as its own small table | an empty table holding the caption | Joined to the next grid, unless that grid names another table |
| Caption in a spanning heading row | `<th colspan="5">Table 4. … – Continued</th>` | The caption |
| Caption wrapped over lines | `Table 6: Overall heat ⏎ transfer coefficients (Btu/hr-⏎ft2-°F)` | One caption; a unit broken at a hyphen is rejoined |
| Continued rows side by side | a captionless block beside a "Continued" block | The same continued table (headings still from the previous page) |
| Empty spacer cells | `<td>Countersunk head</td><td></td><td>5/32</td>` | Skipped |
| Leader dots | `1 grain .....`, `1/4-<br>28 . . .` | Removed; a label broken at a hyphen is rejoined |
| Footnote mark styles | `<sup>¹</sup>`, `¹`, `35.2 1`, `[^1]`, `\*` | The same mark. A plain digit counts only if a note starting with that digit gives the answer |
| Note wrapped over lines | `¹ 0.037 in. when … in an engine ⏎ compartment.` | One note, joined until the sentence ends |
| Mark on its own line | `1 ⏎⏎ 1.4 V applies if …` | The next line is the note |
| Notes run together | `1 Use 1736 lb if … used. 2 Use 425 lb if …` | Split at the sentence end before the mark |
| Unit look-alikes | `(in .- lb)`, `ºF` for `°F`, `Ib` for `lb` | The unit (identical in these typefaces). The value must still match exactly |

## 4. What isn't accepted

These lose information, even though a nearby string is right.

| Output | Why it fails |
|---|---|
| A misread heading (`V/Vc` for `V/ac`, `p/pt` for `ρ/ρt`) | The question's column is gone. Mapping it back is a guess, which belongs to the reader (section 6), not the scorer |
| A different unit letter (`(kb)` for `(lb)`) | Not a look-alike; the unit is lost |
| A mark merged into the number (`35.21` for 35.2¹) | The value is now wrong |
| A mark read as another symbol (`*` or `'` for ¹, `+` for †) | The note no longer matches its cell |
| A subscript read as another letter (T<sub>i</sub> for T<sub>t</sub>, A<sub>0</sub> for A<sub>o</sub>) | A different symbol |
| A doubled unit sign (`ppm/°℃`) | Not the question's unit |
| A dropped caption or formula label | The table or formula can't be identified |

## 5. Retrieval

Reported beside the parse score, never mixed into it. Code: [src/retrieval.py](src/retrieval.py).

| Step | Decision | Why |
|---|---|---|
| Chunking | Each page on its own. Tables split on whole rows, each piece keeping its own caption and headings as returned; prose in 500-token windows with a 64-token overlap | A plain, common setup. Nothing is carried between pages and no notes are attached to tables: that structure has to come from the parser |
| Ranking | BM25 and BGE-small (fastembed 0.8.1, pinned) fused by reciprocal rank; top 10 chunks | The same for every provider |
| Boost | +0.12 per word beyond the first for a chunk containing a 2-5 word phrase from the question | The same for every provider; set on the reference transcript before any provider ran |
| Grading | The scorer's rules, on the retrieved chunks only. A continued table needs its heading page among them | What an assistant would see |

**The chunker links nothing.** Rows printed beside a continued block, with no caption of their own, get no caption in their chunk. Keeping them with their table is the parser's job: any linking rule in the chunker would suit one output format better than another.

**Why 10 chunks.** A continued table's headings are on the page before, so the reader needs chunks from both pages. With fewer than 10, whether the heading page is found comes down to ranking luck, even for a perfect parse. Questions whose evidence is retrieved, in the base set (248 questions):

| | Top 5 | Top 8 | Top 10 |
|---|---|---|---|
| Reference transcript | 224 | 244 | 248 |
| LlamaParse | 213 | 225 | 236 |
| Reducto | 213 | 222 | 227 |
| Unsiloed | 199 | 219 | 226 |
| Extend | 201 | 216 | 223 |

10 is the smallest of these at which a perfect parse loses nothing in retrieval. The same setting applies to every source and to both sets. At 10, the reference transcript's evidence is retrieved for all 124 questions of the hard-layouts set too.

**One corpus per set.** The base set and the hard-layouts set are searched separately (`retrieval.py --set`). Adding a set therefore never changes which chunks an earlier set's questions retrieve, and a rerun of either set reproduces its published retrieval file.

## 6. The reader

The headline: given the chunks retrieved from this parser's output, does an assistant answer correctly? Code: [src/reader.py](src/reader.py). Every prompt and reply is saved in [results/reader/calls](results/reader/calls).

| Step | Decision | Why |
|---|---|---|
| Model | Claude Haiku 5.5 (`claude-haiku-5-5`) for every provider | A small, fixed model stands in for a production assistant and is cheap to rerun |
| Input | The question and the top 10 chunks, nothing else | What the assistant would see |
| Prompt | Answer only from the excerpts; a value belongs to the row and column it's printed under; don't infer, calculate or rebuild anything not shown; end with `ANSWER: <answer>` or `ANSWER: NOT IN TEXT` | Full text is `SYSTEM` in the code. Without the no-inference rule, the reader rebuilds deleted symbols from their definitions. Without the `ANSWER:` line, a reply that restates a whole formula leaves the checker to guess which term is the answer |
| Checking | Only the text after `ANSWER:`. Tables and footnotes: the first number not in the question equals the key. Formulas: the subscripted terms equal the asked part (`T_h`, `Tₕ`, `T_{h}` are the same). Steps: at least 75% of the step's words, and more than any other step | Exact rules; no second model judging the first |
| Backends | `--backend api` (Anthropic API) or `--backend cli` (local Claude Code in print mode, with tools, settings, MCP servers and system prompt removed) | Same model and prompt either way. To reproduce, use the API |

![Three broken copies of the reference transcript](docs/scoring/corruptions.png)

**Can the reader guess?** If it could fill in what a parser lost, weak parsers would score too well. So it also answers three broken copies of the reference transcript's chunks, and should get almost none right:

| Broken copy | Credited |
|---|---|
| Answer deleted | 0 of 372 |
| Part removed | 0 of 141 |
| Values rotated | 8 of 284 |

Rotation can't break every table: in a table whose columns add up (saturated liquid + evaporation = saturated vapor) the reader can rebuild a row by arithmetic. The 8 credited cases are in [results/reader/full.json](results/reader/full.json).

## 7. Controls

[src/controls.py](src/controls.py) runs before any provider is scored and writes [results/controls.json](results/controls.json). All 1,108 checks pass:
- **Reference transcript:** every question scores `correct` (372 of 372).
- **Broken pages:** each is broken the way parsers fail and must get the matching outcome. Swapped columns or a flattened table give `wrong_association`; a dropped footnote gives `value_missing`; a lost mark gives `wrong_association`; a flattened fraction gives `formula_lost`; swapped steps give `reading_order`.
- **Notations:** one check per row of section 3, each with a wrong-value twin that must not score `correct`.

**The reader on a perfect parse.** We built the documents, the questions and the pipeline, so a perfect parse that keeps losing an answer means one of them is wrong, and we fix the cause. The reader's own answers do vary a little between runs, though. Over four runs of the reference transcript it answered 370, 371, 370 and 370 of the 372 questions, and in one run it gave one wrong answer. [src/reader.py](src/reader.py) reports every miss and fails the run when the transcript loses more than 1 question in 100.

**Repeat runs.** `reader.py full --run N` asks every question again. The results page shows the first run with the range across all four, so a difference of one or two answers isn't read as a difference between parsers.

**Questions the transcript can't hold.** In the hard-layouts set, four questions were removed because the reader declined them on the reference transcript itself in two or more of the four runs (`DROPPED` in [data/generator/build.py](data/generator/build.py)): one footnote whose notes print straight after a list of procedure steps, and three rows of one continued table. The rule looks only at the transcript, never at a provider's result.

## 8. Dataset decisions

- **Every answer prints once,** never inside a label, paragraph number or another table, so a value can't be credited from somewhere else.
- **Every table question names its table.** A page can hold two tables with the same row or column labels, and a question that didn't name its table could point at either.
- **Side-by-side continued rows are one table in the reference.** Some continued tables print in two blocks side by side, and only the left block carries the "Continued" caption. A person sees one table, so the reference transcript writes one table. A parser has to work that out from the page.
- **Answers have at least two digits,** so a step or clause number can't be mistaken for one.
- **Both notes under a table share one condition** ("¹ 1920 lb when the rivet is driven cold…", "² 1310 lb when the rivet is driven cold…"). Only the mark says which note belongs to which cell, so a parser that loses the mark can't be rescued by matching the condition.
- **No scored formula is named after a real formula on its page.** Every NACA page also prints real flow formulas such as `V/a_c`, `A/A_c`, `β = √(M² − 1)` and `p₂/p₁`. A scored formula labelled with one of their standard names ("Area ratio" beside the real `A/A_c`) would let a careful reader fairly pick the real one, so those questions are not asked (`DROPPED` in [data/generator/build.py](data/generator/build.py)). The rule covers every NACA label.
- **Damage stays readable,** as in Benchmark 1. Every damaged answer was checked by eye: cells with their labels, marks in the cell and the note, formulas with their labels. A careful reader must be able to tell which mark is which. So:
  - marks print bold at 165%;
  - FAA tables print at 8.4 pt and notes at 9.5 pt;
  - formulas print larger;
  - mp-43-7f is damaged as `fax`, not `fax_hard`, which turns the 5 in "425 lb" into a 3 (`STEPPED_DOWN` in build.py).

  A failure caused by unreadable print is a dataset fault, not a parser error.
