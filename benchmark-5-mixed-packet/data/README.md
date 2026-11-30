# Benchmark 5 data: mixed-packets-v1

4 scanned packets (124 pages, 70 documents) and the right answer for every page in them. Each packet is one PDF: a batch of documents received for a mortgage loan file or an auto claim file. Every document in a packet belongs to the same case: the pay stubs belong to the borrower on the Loan Estimate, and the medical bills to the driver in the claim.

![Every page of claim-02, with the first page of each document marked](contact-sheets/claim-02.jpg)

## What's here

| Path | What it is |
|---|---|
| [`packets/`](packets/) | The 4 PDFs sent to providers. Each page is a single 192 dpi image of the damaged page, with no text layer |
| [`taxonomy.json`](taxonomy.json) | The business's filing rules: the document types in each kind of file, what each one is, and the team it goes to. Every provider gets the same rules |
| [`ground_truth/`](ground_truth/) | The right answer for every packet: where each document starts and ends, its type and team, and what every page is and what makes it hard |
| [`manifest.json`](manifest.json) | One entry per packet: kind, seed, pages, documents, rotated pages, fax transmissions, challenge counts, type counts, split |
| [`contact-sheets/`](contact-sheets/) | Every page of each packet, numbered, with a red bar on the first page of each document |
| [`generator/`](generator/) | The code and templates that made the packets. Only needed to rebuild or extend the dataset |

## The packets

| Packet | Batch | Pages | Documents | Split |
|---|---|---|---|---|
| loan-01 | One borrower's income and asset documents, then the disclosures and the title company's settlement statement | 33 | 16 | calibration |
| loan-02 | Two borrowers' pay stubs, W-2s, tax return and bank statement, letters, and the disclosures | 28 | 17 | test |
| claim-01 | The body shop's estimates, the rental and tow bills, and the hospital and clinic records and bills | 29 | 18 | calibration |
| claim-02 | The policy, the valuation, the lawyer's letters, medical records and bills, wage documents and the demand letter | 34 | 19 | test |

The taxonomy lists every type a full file can hold (20 loan types, 17 claim types), and providers get all of them. The batches hold 13 loan types and 15 claim types. Long documents that nobody would misroute, such as the 9-page appraisal or a 6-page recorded statement, aren't in these batches, so most pages test something.

## What makes a page hard

Every page in the ground truth has a `challenge`: the main reason it's hard to send to the right type. Scores are broken down by it.

| Challenge | Pages | What it is |
|---|---|---|
| `look_alike` | 61 | A document next to a different type it can be mistaken for: a pay stub, W-2 and verification of employment; a Loan Estimate and Closing Disclosure; a gift letter and a letter of explanation; a bank and an investment statement; a CMS-1500 and a UB-04; a repair estimate and a valuation; a wage verification and a pay stub |
| `near_miss` | 13 | A document that matches no type, so it goes to intake review, but resembles one: a 1099 (W-2), a credit card statement (bank statement), an ALTA settlement statement (Closing Disclosure), a residential lease (purchase contract), an explanation of benefits (medical bill), a towing invoice and a rental car invoice (repair estimate), a homeowner's policy declarations page (auto policy declarations) |
| `inside_page` | 10 | A page inside a document that, on its own, looks like a different document: the payroll printout attached to a verification of employment, a bank statement's check images and its notice page, tax return schedules, an emergency room record's discharge instructions, and the schedule of medical charges enclosed with a demand letter |
| `weak_title` | 9 | The first page of a document whose title is covered or missing: a sticky note or a received stamp over the title, the top of a faxed page cut off, or a hospital's or clinic's bill printed as a "Statement" rather than a claim form |
| `cover_sheet` | 6 | A fax cover sheet, which lists the documents that follow it |
| `easy` | 25 | None of the above |

Look-alikes are tagged only when the neighbouring document is the other type, because a run of one kind of page is what makes a provider carry one type over into the next document.

Documents run from 1 to 7 pages: 43 have one page, 27 have more. One page in each packet is fed upside down.

