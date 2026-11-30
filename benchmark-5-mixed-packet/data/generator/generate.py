"""Build the Benchmark 5 dataset: four scanned batches of documents for a loan or claim file, each one PDF.

Each packet follows a plan written for it (PACKETS below): the documents in the order they arrived, built around the
pages that are hard to route to the right type. For every packet: find a case with what the plan needs (case.py),
render each document (docs.py), add what happens to paper on the way in (fax cover sheets and fax headers, a sticky
note or stamp over a title, the top of a faxed page cut off, blank backs, a page fed upside down), damage each
document the way its source would, tag every page with what makes it hard, and bind the pages into one image-only PDF.
Writes, in data/:
    packets/<id>.pdf             what providers receive
    ground_truth/<id>.json       every document: pages, type, team; every page: its document, challenge, blank, rotated
    manifest.json                one entry per packet
    contact-sheets/<id>.jpg      every page of a packet, numbered, with document starts marked
Working files go to generator/_build/ (not committed).
Usage: python generate.py [--only loan-01 ...]   (needs jinja2, playwright with Chromium, Pillow, numpy, PyMuPDF)"""
import argparse
import hashlib
import io
import json
import pathlib
import random
import sys
from datetime import date, datetime, timedelta

import fitz
from PIL import Image, ImageChops, ImageDraw, ImageFont

import docs
from paths import B1_GENERATOR, BUILD, DATA, HERE

sys.path.insert(0, str(B1_GENERATOR))
import damage  # noqa: E402  Benchmark 1's damage, unchanged

TAXONOMY = json.load(open(DATA / 'taxonomy.json'))
B1T = B1_GENERATOR / 'templates'
# How paper reaches the file decides its damage, as in Benchmark 1. Documents with a hard page get the harder end of
# their route's range; every page stays within "a careful person can tell what it is".
SOURCE_DAMAGE = {'system': ['scan', 'lowres', 'copy3'],                     # printed by the lender or insurer, scanned in
                 'upload': ['phone', 'photo_blur', 'scan', 'lowres', 'faded'],  # photographed or scanned at home
                 'fax': ['fax', 'fax', 'fax_hard'],                         # faxed by a third party
                 'mail': ['scan', 'copy3', 'faded', 'lowres']}              # mailed and scanned in the mailroom
HARD_DAMAGE = {'system': ['copy3', 'lowres'], 'upload': ['phone', 'photo_blur', 'lowres', 'faded'],
               'fax': ['fax_hard', 'fax_hard', 'fax'], 'mail': ['copy3', 'faded', 'lowres']}
# Dense small-print forms get an ordinary fax, not a poor line: on a 90 dpi fax they're past readable
SMALL_PRINT = {'hospital_bill', 'medical_bill', 'credit_report', 'crash_report', 'appraisal_report', 'loan_application', 'loan_estimate',
               'closing_disclosure', 'tax_return', 'title_commitment', 'other', 'w2', 'policy_declarations'}
# Styles of a type that are only used when a packet asks for them by name
NAMED_ONLY = {'patient_statement_style', 'clinic_statement_style'}
# Statement-style bills print "Statement" where a claim form prints its form name: their first page has a weak title
WEAK_TITLE_STYLES = {'patient_statement_style', 'clinic_statement_style'}
# Types a reader can mistake for each other. A near-miss 'other' document joins the group of the type it resembles.
LOOK_ALIKE = {'loan': [{'pay_stub', 'w2', 'verification_of_employment', 'tax_return'}, {'loan_estimate', 'closing_disclosure'},
                       {'gift_letter', 'letter_of_explanation'}, {'bank_statement', 'investment_statement'}, {'purchase_agreement'}],
              'claim': [{'medical_bill', 'hospital_bill'}, {'repair_estimate', 'vehicle_valuation'}, {'wage_verification', 'pay_stub', 'w2'},
                        {'representation_letter', 'demand_letter'}, {'policy_declarations', 'loss_notice'}]}


def team_of(kind, typ):
    t = next(x for x in TAXONOMY[kind]['types'] if x['id'] == typ)
    return t['team'], t['label']


