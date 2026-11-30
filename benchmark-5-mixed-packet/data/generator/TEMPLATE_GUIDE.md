# Writing a Benchmark 5 template

Benchmark 5 scores how a provider splits a scanned packet (a mortgage loan file or an auto claim file) into its documents, names each one and routes it to a team. A template draws one kind of document. The packet builder renders it many times, for different cases, and binds the pages into packets.

The types and the team each goes to are in [`../taxonomy.json`](../taxonomy.json). The descriptions there are what providers are told, so a document must plainly be what its type describes.

## Files

- `templates/<type>/<name>.html.j2`, where `<type>` is a type id from `taxonomy.json` (`pay_stub`, `loan_estimate`, ...).
- A record function for the type in `records_<group>.py`, registered as `RECORDS = {'<type>': fn}`. `fn(case, rng, spec) -> dict` builds the document's own values from the case. `rng` is seeded per document; use it for everything random, never `random` directly.
- Start the template with a META header naming the public layout it recreates:

```
{# META {"type": "loan_estimate", "reference": "CFPB H-24(B) Loan Estimate sample form, consumerfinance.gov"} #}
```

## What a template gets

- `c`: the case. Read [`case.py`](case.py) for every field. In a loan case: `c.borrower`, `c.co_borrower` (may be `None`), each with `jobs`, `address`, `ssn` and `dob`. Also `c.lender`, `c.loan`, `c.property`, `c.sellers`, `c.agents`, `c.accounts`, `c.title`, `c.hazard`, `c.appraiser`, `c.bureau`, `c.scores`, `c.gift` and `c.applied` (the application date). In a claim case: `c.insurer`, `c.insured`, `c.insured_vehicle`, `c.claimant` (with `jobs`), `c.claimant_vehicle`, `c.loss_date`, `c.loss_time`, `c.location`, `c.collision`, `c.police`, `c.witness`, `c.hospital`, `c.clinics`, `c.attorney` (may be `None`), `c.shop`, `c.tow`, `c.rental`, `c.injuries` and `c.weeks_off_work`.
- `r`: the record your function returned.
- `spec`: what the packet builder asked for. The spec keys each type gets are listed under "Specs" below.
- Helpers: `money(v, sign='$', neg='parens'|'minus'|'trailing'|'cr')`, `dt(iso, '%m/%d/%Y')` (any strftime format), `qty(v)`, `addr(a)` (one line), `addr2(a)` (two lines), `masked(ssn)`, plus `range`, `len`, `enumerate`, `zip`, `min`, `max`, `round`, `sum`, `int`, `abs`.

Dates in the case are ISO strings. Work out a document's own dates in the record function, consistent with the case: a pay stub falls before `c.applied`, a demand letter comes months after `c.loss_date`, and a Closing Disclosure is dated just before `c.loan.closing`.

## What a template must mark

- **The title.** Put `data-title` on the one element on page 1 that holds the printed document title ("Loan Estimate", "EARNINGS STATEMENT", "Uniform Residential Appraisal Report"). If the record has a `title` key, the printed text must equal it. Letters have no printed title: mark the subject line ("Re: Gift of funds") or the letterhead line that says what the letter is.
- **The key values.** The record's `key` dict holds the 3–8 values that tie the document to its case, such as the person's name, the loan or claim number, the document's date and its main amount, as the exact strings to print. Print each once in an element with `data-field="<name>"` whose text is exactly that string. `docs.py` checks them.

## Layout

- Each page is `<div class="page">`, exactly `width: 816px; height: 1056px; position: relative; overflow: hidden`. That's US Letter at 96 px/in. A landscape page is `1056px × 816px`.
- **Page count comes from the content**, as on a real document. A bank statement with 60 transactions runs to three pages, and a crash report has its narrative and diagram pages. Let the record decide the lengths, and spread them across seeds. Repeat headers and print "Page 2 of 3" or "continued" only where the real document does. Some real documents print nothing on later pages, and that should stay, because a splitter has to cope with it.
- Recreate the reference's structure: block positions, rules, shading, box grids, density, font sizes and families. Use system fonts only (Arial, Helvetica, Times New Roman, Courier New, Menlo, Georgia, Verdana). Handwritten fill-ins and signatures use `font-family: 'Bradley Hand', 'Noteworthy', 'Marker Felt'`. Boilerplate (legal text, instructions, footers, form numbers, page numbers) is what makes a page look real, so include it, written fresh in the document's own register.
- **Fictional only.** Names, companies and numbers come from the case or your record. Don't use real company names, logos, addresses or account details. Government form names and numbers (Form 1003, H-24, UB-04, 4506-C) are public and fine. Draw a simple made-up logo with CSS.
- Text must not run off the page. Shrink long names instead of letting them overflow a box.
- Images: none. Draw everything with HTML and CSS, including the photo on an ID card (a simple grey silhouette) and a crash diagram (boxes and arrows).

