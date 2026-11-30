# Changelog

Every change to the benchmark, a provider's configuration or the published results is recorded here. For provider changes, list who proposed it, what changed, and the result before and after.

## 2026-11-30

**Hard-layouts set added (`hard-1`).** 17 documents, 51 pages and 124 questions made only of the layouts where parsers differ: footnoted tables, continued tables, labelled formulas and small-print tables. They use four of the base set's house styles and the same generator. The base set's 25 documents, 248 questions and retrieval files are unchanged. Each set is searched as its own corpus. Four of the 128 questions first built were removed because the reader declined them on the reference transcript itself in two or more of four runs. One document (hb-134-taximeters) was stepped down from the harsh fax to the milder one after the readability check.

**Three repeat reader runs added** for both sets. The results page shows the first run with the range across the four.

**The reference check is now a tolerance.** The reader misses one or two of the 372 questions per run even on the reference transcript, so the run fails when the transcript loses more than 1 question in 100, not when it loses any.

**Results page reworked.** It leads with wrong answers and unanswered questions as rates, drops the 1 to 4 ranking on correct answers, and counts every miss together in the by-layout table.

Results before (base set, 248 questions, one reader run) and after (both sets, 372 questions, first of four runs), as correct / wrong / left unanswered:

| Provider | Before | After | Wrong answers across four runs |
|---|---|---|---|
| Extend | 231 / 0 / 17 | 340 / 1 / 31 | 1 to 4 |
| Unsiloed | 233 / 1 / 14 | 331 / 3 / 38 | 2 to 4 |
| LlamaParse | 238 / 5 / 5 | 349 / 9 / 14 | 9 to 10 |
| Reducto | 235 / 7 / 6 | 353 / 10 / 9 | 7 to 10 |