def tpl(typ, rng, c=None, spec=None):
    """The template for a document: the one the plan names (spec['tpl']), or a style chosen per document."""
    spec = spec or {}
    if spec.get('tpl'):
        name = spec['tpl']
        return B1T / f"{name[3:]}.html.j2" if name.startswith('b1:') else HERE / 'templates' / f'{name}.html.j2'
    if typ == 'fax_cover_sheet':  # the release-of-information cover only from a hospital or clinic
        medical = any(w in spec['sender']['company'] for w in ('Hospital', 'Medical', 'Clinic', 'Therapy', 'Chiropractic', 'Rehab', 'Orthopedic', 'Imaging', 'Urgent Care', 'Health'))
        return HERE / 'templates' / 'fax_cover_sheet' / ('medical_fax_style.html.j2' if medical else 'office_fax_style.html.j2')
    if typ == 'bank_statement':  # a credit union's statement only for a credit union
        cu = 'Credit Union' in c['accounts'][spec['account']]['bank']
        return HERE / 'templates' / 'bank_statement' / ('credit_union_style.html.j2' if cu else 'national_bank_style.html.j2')
    reuse = {'w2': ['w2/irs_official_form', 'w2/payroll_print_style'], 'investment_statement': ['account_statement/schwab_style', 'account_statement/pershing_style'],
             'medical_bill': ['medical_claim/cms1500_style'], 'vehicle_valuation': ['vehicle_valuation/total_loss_report_style', 'vehicle_valuation/market_valuation_summary_style']}
    if typ in reuse:
        return B1T / f'{rng.choice(reuse[typ])}.html.j2'
    styles = sorted(t for t in (HERE / 'templates' / typ).glob('*.html.j2') if t.name.split('.')[0] not in NAMED_ONLY)
    if not styles:
        raise SystemExit(f'no template for {typ}')
    return rng.choice(styles)


def D(typ, source, **spec):
    return {'type': typ, 'source': source, 'spec': spec}


def near(resembles, record, source, **spec):
    """A document that matches no type (filed as other) but resembles one."""
    return D('other', source, tpl=f'other/{record}', near_miss=resembles, **spec)


# ------------------------------------------------------------------ the four packets
# Each packet is one batch of documents received for a file, in the order they arrived. The batches are built around
# the pages that are hard to route: look-alike types side by side, pages inside a document that look like another
# document, near-miss documents that match no type, and titles that are hidden or weak. Long documents nobody would
# misroute (a 9-page appraisal, a 6-page recorded statement) aren't in these batches.
# spec keys added here: tpl (a named template), hide_title ('sticky', 'stamp' or 'cut'), upside (this document's
# last page is fed upside down), and the template flags printout, check_images, discharge and specials_page.

def filed_year(c):
    """The last tax year whose W-2s and return a borrower would have by the application date."""
    applied = date.fromisoformat(c['applied'])
    return applied.year - (1 if applied.month >= 4 else 2)


def loan_01(c, rng):
    y = filed_year(c)
    return [
        D('verification_of_employment', 'fax', who='borrower', job=0, sender='employer:borrower', printout=True),
        D('pay_stub', 'fax', who='borrower', job=0, period=0, sender='employer:borrower', hide_title='cut'),
        D('w2', 'upload', who='borrower', job=0, year=y),
        D('pay_stub', 'upload', who='borrower', job=0, period=1),
        near('w2', 'form_1099_style', 'upload', variant='nec', who='borrower', year=y),
        D('bank_statement', 'upload', account=0, month=0, check_images=True),
        near('bank_statement', 'credit_card_statement_style', 'upload', month=0),
        D('investment_statement', 'upload', upside=True),
        D('bank_statement', 'upload', account=0, month=1),
        D('gift_letter', 'upload'),
        D('letter_of_explanation', 'upload', topic=0),
        D('letter_of_explanation', 'mail', topic=1),
        D('loan_estimate', 'system', hide_title='sticky'),
        D('closing_disclosure', 'system'),
        near('closing_disclosure', 'settlement_statement_style', 'fax', sender='title'),
    ]


def loan_02(c, rng):
    y = filed_year(c)
    return [
        D('photo_id', 'upload', who='borrower'),
        D('pay_stub', 'upload', who='co_borrower', job=0, period=0),
        D('w2', 'upload', who='co_borrower', job=0, year=y),
        D('pay_stub', 'upload', who='borrower', job=0, period=0),
        D('w2', 'upload', who='borrower', job=0, year=y),
        D('pay_stub', 'upload', who='borrower', job=0, period=1, hide_title='sticky'),
        near('w2', 'form_1099_style', 'upload', variant='int', who='borrower', year=y),
        D('w2', 'upload', who='borrower', job=0, year=y - 1),
        D('verification_of_employment', 'fax', who='co_borrower', job=0, sender='employer:co_borrower', printout=True),
        D('tax_return', 'upload', year=y),
        D('bank_statement', 'upload', account=1, month=0),
        near('purchase_agreement', 'residential_lease_style', 'upload'),
        D('letter_of_explanation', 'upload', topic=0, upside=True),
        D('gift_letter', 'upload'),
        D('loan_estimate', 'system'),
        D('closing_disclosure', 'system', hide_title='stamp'),
    ]


