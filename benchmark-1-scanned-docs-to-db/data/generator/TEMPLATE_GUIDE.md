# Writing a template

Each template recreates the **layout** of one real public document (named in the template's `META` comment as `reference`) as an HTML/Jinja2 page, filled with generated, fictional values. The generated record is the ground truth, so every value the schema asks for must be printed exactly once in an element marked with `data-field`.

## File

`templates/<type>/<name>.html.j2`, where `<type>` is `invoice`, `purchase_order`, `utility_bill` or `receipt`. Start the file with a META header:

```
{# META {"type": "invoice", "domain": "office", "lines": [14, 32], "tax": true, "due_rate": 0.8, "po_rate": 0.8, "reference": "hingham-wbmason-invoice"} #}
```

- `domain`: the item catalogue: `office`, `industrial`, `software`, `lab`, `fleet` (invoices and POs), `food` or `hardware` (receipts).
- `lines`: [min, max] line items. Go long where the layout allows: 10–40 for invoices and POs with dense tables, 4–20 for receipts.

## Variables

- `t`: ground truth, matching `schemas/<type>.json`, e.g. `t.invoice_number`, `t.line_items[i].amount`. Optional fields can be `None`: print nothing (or the layout's usual blank) when they are, and don't mark an element.
- `e`: printed extras that aren't ground truth but sit near it as distractors, e.g. `e.order_number`, `e.customer_number`, `e.ship_date`, `e.previous_balance`, `e.details[i]` (a detail line printed under line i's description, or `None`), `e.shipping`, `e.history` (utility usage bars). See `records.py`.
- Helpers: `money(v, sign='$', neg='parens'|'minus'|'trailing'|'cr')`, `qty(v)`, `dt(v, '%m/%d/%Y')` (any strftime format, vary it per template).

## Marking values

- Put `data-field="<path>"` on the smallest element whose text is exactly the printed value, with no label. Paths are the schema paths: `invoice_number`, `line_items[3].unit_price`, `total_amount`.
- Each ground-truth value is marked **once**, at its primary location. Repeats (for example the total again on a remittance stub) are printed but not marked.
- Don't mark extras, with one exception: when the document itself labels another printed value as the same field (a "Buyer Name" column next to the buying department), wrap that value in `data-alt="<path>"`. The scorer accepts it as correct too.
- Scoring also accepts a text value read together with words printed right beside it ("3 Cheeseburger", "Hosted Reporting - Contract # X"), as long as the extra words aren't another ground-truth value. So don't change the schema to get around boundary ambiguity.

## Layout

- Page: `<div class="page">` elements, each exactly `width: 816px; height: 1056px; position: relative; overflow: hidden` (US Letter at 96 px/in). Use more than one `.page` if the table runs over. Repeat the header and print "continued" on page 2, as real documents do.
- Recreate the reference's structure: block positions, table columns and rules, shading, density, font sizes and families (system fonts only: Arial, Helvetica, Times New Roman, Courier New, Menlo, Georgia, Verdana; receipts: Courier New/Menlo, narrow column centred on the page). Boilerplate text, terms, remittance stubs, barcodes (CSS stripes) and page numbers make it look real.
- **Fictional only.** Use `t.vendor_name` / merchant / provider from the record. No real company names, logos, addresses or account details from the reference. Draw a simple made-up logo mark with CSS.

## Make it hard, but readable

A person must still be able to read every marked value. Within that:
- Use the reference's density: small type (7–9 px for dense tables), tight rows, grey or coloured header bands, light-grey text where the reference has it.
- Put look-alike numbers near the real ones: order no. next to PO no., ship date next to invoice date, previous balance and payments near amount due, a remittance stub repeating total and invoice number.
- Print `e.details[i]` under its line's description in smaller type, like the reference's wrapped lines.
- Add one or two real-world overlays where the reference has them: a rotated "PAID" / "RECEIVED" / "APPROVED" stamp in red or blue at ~55% opacity, or a handwritten note (font-family: 'Bradley Hand', 'Noteworthy', 'Marker Felt'). They may touch or partly overlap a value, but must leave it readable.
- Credits and discounts are negative amounts: show them the way the reference would (parentheses, trailing minus or "CR").

## Check

```
python render.py templates/<type>/<name>.html.j2 --seed 1
python render.py templates/<type>/<name>.html.j2 --seed 7
```

It must report "all ground-truth values marked". Open the PNGs in `_build/previews/` and check that nothing overflows or overlaps unreadably, that the longest table still fits (or flows onto page 2), and that it resembles the reference. Try seeds with few and many lines.

## Additions for business-documents-v1 (learned building the medical area)

- **New document types** go in `records_<area>.py` with `GENERATORS = {'<type>': fn(rng, n) -> (truth, extra)}`
  (n is drawn from META `lines`). Reuse the helpers in `records.py` (`company`, `person`, `street`, `day`, `money`,
  `lookalike_id`, `TOWNS`, `SURNAMES`, `FIRST`). Never edit `records.py`, `render.py` or `generate.py`.
- **Schema** in `schemas/<type>.json`, same style as `schemas/medical_claim.json`: the 8-15 fields that business would
  key into its system, plus at most one table. Nullable fields as `["string", "null"]`. Dates YYYY-MM-DD.
- **Fictional values in real formats**: valid check digits where the real ID has one, real code systems where the
  document uses them (codes aren't personal data), invented people, companies, places. Fictional state "WM".
- **Equivalent spellings**: if the document prints a value in a different but equivalent form from the schema's
  (ICD codes without the decimal point), put `alternates: {path: [printed form]}` in `extra`.
- **Filled-in values** (anything a person or program wrote onto a form, scored or not) get class `v`, so a
  handwritten variant (`--hand '**'`) writes all of them by hand.
- **Pre-printed values** (a ticked option's label) get class `pre`, so full handwriting leaves them printed.
- **Long text must fit its box**: shrink the font for long names instead of letting text run into the next box.
- **Small text**: if values print below ~9 px, put `"small_text": true` in META; heavy damage is then softened.
- **Regular weight**: printed fill-ins in regular, not bold (bold fills in under photocopy damage).
- **Check every template** with at least two seeds (few and many lines):
  ```
  python render.py templates/<type>/<name>.html.j2 --seed 3
  python verify_printed.py _build/previews/<name>-s3.json      # every printed value must equal its ground truth
  ```
  Then look at the PNG in `_build/previews/`: nothing overflows, nothing overlaps unreadably, it resembles the reference.