Each document recreates the layout of a public document: an official form (Form 1005, Form 1040, Form W-2, Form 1099, the CFPB Loan Estimate and Closing Disclosure, the CMS-1500 and UB-04 claim forms), the common layout of a document type (an ALTA settlement statement, a payroll earnings statement, an explanation of benefits), or a document from Benchmark 1. All values are generated and fictional. No real people, companies or account numbers are used. Addresses are in the fictional state of WM. The layout each template follows is named in its `META` comment.

## Damage

Each document is damaged the way its route into the file would damage it, using Benchmark 1's damage functions. Documents with a hard page get the harder end of their route's range.

| Route | Documents | Damage |
|---|---|---|
| Faxed by a third party (employer, hospital, clinic, lawyer, title company, body shop) | 32 | `fax` or `fax_hard`; dense small-print forms always get `fax` |
| Uploaded by the borrower or claimant | 25 | `phone`, `photo_blur`, `scan`, `lowres`, `faded` |
| Printed by the lender or insurer and scanned | 7 | `scan`, `lowres`, `copy3` |
| Mailed and scanned in the mailroom | 6 | `scan`, `copy3`, `faded`, `lowres` |

Faxed pages also carry the fax machine's header line, numbered across the whole transmission rather than per document. Benchmark 1's README describes each kind of damage.

## Ground truth

Each `ground_truth/<id>.json` holds:

| Key | Meaning |
|---|---|
| `documents` | One entry per document, in order. `start`, `end` and `pages` are the pages it covers (1-based). `type` and `label` are its type in `taxonomy.json` and `team` is where it's filed. `near_miss_of` is the type a near-miss document resembles, and `title_hidden` how its title was covered. Also: `source` (how it reached the file), `damage`, `fax_transmission` (shared by the documents sent in one fax), `template`, `printed_title`, `key_values` and `boxes` |
| `page_list` | One entry per page: the `document` it belongs to, `challenge` (the main one) and `challenges` (all that apply), `looks_like` (for an inside page, what it resembles), `blank` and `rotated` (fed upside down) |
| `case` | Who and what the file is about: the borrowers, loan number and property, or the claim number, insured and claimant |

Every page belongs to exactly one document, and documents are contiguous and in order. `generator/check.py` checks this against the PDFs.

`key_values` are the values that tie a document to its case, such as the person's name, the loan or claim number, the document's date and its main amount, exactly as printed. `boxes` locates them and the document title on the damaged pages, in pixels of the page image. They aren't scored in this benchmark; they're there for scoring extraction after splitting.

## Readability check

Damage is capped at the point where a careful person can still tell what every page is. The top of each document's first page was checked for readability on the damaged scan, including the pages under a sticky note or stamp and the faxed pages with their tops cut off. All 70 documents can be identified, and every near-miss document says plainly what it is (a 1099, an explanation of benefits marked "This is not a bill", a homeowner's policy).

## Rebuilding or extending the dataset

`generator/generate.py` builds every packet from a written plan (`PACKETS` in that file):
1. It finds the first case, from a seed derived from the packet's id, that has what the plan needs (a co-borrower, a lawyer, a totalled car).
2. It renders each document in the plan from its template.
3. It adds fax cover sheets and headers, covers the titles the plan names, and turns the page the plan names upside down, then damages each document.
4. It tags every page with its challenge and writes `packets/`, `ground_truth/`, `manifest.json` and the contact sheets.

It's deterministic, so it reproduces this dataset. It needs `jinja2`, `playwright` with Chromium, `Pillow`, `numpy` and `PyMuPDF`, and it reuses Benchmark 1's templates, record helpers and damage, read-only. `generator/TEMPLATE_GUIDE.md` covers adding a template (and marking a page that looks like another document with `data-look`), `generator/case.py` covers what a case holds, and `generator/docs.py <template> --kind loan|claim` renders and checks one document. New packets go into a new dataset version, so published results never change underneath anyone.