def claim_01(c, rng):
    return [
        D('loss_notice', 'system'),
        D('repair_estimate', 'fax', version=0, vehicle='insured', sender='shop'),
        near('repair_estimate', 'towing_invoice_style', 'fax', vehicle='insured', sender='shop', upside=True),
        D('repair_estimate', 'fax', version=1, vehicle='insured', sender='shop', hide_title='cut'),
        near('repair_estimate', 'rental_invoice_style', 'mail'),
        D('repair_estimate', 'upload', version=0, vehicle='claimant'),
        D('medical_records', 'fax', provider=0, visit=0, sender='hospital', discharge=True),
        D('hospital_bill', 'fax', sender='hospital'),
        D('hospital_bill', 'fax', sender='hospital', tpl='hospital_bill/patient_statement_style'),
        D('medical_bill', 'fax', provider=0, sender='hospital'),
        near('medical_bill', 'eob_style', 'mail', provider=0),
        D('medical_records', 'fax', provider=1, visit=0, sender='clinic:1'),
        D('medical_bill', 'fax', provider=1, period=0, sender='clinic:1', tpl='medical_bill/clinic_statement_style'),
        D('medical_bill', 'fax', provider=1, period=1, sender='clinic:1'),
        D('medical_records', 'fax', provider=1, visit=1, sender='clinic:1'),
        D('wage_verification', 'fax', sender='employer:claimant'),
        D('pay_stub', 'fax', who='claimant', job=0, period=0, sender='employer:claimant'),
        D('w2', 'upload', who='claimant', job=0, year=date.fromisoformat(c['loss_date']).year - 1),
    ]


def claim_02(c, rng):
    return [
        D('policy_declarations', 'system'),
        near('policy_declarations', 'homeowners_declarations_style', 'mail'),
        D('vehicle_valuation', 'system'),
        D('repair_estimate', 'upload', version=0, vehicle='claimant', hide_title='sticky'),
        D('representation_letter', 'fax', sender='attorney'),
        D('medical_authorization', 'fax', sender='attorney'),
        D('medical_records', 'fax', provider=2, visit=0, sender='clinic:2'),
        D('medical_bill', 'fax', provider=2, period=0, sender='clinic:2'),
        near('medical_bill', 'eob_style', 'mail', provider=2),
        D('medical_bill', 'fax', provider=1, period=0, sender='clinic:1', tpl='medical_bill/clinic_statement_style'),
        D('hospital_bill', 'fax', sender='hospital', upside=True),
        D('wage_verification', 'fax', sender='employer:claimant'),
        D('pay_stub', 'fax', who='claimant', job=0, period=0, sender='employer:claimant'),
        D('pay_stub', 'fax', who='claimant', job=0, period=1, sender='employer:claimant'),
        D('demand_letter', 'mail', specials_page=True),
    ]


# id: (kind, plan, what the case needs for that plan)
PACKETS = {
    'loan-01': ('loan', loan_01, lambda c: not c['co_borrower'] and c['gift'] and c['brokerage']),
    'loan-02': ('loan', loan_02, lambda c: c['co_borrower'] and c['gift'] and len(c['accounts']) >= 2),
    'claim-01': ('claim', claim_01, lambda c: not c['insured_vehicle']['total_loss'] and c['clinics']),
    'claim-02': ('claim', claim_02, lambda c: c['insured_vehicle']['total_loss'] and c['attorney'] and len(c['clinics']) >= 2),
}


