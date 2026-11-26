# Benchmark 1 data: business-documents-v1

90 damaged business documents (141 pages) and the right answer for every value on them. These are the inputs: the PDFs every provider receives, the schema it's asked to fill and the ground truth it's scored against.

![The first page of every document](contact-sheet.jpg)

## What's here

| Path | What it is |
|---|---|
| [`documents/`](documents/) | The 90 PDFs sent to providers. Each page is a single 192 dpi image of the damaged page, with no text layer |
| [`schemas/`](schemas/) | One JSON schema per document type: the fields a business would key into its system |
| [`ground_truth/`](ground_truth/) | The right answer for every document, plus where each value is printed |
| [`manifest.json`](manifest.json) | One entry per document: type, template, seed, damage, page count, handwriting, pilot subset |
| [`generator/`](generator/) | The code and templates that made the documents. Only needed to rebuild or extend the dataset |

## The documents

Ten document types in five business areas, nine documents each:

| Area | Document types |
|---|---|
| Medical | CMS-1500 claim forms, remittance advices |
| Finance | W-2s, brokerage account statements |
| Logistics | CBP 7501 customs entries, bills of lading |
| Insurance | Auto total-loss valuations, certificates of insurance |
| Accounting | Invoices, receipts |

Each document recreates the layout of a public document (an official blank form, or a document from [ExtractBench](https://huggingface.co/datasets/llamaindex/ExtractBench)), filled with generated, fictional values. No real people, companies or account numbers are used. The layout each template follows is named in its `META` comment.

Pages are then damaged the way paper gets damaged, up to the point where a careful person can still read every value:

| Damage | Documents | What it does |
|---|---|---|
| `copy3` | 16 | Copy of a copy of a copy: thickened, grainy strokes, toner speckle, dark edges, skew |
| `scan` | 11 | Office scan: small skew, grey paper, light noise, mild blur, JPEG |
| `phone` | 11 | Phone photo of a page on a desk: perspective, uneven lighting and shadow, softness |
| `photo_blur` | 10 | Hand-held phone photo: perspective, shadow, out of focus and a little shake |
| `faded` | 10 | Printer low on toner: pale text with bands where it almost drops out |
| `fax` | 10 | Fax at about 125 dpi, binarised with speckle |
| `lowres` | 9 | Scanned small and enlarged again, with JPEG |
| `fax_hard` | 8 | Poor fax line at about 90 dpi, with dropped scan lines |
| `thermal_hard` | 3 | Old thermal receipt: very pale and creased, photographed |
| `thermal` | 2 | Faded thermal receipt, photographed |

12 documents have values written by hand: a PO number on an invoice, a receipt written on a carbon pad, a claim form filled in by hand, a bill of lading filled in at the dock.

## Ground truth

Each `ground_truth/<id>.json` holds:

| Key | Meaning |
|---|---|
| `truth` | The record the document was rendered from, in the shape of its schema. `null` means the field is blank on the page |
| `boxes` | Where each value is printed on the damaged page: field path, page, printed text and `[x0, y0, x1, y1]` in pixels of the page image |
| `page_size` | Width and height of the damaged page image, in pixels |
| `alternates` | Other readings the document itself supports for a field, such as a second value printed under the same label. These also count as right |
| `handwritten` | Fields written by hand |
| `unreadable` | Values damage made unreadable to a person too. Not scored |
| `label_unreadable` | Fields whose label was lost to damage. A blank counts as right there |
| `page_text` | The text of each clean page, for reference |

Every answer is known exactly because the documents are generated from the record. Before damage, every value printed on the page is checked against the record (`generator/verify_printed.py`).

## Readability check

Damage is capped at "partly readable": a careful person can still make out every value. Every value was screened before the runs. A vision model was shown a crop of the damaged page with the value outlined, and asked whether it reads the true value and whether it reads a decoy with one character changed. 3,651 of 3,982 values passed. The 331 flagged values came mostly from 90 dpi faxes (24% flagged) and blurred photos (26%), and were checked by eye. Damage was eased where values had gone past readable: photocopy damage halved, small text on remittance advices enlarged, and milder heavy damage on small-text layouts.

After the runs, the values all four providers misread were checked by eye. These 8 are past partly readable and are listed as `unreadable`, so they aren't scored:

| Document | Field | Why |
|---|---|---|
| account-statement-01 | `holdings[1].cusip` | Fax broke the characters up |
| bill-of-lading-01 | `line_items[6].nmfc_number` | An 8 reads as a 6 |
| bill-of-lading-04 | `carrier_name` | Too damaged to make out |
| insurance-certificate-01 | `policies[0].policy_number` | Fax |
| insurance-certificate-08 | `policies[1].policy_number` | An S reads as a 5 |
| medical-claim-01 | `diagnosis_codes[3]` | Fax, printed under a rule |
| receipt-04 | `line_items[9].amount` | Thermal fade: 22.48 reads as 22.49 |
| vehicle-valuation-01 | `comparables[4].price` | Fax: $6,400 reads as $8,400 |

The other misreads are look-alike characters that can still be made out, and stay scored.

## Rebuilding or extending the dataset

`generator/generate.py` renders every document from its template and seed, damages it and writes `documents/`, `ground_truth/`, `manifest.json` and the contact sheet. It's deterministic, so it reproduces this dataset, keeping the `unreadable` and `label_unreadable` judgements already in the ground truth. It needs `jinja2`, `playwright` with Chromium, `Pillow`, `numpy` and ImageMagick. [`generator/TEMPLATE_GUIDE.md`](generator/TEMPLATE_GUIDE.md) covers adding a template. New documents go into a new dataset version, so published results never change underneath anyone.
