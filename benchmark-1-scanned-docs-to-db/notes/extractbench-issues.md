# ExtractBench issues found while building Benchmark 1

## 1. budget_appendix_legis: schema contradicts its ground truth on continued schedules

- **Schema** (`tables` / `rows`): a schedule "begins with an 'Identification code ...' header row"; "Do NOT emit ... '—Continued' banners as tables".
- **Ground truth** includes `002-0477-0-1-801 | Program and Financing` with 20 rows. On these pages (17-18) that schedule has no caption and no Identification code; the page starts mid-schedule, continued from page 16, which is not in the document.
- It also expects continuation rows merged into their schedules where the continuation has no header: `002-0476 | Program and Financing` continues from the bottom of the left column to the top of the right column (35 rows, header only on the first part); `002-0461 | Program and Financing` continues on page 18 under a "—Continued" banner (9 rows).
- Effect: a tool that follows the schema literally (Unsiloed returned only header-bearing blocks: 0, 4 and 3 rows) is scored as missing 19 sampled values; tools that stitch continuations (Reducto, Extend) match.

## 2. Ground truth that isn't printed text (by design, but matters for "extract as printed" uses)

- Normalised formats: ISO dates, EINs without hyphens, enum labels (`invoice_type: standard`), joined headers (`Total / 1990`).
- Computed values: `cbp_7501_continuation_0001` `line_items[0].duty_and_tax_amount = 302.27` is the sum of printed 2.40 + 299.87; not printed.

## Not issues
- 673 sampled values confirmed against the page by independent readers; none wrong.
- Where a PDF's hidden OCR text layer is garbled (K-1, W-1, 990-PF scans), ExtractBench's values match the page image, not the bad text layer.
