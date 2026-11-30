"""Build the dataset: render every planned document, damage it, and write, in data/:
    documents/<id>.pdf          image-only PDF sent to providers (one 192 dpi damaged image per page)
    ground_truth/<id>.json      business-schema values + value boxes on the damaged pages
    manifest.json               plan: template, type, seed, damage, split
    contact-sheet.jpg
Working files (clean and damaged page images) go to generator/_build/, which isn't committed.
Human judgements already in the ground truth (values too damaged to read, labels lost to damage) are kept.
Usage: python generate.py  (needs jinja2, playwright with Chromium, Pillow, numpy and ImageMagick)"""
import hashlib
import json
import pathlib
import random
import subprocess

from PIL import Image

import damage
import render
import verify_printed

HERE = pathlib.Path(__file__).parent
DATA = HERE.parent
BUILD = HERE / '_build'
# area -> template -> number of documents. Each area gets 18 documents; areas are added as their templates are built.
PLAN = {
    'medical': {'medical_claim/cms1500_style': 9, 'remittance_advice/rad_details_style': 5, 'remittance_advice/medicaid_ra_style': 4},
    'finance': {'w2/irs_official_form': 5, 'w2/payroll_print_style': 4,
                'account_statement/schwab_style': 5, 'account_statement/pershing_style': 4},
    'logistics': {'customs_entry/cbp7501_courier_style': 5, 'customs_entry/cbp7501_1219_style': 4,
                  'bill_of_lading/vics_short_form_style': 5, 'bill_of_lading/carrier_straight_bol_style': 4},
    'insurance': {'vehicle_valuation/total_loss_report_style': 5, 'vehicle_valuation/market_valuation_summary_style': 4,
                  'insurance_certificate/carrier_certificate_style': 5, 'insurance_certificate/cert_portal_style': 4},
    'accounting': {'invoice/cdwg_style': 2, 'invoice/wbmason_style': 1, 'invoice/tyler_style': 1, 'invoice/operative_style': 1,
                   'invoice/isotrope_style': 1, 'invoice/grainger_style': 1, 'invoice/york_lab_style': 1, 'invoice/axon_style': 1,
                   'receipt/buffet_receipt': 3, 'receipt/emailed_receipt_style': 3, 'receipt/thermal_fastfood_style': 3},
}
# Every document is still readable by a person (checked for readability on value crops). The same cycle runs through every
# document type, so each area gets the same mix of damage; receipts swap in thermal paper.
CYCLE = ['fax_hard', 'photo_blur', 'copy3', 'faded', 'scan', 'fax', 'phone', 'lowres', 'copy3']
# Templates whose values print below ~9 px (META "small_text") get the milder version of each heavy kind: at that
# size a 90 dpi fax, a blurred photo or a third-generation copy leaves the values past partly readable.
MILDER = {'fax_hard': 'fax', 'photo_blur': 'phone', 'copy3': 'scan'}
DAMAGE = {'receipt': ['thermal_hard', 'photo_blur', 'thermal', 'thermal_hard', 'phone', 'faded']}

# Handwriting, cycled within each type: a PO number written onto an invoice, a handwritten receipt, a claim form
# filled in by hand ('**' = every filled-in value). Never on fax_hard (handwriting at ~90 dpi binarised is past
# partly readable) or on documents printed by software (emailed receipts, remittance advices).
ALL_RECEIPT = ['line_items[*].description', 'line_items[*].amount', 'subtotal', 'tax_total', 'total_amount', 'transaction_date']
HAND_CYCLE = {'invoice': [['purchase_order_number'], None, None, ['purchase_order_number', 'due_date']],
              'receipt': [None, ALL_RECEIPT, ['total_amount', 'payment_method'], None],
              'medical_claim': [None, ['**'], None],
              'remittance_advice': [None],
              'bill_of_lading': [['**'], None, None],  # a third of bills of lading are filled in by hand at the dock
              'w2': [None], 'account_statement': [None], 'customs_entry': [None], 'vehicle_valuation': [None],
              'insurance_certificate': [None]}


def hand_for(typ, idx, tpl, kind):
    if kind == 'fax_hard' or 'emailed' in tpl:
        return None
    cycle = HAND_CYCLE.get(typ, [None])
    hand = cycle[idx % len(cycle)]
    if hand is ALL_RECEIPT and 'buffet' not in tpl:  # only the diner's carbon-copy pad is written out in full
        return ['total_amount']
    return hand