## Make it realistic

A splitter's hard cases are what real files contain, so build them in:

- Later pages that look like a different document: a continuation page with no header, or a schedule printed on its own page.
- Look-alikes of other types: a Closing Disclosure that looks like a Loan Estimate, a wage verification that quotes pay-stub figures, a demand letter that quotes medical bills.
- References to other documents ("see attached pay stubs", "enclosed medical records"), which mustn't be mistaken for the documents themselves.

**Mark inside pages with `data-look`.** When a page belongs to the document but, seen on its own, would pass for a different document, put `data-look="<what it looks like>"` on that page's `<div class="page">`. The value is the type id it resembles (`pay_stub`, `medical_bill`) or, when no type fits, a short kind (`notice`, `schedule`, `diagram`, `check_images`, `patient_instructions`). `docs.py` returns the marks as `info['looks']`, one per page (`None` for unmarked pages), and the ground truth tags those pages. Leave ordinary continuation pages unmarked. Where a flag forces such a page on, it's listed under Specs.

## Specs

| Type | spec keys |
|---|---|
| `pay_stub` | `who`: `borrower`, `co_borrower` or `claimant`; `job`: index into that person's `jobs`; `period`: 0 = most recent pay period, 1 = the one before, and so on. Consecutive stubs from one job must have consecutive periods and running year-to-date totals |
| `bank_statement` | `account`: index into `c.accounts`; `month`: 0 = the last full month before `c.applied`, 1 = the month before, and so on. Closing balance of month k+1 = opening balance of month k. `check_images: true` (checking accounts only) adds a page of check fronts (`check_images`); a month with fewer than 2 checks has some of its rent, contractor, insurance or water payments paid by check instead, same amounts and dates, so every balance is unchanged |
| `verification_of_employment` | `who`, `job`; `printout: true` / `false` forces the employer's payroll history page on or off (`pay_stub`) |
| `tax_return` | `year`: the tax year |
| `letter_of_explanation` | `topic`: 0, 1 or 2, each a different subject (credit inquiry, large deposit, employment gap, late payment, address history) |
| `photo_id` | `who` |
| `tax_transcript_request` | `who` |
| `recorded_statement` | `speaker`: `insured`, `claimant` or `witness` |
| `medical_records` | `provider`: 0 = `c.hospital` (the emergency visit), 1+ = `c.clinics[provider-1]`; `visit`: 0, 1, ... (follow-up notes, later dates). `discharge: true` / `false` forces the emergency visit's discharge-instructions handout page on or off (`patient_instructions`); ignored for clinics |
| `hospital_bill` | none (bills the emergency visit at `c.hospital`) |
| `repair_estimate` | `version`: 0 = original estimate, 1 = supplement (higher total, its own supplement number, the same RO number) |
| `wage_verification` | none (the claimant's employer, `c.claimant.jobs[0]`) |
| `demand_letter` | `specials_page: true` adds an enclosure, the Schedule of Medical Specials (one or two pages, `medical_bill`): each date of service with codes and charge, totalling the letter's medical specials |
| `fax_cover_sheet` | `sender` (name, company, phone, fax), `to` (name, company, fax), `pages` (count including the cover), `date`, `note` |
| everything else | none |

## Check

```
python docs.py templates/<type>/<name>.html.j2 --kind loan --seed 3 --spec '{"who": "borrower", "period": 0}'
python docs.py templates/<type>/<name>.html.j2 --kind loan --seed 11 --spec '{"who": "borrower", "period": 0}'
```

It must end with "ok". Open every PNG it prints. Check four things: nothing overflows or overlaps unreadably, the page count is plausible, it resembles the reference, and a person would know what the document is from page 1. Try seeds that make long and short records.
