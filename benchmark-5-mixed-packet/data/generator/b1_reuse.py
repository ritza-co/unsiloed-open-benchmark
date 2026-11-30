"""Benchmark 1 templates in a packet. The record comes from Benchmark 1's own generator and is then patched to the
case: the W-2 is the borrower's, from the borrower's employer, for the right year; the CMS-1500 bills the claimant's
treatment after the crash. Benchmark 1's renderer prints the patched record and checks every value is printed.

Documents that don't belong in the file (an office-supply invoice, a customs entry) are rendered unpatched."""
import random
import shutil
import sys
from datetime import date, timedelta
from decimal import Decimal

from paths import B1_GENERATOR

sys.path.insert(0, str(B1_GENERATOR))
import records as b1  # noqa: E402
import records_finance as b1f  # noqa: E402
import records_insurance as b1i  # noqa: E402
import render as b1render  # noqa: E402

B1_TEMPLATES = B1_GENERATOR / 'templates'


def _person(case, who):
    return case[who]


def w2(truth, extra, case, spec, rng):
    p = _person(case, spec.get('who', 'borrower'))
    j = p['jobs'][spec.get('job', 0)]
    truth.update(employee_name=f"{p['first']} {p['middle']} {p['last']}", employee_ssn=p['ssn'], employer_name=j['employer'],
                 employer_ein=j['ein'], tax_year=spec['year'])
    a, ea = p['address'], j['address']
    extra.update(first=f"{p['first']} {p['middle']}", last=p['last'], employee_street=a['street'].upper(), employee_town=a['town'].upper(),
                 employee_zip=a['zip'], employer_street=ea['street'].upper(), employer_town=ea['town'].upper(), employer_zip=ea['zip'])
    return truth, extra


def w2_record(case, spec, seed):
    """A W-2 whose gross pay is within 12% of the job's pay: search Benchmark 1's generator for a matching seed."""
    p = _person(case, spec.get('who', 'borrower'))
    annual = p['jobs'][spec.get('job', 0)]['annual']
    best = None
    for k in range(400):
        t, e = b1f.w2(random.Random(seed * 1000 + k))
        gap = abs(e['gross'] - annual) / annual
        if best is None or gap < best[0]:
            best = (gap, t, e)
        if gap < 0.12:
            break
    return best[1], best[2]