def interleave(plan):
    """Templates in snake order within each type (A, B, B, A, A, ...), so the damage cycle reaches every layout
    instead of the first template getting all the heavy kinds."""
    order, left = [], dict(plan)
    for typ in dict.fromkeys(t.split('/')[0] for t in plan):
        tpls = [t for t in plan if t.startswith(typ + '/')]
        rnd = 0
        while any(left[t] for t in tpls):
            for t in (tpls if rnd % 2 == 0 else tpls[::-1]):  # snake order: A B, B A, A B ...
                if left[t]:
                    order.append(t)
                    left[t] -= 1
            rnd += 1
    return order


def main():
    for d in (DATA / 'documents', DATA / 'ground_truth', BUILD / 'pages', BUILD / 'clean'):
        d.mkdir(parents=True, exist_ok=True)
    manifest, counter, tmp = [], {}, BUILD / 'render'
    for area, plan in PLAN.items():
      for tpl in interleave(plan):
        typ = tpl.split('/')[0]
        if True:
            idx = counter.setdefault(typ, 0)
            counter[typ] += 1
            doc_id = f'{typ.replace("_", "-")}-{idx + 1:02d}'
            seed = 1000 + int(hashlib.sha1(doc_id.encode()).hexdigest(), 16) % 90000  # stable when other areas are added
            cycle = DAMAGE.get(typ, CYCLE)
            kind = cycle[idx % len(cycle)]
            if render.meta_of(HERE / 'templates' / f'{tpl}.html.j2').get('small_text'):
                kind = MILDER.get(kind, kind)
            stem, truth, boxes, npages, info = render.render(HERE / 'templates' / f'{tpl}.html.j2', seed, tmp, hand_for(typ, idx, tpl, kind))
            problems = render.check(truth, boxes)
            if problems:
                raise SystemExit(f'{doc_id} ({tpl}): {problems[:3]}')
            rng = random.Random(seed)
            pngs, out_boxes = [], []
            for p in range(1, npages + 1):
                clean = Image.open(tmp / f'{stem}-p{p}.png').convert('L')
                clean.save(BUILD / 'clean' / f'{doc_id}-p{p}.png')
                dmg, f = damage.KINDS[kind](clean, rng)
                path = BUILD / 'pages' / f'{doc_id}-p{p}.png'
                dmg.save(path)
                pngs.append(str(path))
                out_boxes += [{**b, 'box': damage.box_after(f, b['box'])} for b in boxes if b['page'] == p]
            subprocess.run(['magick', *pngs, '-units', 'PixelsPerInch', '-density', '192', str(DATA / 'documents' / f'{doc_id}.pdf')], check=True)
            gt_path = DATA / 'ground_truth' / f'{doc_id}.json'
            kept = {}  # judgements made by looking at the damaged pages (SCORING.md, readability check)
            if gt_path.exists():
                old = json.load(open(gt_path))
                kept = {k: old[k] for k in ('unreadable', 'label_unreadable', 'ambiguous') if k in old}
            json.dump({'id': doc_id, 'type': typ, 'truth': truth, 'boxes': out_boxes, 'page_size': list(dmg.size), **info, **kept},
                      open(gt_path, 'w'), indent=1)
            manifest.append({'id': doc_id, 'area': area, 'type': typ, 'template': tpl, 'seed': seed, 'damage': kind, 'pages': npages,
                             'lines': max((len(v) for v in truth.values() if isinstance(v, list)), default=0), 'handwritten': len(info['handwritten'])})
            print(f'{doc_id:20} {tpl:40} {kind:12} pages {npages}  lines {manifest[-1]["lines"]:2}  hand {len(info["handwritten"])}')
    # split: alternate within each type so calibration and test get the same mix of types, templates and damage
    for typ in counter:
        for i, m in enumerate(x for x in manifest if x['type'] == typ):
            m['split'] = 'calibration' if i % 2 == 0 else 'test'
    if (DATA / 'manifest.json').exists():  # keep the pilot subset chosen for the first runs
        pilot = {m['id'] for m in json.load(open(DATA / 'manifest.json')) if m.get('pilot')}
        for m in manifest:
            m['pilot'] = m['id'] in pilot
    json.dump(manifest, open(DATA / 'manifest.json', 'w'), indent=1)
    firsts = [str(BUILD / 'pages' / f"{m['id']}-p1.png") for m in manifest]
    subprocess.run(['magick', 'montage', *firsts, '-font', '/System/Library/Fonts/Supplemental/Arial.ttf', '-tile', '6x', '-label', '%t', '-geometry', '300x388+6+6', str(DATA / 'contact-sheet.jpg')], check=True)
    print(len(manifest), 'documents')
    if verify_printed.main():  # every printed value must be its ground-truth value
        raise SystemExit('printed values do not match the ground truth')


if __name__ == '__main__':
    main()