# ------------------------------------------------------------------ fax transmissions
def party(c, who):
    """Name, company, phone and fax of whoever sends a fax."""
    rng = random.Random(f"{c['seed']}-{who}")
    fax = lambda: f"({rng.randrange(201, 989)}) 555-{rng.randrange(100, 9999):04d}"
    if c['kind'] == 'loan':
        if who.startswith('employer:'):
            j = c[who.split(':')[1]]['jobs'][0]
            return {'name': j['hr_contact'], 'company': j['employer'], 'address': docs.addr(j['address']), 'phone': j['phone'], 'fax': fax()}
        if who == 'title':
            t = c['title']
            return {'name': t['officer'], 'company': t['company'], 'address': docs.addr(t['address']), 'phone': t['phone'], 'fax': fax()}
        if who == 'hazard_agent':
            h = c['hazard']
            return {'name': f"{rng.choice(['Agency', 'Service'])} Desk", 'company': h['agent'], 'address': docs.addr(c['lender']['address']), 'phone': h['agent_phone'], 'fax': fax()}
        if who == 'buyer_agent':
            a = c['agents']['buyer']
            return {'name': a['name'], 'company': a['firm'], 'address': docs.addr(c['property']), 'phone': fax(), 'fax': fax()}
    else:
        if who == 'hospital':
            h = c['hospital']
            return {'name': 'Health Information Management', 'company': h['name'], 'address': docs.addr(h['address']), 'phone': h['phone'], 'fax': fax()}
        if who.startswith('clinic:'):
            k = c['clinics'][int(who.split(':')[1]) - 1]
            return {'name': 'Billing Office', 'company': k['name'], 'address': docs.addr(k['address']), 'phone': k['phone'], 'fax': fax()}
        if who == 'attorney':
            a = c['attorney']
            return {'name': a['name'], 'company': a['firm'], 'address': docs.addr(a['address']), 'phone': a['phone'], 'fax': a['fax']}
        if who == 'employer:claimant':
            j = c['claimant']['jobs'][0]
            return {'name': j['hr_contact'], 'company': j['employer'], 'address': docs.addr(j['address']), 'phone': j['phone'], 'fax': fax()}
        if who == 'police':
            p = c['police']
            return {'name': 'Records Division', 'company': p['agency'], 'address': docs.addr(c['claimant']['address']), 'phone': fax(), 'fax': fax()}
        if who == 'shop':
            s = c['shop']
            return {'name': s['estimator'], 'company': s['name'], 'address': docs.addr(s['address']), 'phone': s['phone'], 'fax': fax()}
    return None


def recipient(c):
    if c['kind'] == 'loan':
        lender = c['lender']
        return {'name': lender['processor'], 'company': lender['name'], 'fax': lender['fax'], 'phone': lender['phone']}
    ins = c['insurer']
    return {'name': ins['adjuster'], 'company': ins['name'], 'fax': ins['fax'], 'phone': ins['adjuster_phone']}


def subject(c, docs_in):
    who = c['borrower']['last'] if c['kind'] == 'loan' else c['claimant']['last']
    ref = f"Loan #{c['loan']['number']}" if c['kind'] == 'loan' else f"Claim {c['claim_number']}"
    labels = sorted({team_of(c['kind'], d['type'])[1] for d in docs_in})
    return f"{ref} - {who}", ', '.join(labels)


def transmissions(seq, c, rng):
    """Consecutive faxed documents from the same sender go in one transmission: optionally a cover sheet, and the
    fax machine's header line on every page, numbered across the whole transmission."""
    out, i = [], 0
    while i < len(seq):
        d = seq[i]
        if d['source'] != 'fax' or not d['spec'].get('sender'):
            out.append(d)
            i += 1
            continue
        j = i
        while j < len(seq) and seq[j]['source'] == 'fax' and seq[j]['spec'].get('sender') == d['spec']['sender']:
            j += 1
        group = seq[i:j]
        sender = party(c, d['spec']['sender'])
        tx = {'sender': sender, 'id': len(out), 'when': fax_when(c, rng)}
        if sender and rng.random() < 0.7:
            re_line, what = subject(c, group)
            cover = D('fax_cover_sheet', 'fax', sender=sender, to={**recipient(c), 're': re_line}, pages=None,
                      note=rng.choice([f'Attached: {what}.', f'{what} as requested.', f'Please see attached {what.lower()}. Call with any questions.',
                                       f'Re your request - {what.lower()} enclosed.', 'Documents attached as requested.']))
            group = [cover] + group
        for g in group:
            g['tx'] = tx
        out += group
        i = j
    return out


# ------------------------------------------------------------------ page handling
FONT = '/System/Library/Fonts/Supplemental/Courier New.ttf'


