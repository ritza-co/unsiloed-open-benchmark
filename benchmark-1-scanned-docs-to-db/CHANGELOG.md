# Changelog

Every change to the benchmark, a provider's configuration or the published results is recorded here. For provider changes, list who proposed it, what changed, and the result before and after.

## 2026-11-30

No scored value changed.

**Same-workload chart added.** Each provider's review setting sends a different share of values to a person, so a new chart reviews every provider's values in order, lowest confidence first, and shows the share of its errors caught at each workload. `charts.py` writes the curve into `results/data.js`.

**Errors by type is a table.** The radar charts are replaced by one table of the errors that went straight into the database, by type.

**Errors caught with no score are counted in the open.** A value that comes back with no score always goes to review, so a wrong one counts as caught. SCORING.md said such an error could not be flagged; it now says what the scorer does, and the results list how many errors were caught this way (Unsiloed 2 of 34, Extend 4 of 17, Reducto 1 of 1, LlamaExtract 0).
