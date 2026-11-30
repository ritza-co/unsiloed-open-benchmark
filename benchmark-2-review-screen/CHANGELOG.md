# Changelog

Every change to the benchmark, a provider's configuration or the published results is recorded here. For provider changes, list who proposed it, what changed, and the result before and after.

## 2026-11-30

**More second printings of a value are recognised.** A highlight on another printing of the same field counts as on the value, and three kinds of printing were being missed: the same amount in a different format (with and without `$`), a value inside a line of a fixed-width report (the check amount on a remittance advice), and the "to" date of a one-day service, which SCORING.md already said was accepted. `src/reprints.py` now finds them, and `data/reprints/` grew from 4,664 to 5,586 locations with none removed. 53 highlights moved from "other copy" to usable and nothing else changed.

Usable highlights, before and after:

| Provider | Before | After | Misleading before | Misleading after |
|---|---|---|---|---|
| Unsiloed | 3,954 (99.5%) | 3,954 (99.5%) | 2 | 2 |
| LlamaExtract | 3,839 (96.6%) | 3,863 (97.2%) | 101 | 77 |
| Extend | 3,798 (95.7%) | 3,812 (96.1%) | 115 | 101 |
| Reducto | 3,703 (93.2%) | 3,718 (93.6%) | 138 | 123 |

**Results page.** The "values checked per highlight that misses" chart is removed; it restated the usable share. The by-type radar charts are replaced by one table of counts.