def fax_header(img, sender, when, k, n):
    """The line a fax machine prints across the top of each page it sends."""
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 17)
    text = f"{when:%m/%d/%Y %H:%M}  FAX {sender['fax']}   {sender['company'][:34].upper():34}   P.{k:03d}/{n:03d}"
    d.rectangle([0, 0, img.width, 30], fill=255)
    d.text((40, 6), text, fill=0, font=f)
    return img


def blank_page(size, rng):
    """The back of a single-sided page: near-white with a little show-through and scanner noise."""
    w, h = size
    im = Image.new('L', (w, h), 250)
    d = ImageDraw.Draw(im)
    for _ in range(rng.randint(0, 3)):  # faint bleed-through lines
        y = rng.randrange(100, h - 100)
        d.line([(rng.randrange(80, 300), y), (rng.randrange(w - 500, w - 80), y)], fill=238, width=3)
    return im


def encode(img):
    """Bilevel fax pages as PNG; everything else as JPEG, like a scanner's PDF."""
    b = io.BytesIO()
    if _bilevel(img):
        img.convert('1').save(b, 'PNG', optimize=True)
    else:
        img.save(b, 'JPEG', quality=72)
    return b.getvalue()


def _bilevel(img):
    h = img.histogram()
    return sum(h[1:255]) < 0.002 * img.width * img.height


def rotate_boxes(boxes, size):
    w, h = size
    return [{**b, 'box': [w - b['box'][2], h - b['box'][3], w - b['box'][0], h - b['box'][1]]} for b in boxes]


FONTS = '/System/Library/Fonts/Supplemental/'
NOTES = ['for file', 'pls review', "rec'd - see attached", 'UW cond. #4', 'copy for file', 'per your request', 'FYI', 'scan to file']