def investment_statement(truth, extra, case, spec, rng):
    p = case['borrower']
    applied = date.fromisoformat(case['applied'])
    q_end = date(applied.year, ((applied.month - 1) // 3) * 3 + 1, 1) - timedelta(days=1)  # last quarter end before applying
    q_start = date(q_end.year, q_end.month - 2, 1)
    truth.update(account_holder_name=f"{p['first']} {p['middle']} {p['last']}", institution_name=case['brokerage'] or truth['institution_name'],
                 statement_period_start=q_start.isoformat(), statement_period_end=q_end.isoformat())
    a = p['address']
    extra.update(street=a['street'], town=a['town'], zip=a['zip'])
    return truth, extra


# CMS-1500 lines for injury care after a collision: (code, low, high, modifier) by kind of provider
CARE = {'hospital': [('99284', 380, 720, '25'), ('72040', 140, 260, None), ('70450', 620, 1150, None), ('71046', 90, 180, None), ('96374', 120, 210, None)],
        'Physical Therapy': [('97161', 150, 240, 'GP'), ('97110', 38, 80, 'GP'), ('97140', 35, 75, 'GP'), ('97112', 40, 82, 'GP'), ('97530', 42, 85, 'GP')],
        'Chiropractic': [('98941', 55, 95, None), ('97140', 35, 75, '59'), ('97012', 22, 45, None), ('99203', 120, 190, '25')],
        'default': [('99203', 120, 190, None), ('99213', 95, 160, None), ('72148', 900, 1500, None), ('73030', 70, 140, 'LT'), ('20552', 140, 260, None)]}
INJURY_ICD = {'neck strain': 'S16.1XXA', 'lower back strain': 'S39.012A', 'left shoulder contusion': 'S40.012A',
              'concussion without loss of consciousness': 'S06.0X0A', 'right wrist sprain': 'S63.501A',
              'chest wall contusion from seat belt': 'S20.211A', 'right knee contusion': 'S80.01XA'}
EXTRA_ICD = ['V43.52XA', 'M54.2', 'G44.309', 'M79.1', 'R51.9']


def medical_bill(truth, extra, case, spec, rng):
    p = case['claimant']
    k = spec.get('provider', 0)  # 0 = the hospital, 1.. = clinics
    prov = case['hospital'] if k == 0 else case['clinics'][k - 1]
    kind = 'hospital' if k == 0 else next((x for x in CARE if x in prov['name']), 'default')
    loss = date.fromisoformat(case['loss_date'])
    start = loss if k == 0 else loss + timedelta(days=rng.randrange(3, 12) + 21 * spec.get('period', 0))
    codes = [INJURY_ICD[i] for i in case['injuries']] + EXTRA_ICD
    dx = codes[:len(truth['diagnosis_codes'])]
    for i, line in enumerate(truth['service_lines']):
        code, lo, hi, mod = CARE[kind][i % len(CARE[kind])]
        units = line['units'] if code in ('97110', '97140', '97112', '97530') else 1
        each = b1.money(rng.uniform(lo, hi))
        line.update(service_date=(start + timedelta(days=0 if k == 0 else 2 * (i // 2))).isoformat(), procedure_code=code, modifier=mod,
                    charges=float(b1.money(each * Decimal(str(units)))), units=float(units))
    total = b1.money(sum(Decimal(str(x['charges'])) for x in truth['service_lines']))
    truth.update(patient_name=f"{p['last']}, {p['first']} {p['middle']}", patient_birth_date=p['dob'], diagnosis_codes=dx,
                 billing_provider_name=prov['name'], billing_provider_npi=prov['npi'], federal_tax_id=prov['ein'], total_charge=float(total),
                 amount_paid=None)
    a = p['address']
    last = max(x['service_date'] for x in truth['service_lines'])
    extra.update(street=a['street'].upper(), town=a['town'].upper(), zip=a['zip'], phone=p['phone'].replace('(', '').replace(')', ''),
                 onset=case['loss_date'], signed=(date.fromisoformat(last) + timedelta(days=rng.randrange(1, 9))).isoformat(),
                 provider_street=prov['address']['street'].upper(), provider_town=prov['address']['town'].upper(), insured_name=None,
                 alternates={f'diagnosis_codes[{i}]': [c.replace('.', '')] for i, c in enumerate(dx)})
    return truth, extra


def vehicle_valuation_record(case, spec, seed):
    """The same record the case was built from, so vehicle, claim number and loss date agree with the packet."""
    return b1i.vehicle_valuation(random.Random(case['valuation_seed']), 8)


def vehicle_valuation(truth, extra, case, spec, rng):
    a = case['insured']['address']
    extra.update(street=a['street'], town=a['town'], zip=a['zip'], owner_phone=case['insured']['phone'], loss_type='COLLISION')
    return truth, extra


# B4 type -> (B1 template folder, own record maker or None, patch)
REUSE = {'w2': ('w2', w2_record, w2), 'investment_statement': ('account_statement', None, investment_statement),
         'medical_bill': ('medical_claim', None, medical_bill), 'vehicle_valuation': ('vehicle_valuation', vehicle_valuation_record, vehicle_valuation)}
OTHER = ['invoice', 'receipt', 'customs_entry', 'bill_of_lading', 'insurance_certificate', 'remittance_advice']  # never belong in these files


def b4_type(template):
    folder = template.parent.name
    for t, (f, _, _) in REUSE.items():
        if f == folder:
            return t
    return 'other'


def render(template, case, spec, seed, out, stem):
    typ = b4_type(template)
    original = b1render.make_record
    if typ != 'other':
        folder, maker, patch = REUSE[typ]

        def patched(meta, s):
            truth, extra = maker(case, spec, s) if maker else original(meta, s)
            return patch(truth, extra, case, spec, random.Random(s))
        b1render.make_record = patched
    try:
        b1stem, truth, boxes, npages, info = b1render.render(template, seed, out)
    finally:
        b1render.make_record = original
    problems = b1render.check(truth, boxes)
    pngs = []
    for k in range(1, npages + 1):
        dst = out / f'{stem}-p{k}.png'
        shutil.move(out / f'{b1stem}-p{k}.png', dst)
        pngs.append(dst)
    (out / f'{b1stem}.json').unlink(missing_ok=True)
    title = {'w2': 'W-2', 'investment_statement': None, 'medical_bill': 'HEALTH INSURANCE CLAIM FORM', 'vehicle_valuation': None}.get(typ)
    return pngs, {'template': f'benchmark-1/{template.parent.name}/{template.name}', 'type': typ, 'b1_type': template.parent.name,
                  'title': [], 'fields': boxes, 'page_text': info['page_text'], 'page_sizes': [(816, 1056)] * npages,
                  'looks': [None] * npages, 'problems': problems, 'record': {'truth': truth}, 'b1_title_hint': title}