def hide_title(img, box, mode, rng, when):
    """What happens to a title on its way into the file. Returns the page and how far its content moved up.
    sticky: a sticky note left on the page, over the title. stamp: a received stamp inked over it.
    cut: the fax cut off the top of the page, title and all."""
    x0, y0, x1, y1 = box
    w, h = img.size
    if mode == 'cut':
        dy = min(int(y1) + rng.randrange(6, 20), h // 4)
        out = Image.new('L', (w, h), 255)
        out.paste(img.crop((0, dy, w, h)), (0, 0))
        return out, dy
    if mode == 'sticky':
        nw, nh = min(max(int(x1 - x0) + 80, 420), 620), max(int(y1 - y0) + 70, 300)  # a 3 in note covers most titles
        note = Image.new('L', (nw, nh), 228)
        d = ImageDraw.Draw(note)
        d.rectangle([0, 0, nw - 1, 26], fill=218)  # the glue strip
        f = ImageFont.truetype(FONTS + 'Bradley Hand Bold.ttf', 46)
        d.text((24, 60), rng.choice(NOTES), fill=40, font=f)
        d.text((24, 60 + 62), rng.choice(['- J.', '- M', 'thx', '']), fill=40, font=f)
        mask = Image.new('L', note.size, 255)
        ang = rng.uniform(-4, 4)
        note, mask = note.rotate(ang, expand=True, fillcolor=255), mask.rotate(ang, expand=True)
        cx, cy = x0 + min(nw, x1 - x0) / 2 + rng.uniform(-20, 20), (y0 + y1) / 2 + rng.uniform(-10, 10)
        shadow = Image.new('L', note.size, 205)
        img.paste(shadow, (int(cx - note.width / 2) + 6, int(cy - note.height / 2) + 7), mask)
        img.paste(note, (int(cx - note.width / 2), int(cy - note.height / 2)), mask)
        return img, 0
    # stamp: heavy ink, darkened onto the page so the title underneath is lost in it
    sw, sh = max(int(x1 - x0) + 60, 520), max(int(y1 - y0) + 60, 190)
    st = Image.new('L', (sw, sh), 255)
    d = ImageDraw.Draw(st)
    d.rounded_rectangle([4, 4, sw - 5, sh - 5], radius=18, outline=0, width=10)
    fb = ImageFont.truetype(FONTS + 'Arial Bold.ttf', int(sh * 0.36))
    fs = ImageFont.truetype(FONTS + 'Arial Bold.ttf', int(sh * 0.17))
    d.text((sw / 2, sh * 0.36), 'RECEIVED', fill=0, font=fb, anchor='mm')
    d.text((sw / 2, sh * 0.74), f"{when:%b %d %Y}".upper(), fill=0, font=fs, anchor='mm')
    ink = rng.randrange(45, 70)
    st = st.point(lambda v: 255 - (255 - v) * (255 - ink) // 255)
    ang = rng.uniform(-9, 9)
    st = st.rotate(ang, expand=True, fillcolor=255)
    ox, oy = int((x0 + x1) / 2 - st.width / 2 + rng.uniform(-20, 20)), int((y0 + y1) / 2 - st.height / 2)
    region = img.crop((ox, oy, ox + st.width, oy + st.height))
    img.paste(ImageChops.darker(region, st), (ox, oy))
    return img, 0


# ------------------------------------------------------------------ build one packet
def case_for(pid, kind, want):
    """The first seed from the packet's id whose case has what the packet's plan needs (a co-borrower, an attorney...)."""
    base = 1000 + int(hashlib.sha1(pid.encode()).hexdigest(), 16) % 90000
    for seed in range(base, base + 500):
        c = docs.make_case(kind, seed)
        if want(c):
            return seed, c
    raise SystemExit(f'{pid}: no case in 500 seeds has what the plan needs')


def group_of(kind, d):
    t = d['spec'].get('near_miss') or d['type']
    return next((i for i, g in enumerate(LOOK_ALIKE[kind]) if t in g), None)


def challenges(kind, seq, by_n):
    """Why each page of each document is hard to route, or 'easy'. Per document n: a list, one entry per page, of
    the challenges on that page (most telling first)."""
    filed = [n for n in range(1, len(seq) + 1) if seq[n - 1]['type'] != 'fax_cover_sheet']
    out = {}
    for n in range(1, len(seq) + 1):
        d, t, pngs, info = by_n[n]
        doc = []
        if d['type'] == 'other' and d['spec'].get('near_miss'):
            doc.append('near_miss')
        if d['type'] == 'fax_cover_sheet':
            doc.append('cover_sheet')
        else:
            i = filed.index(n)
            g = group_of(kind, d)
            nbrs = [seq[m - 1] for m in filed[max(0, i - 1):i] + filed[i + 1:i + 2]]
            mine = d['spec'].get('near_miss') and 'other' or d['type']
            if g is not None and any(group_of(kind, e) == g and (e['spec'].get('near_miss') and 'other' or e['type']) != mine for e in nbrs):
                doc.append('look_alike')
        weak_first = bool(d['spec'].get('hide_title')) or pathlib.Path(t).name.split('.')[0] in WEAK_TITLE_STYLES
        pages = []
        for k in range(len(pngs)):
            here = []
            if info.get('looks') and info['looks'][k]:
                here.append('inside_page')
            if k == 0 and weak_first:
                here.append('weak_title')
            pages.append(here + doc or ['easy'])
        out[n] = pages
    return out


ORDER = ['near_miss', 'inside_page', 'weak_title', 'look_alike', 'cover_sheet', 'easy']


def build(pid, kind, plan, want, rd):
    seed, c = case_for(pid, kind, want)
    rng = random.Random(seed)
    seq = transmissions(plan(c, rng), c, rng)
    work = BUILD / pid
    work.mkdir(parents=True, exist_ok=True)
    for d in seq:  # a settlement statement agrees to the cent with the Closing Disclosure in the same packet
        if d['spec'].get('tpl') == 'other/settlement_statement_style':
            d['spec']['cd_seed'] = seed * 100 + next(n for n, e in enumerate(seq, 1) if e['type'] == 'closing_disclosure')
    by_n = {}
    for n, d in enumerate(seq, 1):
        if d['type'] == 'fax_cover_sheet':
            continue  # rendered once the transmission's page count is known
        dseed = seed * 100 + n
        t = tpl(d['type'], random.Random(dseed), c, d['spec'])
        pngs, info = rd.render(t, c, d['spec'], dseed, work / 'clean', f'd{n:03d}')
        if info['problems']:
            raise SystemExit(f"{pid} document {n} ({d['type']}, {t.name}): {info['problems'][:3]}")
        by_n[n] = (d, t, pngs, info)
    # cover sheets now: pages = cover + every page sent after it in the transmission
    for n, d in enumerate(seq, 1):
        if d['type'] == 'fax_cover_sheet':
            sent = [m for m, e in enumerate(seq, 1) if e.get('tx') is d['tx'] and m != n]
            d['spec']['pages'] = 1 + sum(len(by_n[m][2]) for m in sent)
            d['spec']['date'] = d['tx']['when'].date().isoformat()
            t = tpl('fax_cover_sheet', random.Random(seed * 100 + n), c, d['spec'])
            pngs, info = rd.render(t, c, d['spec'], seed * 100 + n, work / 'clean', f'd{n:03d}')
            by_n[n] = (d, t, pngs, info)
    tags = challenges(kind, seq, by_n)
    # hidden titles, fax headers, damage, blank backs and the upside-down page; bind
    pdf = fitz.open()
    gt_docs, gt_pages, thumbs = [], [], []
    tx_pages = {}
    for n in range(1, len(seq) + 1):
        d, t, pngs, info = by_n[n]
        drng = random.Random(seed * 100 + n + 7)
        hard = any(x != ['easy'] and x != ['cover_sheet'] for x in tags[n])
        kind_dmg = drng.choice((HARD_DAMAGE if hard else SOURCE_DAMAGE)[d['source']])
        if kind_dmg == 'fax_hard' and d['type'] in SMALL_PRINT:
            kind_dmg = 'fax'
        team, label = team_of(kind, d['type'])
        start = len(gt_pages) + 1
        fields = []
        tx = d.get('tx')
        if tx:
            tx_pages.setdefault(tx['id'], [m for m in range(1, len(seq) + 1) if by_n[m][0].get('tx') is tx])
            tx_total = sum(len(by_n[m][2]) for m in tx_pages[tx['id']])
            before = sum(len(by_n[m][2]) for m in tx_pages[tx['id']] if m < n)
        hidden = d['spec'].get('hide_title')
        title1 = next((x for x in info['title'] if x['page'] == 1), None)
        for k, png in enumerate(pngs, 1):
            clean = Image.open(png).convert('L')
            boxes = [b for b in info['fields'] + info['title'] if b['page'] == k]
            if k == 1 and hidden and title1:
                when = tx['when'] if tx else datetime.fromisoformat((c['applied'] if kind == 'loan' else c['loss_date']) + 'T09:00') + timedelta(days=drng.randrange(5, 30))
                clean, dy = hide_title(clean, title1['box'], hidden, drng, when)
                if dy:  # the top of the page is gone: so are the boxes in it
                    boxes = [{**b, 'box': [b['box'][0], b['box'][1] - dy, b['box'][2], b['box'][3] - dy]} for b in boxes]
                    boxes = [b for b in boxes if b['box'][1] >= 0]
            if tx and tx['sender']:
                clean = fax_header(clean, tx['sender'], tx['when'], before + k, tx_total)
            img, f = damage.KINDS[kind_dmg](clean, drng)
            page_fields = [{**b, 'page': len(gt_pages) + 1, 'box': damage.box_after(f, b['box'])} for b in boxes]
            rotated = bool(d['spec'].get('upside')) and k == len(pngs)
            if rotated:
                img = img.rotate(180)
                page_fields = rotate_boxes(page_fields, img.size)
            fields += page_fields
            add_page(pdf, img)
            tg = sorted(tags[n][k - 1], key=ORDER.index)
            gt_pages.append({'page': len(gt_pages) + 1, 'document': n, 'blank': False, 'rotated': rotated, 'size': list(img.size),
                             'challenge': tg[0], 'challenges': tg, 'looks_like': (info.get('looks') or [None] * len(pngs))[k - 1]})
            thumbs.append((img, n, k == 1, False))
        # the blank back of a single-sided original, scanned duplex
        if d['source'] in ('mail', 'system') and drng.random() < 0.1:
            img = blank_page(img.size, drng)
            img, _ = damage.KINDS['scan'](img, drng)
            add_page(pdf, img)
            gt_pages.append({'page': len(gt_pages) + 1, 'document': n, 'blank': True, 'rotated': False, 'size': list(img.size),
                             'challenge': None, 'challenges': [], 'looks_like': None})
            thumbs.append((img, n, False, True))
        gt_docs.append({'document': n, 'type': d['type'], 'label': label, 'team': team, 'start': start, 'end': len(gt_pages),
                        'pages': list(range(start, len(gt_pages) + 1)), 'source': d['source'], 'damage': kind_dmg,
                        'near_miss_of': d['spec'].get('near_miss'), 'title_hidden': hidden,
                        'fax_transmission': tx['id'] if tx else None, 'template': info['template'],
                        'spec': {k: v for k, v in d['spec'].items() if k not in ('sender', 'to', 'tpl')},
                        'printed_title': title1['text'] if title1 else None,
                        'key_values': {b['field']: b['text'] for b in info['fields'] if not b['field'].startswith(('line_items', 'holdings', 'comparables', 'service_lines', 'policies', 'claims', 'diagnosis'))},
                        'boxes': fields})
    pdf.save(DATA / 'packets' / f'{pid}.pdf', garbage=3, deflate=True)
    gt = {'id': pid, 'kind': kind, 'case_seed': seed, 'pages': len(gt_pages), 'documents': gt_docs, 'page_list': gt_pages,
          'case': summary(c)}
    json.dump(gt, open(DATA / 'ground_truth' / f'{pid}.json', 'w'), indent=1, default=str)
    contact_sheet(pid, thumbs)
    return gt


def fax_when(c, rng):
    base = date.fromisoformat(c['applied'] if c['kind'] == 'loan' else c['loss_date'])
    day = base + timedelta(days=rng.randrange(3, 40))
    return datetime(day.year, day.month, day.day, rng.randrange(8, 18), rng.randrange(0, 60))


def add_page(pdf, img):
    w, h = img.size
    page = pdf.new_page(width=w * 72 / 192, height=h * 72 / 192)
    page.insert_image(page.rect, stream=encode(img))


def summary(c):
    if c['kind'] == 'loan':
        return {'borrowers': [c['borrower']['name']] + ([c['co_borrower']['name']] if c['co_borrower'] else []), 'loan_number': c['loan']['number'],
                'lender': c['lender']['name'], 'property': docs.addr(c['property']), 'applied': c['applied']}
    return {'claim_number': c['claim_number'], 'insurer': c['insurer']['name'], 'insured': c['insured']['name'],
            'claimant': c['claimant']['name'], 'loss_date': c['loss_date']}


def contact_sheet(pid, thumbs):
    """Every page as a small numbered thumbnail; a thick bar marks the first page of each document."""
    tw, th, cols = 170, 220, 10
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (tw + 10) + 10, rows * (th + 30) + 10), 'white')
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 15)
    for i, (img, n, first, blank) in enumerate(thumbs):
        x, y = 10 + (i % cols) * (tw + 10), 10 + (i // cols) * (th + 30)
        t = img.copy()
        t.thumbnail((tw, th))
        sheet.paste(t.convert('RGB'), (x, y + 24))
        if first:
            d.rectangle([x - 4, y + 22, x - 1, y + 24 + th], fill=(220, 40, 30))
        d.text((x, y + 3), f"p{i + 1}  d{n}{'  blank' if blank else ''}", fill=(0, 0, 0), font=f)
    (DATA / 'contact-sheets').mkdir(exist_ok=True)
    sheet.save(DATA / 'contact-sheets' / f'{pid}.jpg', quality=70)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    for sub in ('packets', 'ground_truth'):
        (DATA / sub).mkdir(exist_ok=True)
    manifest = []
    with docs.Renderer() as rd:
        for pid, (kind, plan, want) in PACKETS.items():
            if a.only and pid not in a.only:
                continue
            gt = build(pid, kind, plan, want, rd)
            types, chal = {}, {}
            for d in gt['documents']:
                types[d['type']] = types.get(d['type'], 0) + 1
            for p in gt['page_list']:
                if p['challenge']:
                    chal[p['challenge']] = chal.get(p['challenge'], 0) + 1
            manifest.append({'id': pid, 'kind': kind, 'seed': gt['case_seed'], 'pages': gt['pages'], 'documents': len(gt['documents']),
                             'blank_pages': sum(p['blank'] for p in gt['page_list']), 'rotated_pages': sum(p['rotated'] for p in gt['page_list']),
                             'fax_transmissions': len({d['fax_transmission'] for d in gt['documents'] if d['fax_transmission'] is not None}),
                             'challenges': chal, 'types': types})
            print(f"{pid:9} {gt['pages']:4} pages {len(gt['documents']):3} documents  {chal}")
    if not a.only:
        for m in manifest:  # alternate within each kind, so calibration and test get the same mix
            same = [x for x in manifest if x['kind'] == m['kind']]
            m['split'] = 'calibration' if same.index(m) % 2 == 0 else 'test'
        json.dump(manifest, open(DATA / 'manifest.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
