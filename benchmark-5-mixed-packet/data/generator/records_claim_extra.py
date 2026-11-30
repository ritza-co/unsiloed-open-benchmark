"""Records for the claim file's hard cases: documents that look like a claim type but aren't one (an Explanation of
Benefits, a towing invoice, a rental invoice, the insured's homeowner declarations, all filed as 'other'), and second
styles of the bills (the hospital's itemised statement, a clinic's statement of account).

Values that other documents in the packet also print come from the same case-seeded sources: the hospital statement
reuses the UB-04 record, and the clinic statement and the EOB use the visit dates and charges in care(c)."""
import random
from collections import OrderedDict
from datetime import date, timedelta

import case as cases
from b1_reuse import CARE
from records_claim_forms import hospital_bill as _ub04_record
from records_claim_narrative import care, scene, timeline, wk

b1, b1i = cases.b1, cases.b1i
FIRST, SURNAMES, TOWNS = cases.FIRST + cases.MORE_FIRST, cases.SURNAMES, cases.TOWNS


def _d(iso):
    return date.fromisoformat(iso)


def _us(d):
    return d.strftime('%m/%d/%Y')


def _m(v):
    return f'${v:,.2f}'


def _crng(c, *tag):
    return random.Random('|'.join(str(x) for x in (c['seed'], 'extra') + tag))


def ub04(c):
    """The UB-04 record for the case's emergency visit, drawn from a case-seeded generator. The UB-04 template draws its
    record from the document's own seed; seeding records_claim_forms.hospital_bill with f"hospital-bill-{seed}" as well
    would make the two agree line for line."""
    return _ub04_record(c, random.Random(f"hospital-bill-{c['seed']}"), {})


def health_plan(c):
    """The claimant's health plan through their employer: one fact of the case."""
    r = _crng(c, 'health-plan')
    s = r.choice(SURNAMES)
    name = r.choice([f'{s} Health Plan', f'{r.choice(TOWNS)} Health Partners', f'{s} Mutual Health', f'BlueRidge {s} Health Plan',
                     f'{r.choice(TOWNS)} Valley HealthCare'])
    plan = r.choice(['PPO 1500', 'Choice PPO', 'Open Access Plus', 'HMO Select', 'PPO Gold 1000', 'HDHP 3000'])
    member, group = b1.lookalike_id(r, r.choice(['AAA9#9#9#9#9', 'W9#9#9#9#9', '9#9#9#9#9#9'])), f'{r.randrange(10000, 999999)}'
    u = ub04(c)
    if u['health']:  # the UB-04 names the plan as primary payer: use its name and the member's IDs
        name = u['payer_a'].title()
        member, group = u['member_id'], u['group']
    return {'name': name, 'plan': plan, 'member_id': member,
            'group': group, 'group_name': c['claimant']['jobs'][0]['employer'],
            'address': cases.address(r), 'phone': f'1-8{r.randrange(0, 9)}{r.randrange(0, 9)}-555-{r.randrange(1000, 9999)}',
            'deductible': r.choice([500.0, 1000.0, 1500.0, 2000.0, 3000.0]), 'coins': r.choice([0.1, 0.2, 0.2, 0.3]),
            'copay_er': r.choice([150.0, 250.0, 300.0]), 'copay_ov': r.choice([25.0, 30.0, 40.0, 50.0]),
            'oop_max': r.choice([4000.0, 5500.0, 6350.0, 7500.0])}


# ---------------------------------------------------------------- clinic visits as billed lines

CPT = {'97161': 'PT EVALUATION LOW COMPLEXITY', '97162': 'PT EVALUATION MOD COMPLEXITY', '97110': 'THERAPEUTIC EXERCISE EA 15 MIN',
       '97140': 'MANUAL THERAPY TECHNIQUES EA 15 MIN', '97112': 'NEUROMUSCULAR REEDUCATION EA 15 MIN', '97530': 'THERAPEUTIC ACTIVITIES EA 15 MIN',
       '97010': 'HOT OR COLD PACKS', '97014': 'ELECTRICAL STIMULATION UNATTENDED', '97012': 'MECHANICAL TRACTION',
       '98941': 'CHIROPRACTIC MANIP SPINAL 3-4 REGIONS', '98940': 'CHIROPRACTIC MANIP SPINAL 1-2 REGIONS',
       '99203': 'OFFICE VISIT NEW PATIENT LEVEL 3', '99204': 'OFFICE VISIT NEW PATIENT LEVEL 4', '99213': 'OFFICE VISIT EST PATIENT LEVEL 3',
       '99214': 'OFFICE VISIT EST PATIENT LEVEL 4', '72148': 'MRI LUMBAR SPINE W/O CONTRAST', '72141': 'MRI CERVICAL SPINE W/O CONTRAST',
       '73030': 'X-RAY SHOULDER 2+ VIEWS', '72040': 'X-RAY CERVICAL SPINE 2-3 VIEWS', '20552': 'TRIGGER POINT INJ 1-2 MUSCLES'}


def _codes_for(kind, first, rng, injuries):
    """The procedure codes of one visit, from the same code sets the CMS-1500s for these providers bill."""
    if kind in ('pt', 'rehab'):
        if first:
            return [('97161' if rng.random() < 0.6 else '97162', 'GP', 1), ('97110', 'GP', rng.randint(1, 2)), ('97140', 'GP', 1)]
        out = [('97110', 'GP', rng.randint(2, 3)), ('97140', 'GP', rng.randint(1, 2))]
        out += [(rng.choice(['97112', '97530']), 'GP', 1)] if rng.random() < 0.7 else []
        return out + ([('97010', 'GP', 1)] if rng.random() < 0.3 else [])
    if kind == 'chiro':
        out = [('99203', '25', 1)] if first else []
        out += [('98941' if rng.random() < 0.7 else '98940', '', 1), ('97140', '59', 1)]
        return out + ([(rng.choice(['97012', '97014']), '', 1)] if rng.random() < 0.6 else [])
    if kind == 'imaging':
        return [('72141' if 'neck strain' in injuries else '72148', '', 1)]
    if first:
        out = [('99204' if kind == 'ortho' else '99203', '', 1)]
        return out + ([('73030', 'LT', 1)] if 'left shoulder contusion' in injuries else [('72040', '', 1)] if rng.random() < 0.4 else [])
    out = [('99214' if kind == 'ortho' and rng.random() < 0.5 else '99213', '25' if kind == 'ortho' else '', 1)]
    return out + ([('20552', '', 1)] if kind == 'ortho' and rng.random() < 0.35 else [])


def _weight(code):
    for rows in CARE.values():
        for cd, lo, hi, _ in rows:
            if cd == code:
                return (lo + hi) / 2
    return {'97162': 210, '97010': 30, '97014': 32, '98940': 60, '99204': 260, '99214': 180, '72141': 1200, '73030': 105, '72040': 110}.get(code, 100)


def visits(c, k):
    """The visits to clinic k (1-based), each split into billed lines whose charges add up to the visit charge that the
    medical records and the demand letter quote."""
    cv = care(c)['clinics'][k - 1]
    r = _crng(c, 'clinic-lines', k)
    out = []
    for i, (iso, charge) in enumerate(zip(cv['dates'], cv['charges'])):
        codes = _codes_for(cv['kind'], i == 0, r, c['injuries'])
        w = [_weight(cd) * u for cd, _, u in codes]
        lines, left = [], round(charge, 2)
        for j, (cd, mod, u) in enumerate(codes):
            amt = left if j == len(codes) - 1 else round(charge * w[j] / sum(w), 2)
            left = round(left - amt, 2)
            lines.append({'code': cd, 'mod': mod, 'desc': CPT[cd], 'units': u, 'charge': amt})
        out.append({'date': iso, 'lines': lines, 'total': round(charge, 2)})
    return cv['kind'], out


def _provider(c, k):
    if k == 0:
        h = c['hospital']
        return {'name': h['name'], 'address': h['address'], 'phone': h['phone'], 'npi': h['npi'], 'ein': h['ein'], 'who': h['physician']}
    cl = c['clinics'][k - 1]
    return {'name': cl['name'], 'address': cl['address'], 'phone': cl['phone'], 'npi': cl['npi'], 'ein': cl['ein'], 'who': cl['provider']}


# ---------------------------------------------------------------- Explanation of Benefits (other)

ED_GROUPS = [('0450', 'Emergency room services'), ('035', 'CT scan'), ('032', 'Diagnostic X-ray'), ('030', 'Laboratory'), ('073', 'EKG'),
             ('026', 'IV therapy'), ('025', 'Pharmacy'), ('063', 'Pharmacy - injectable drugs'), ('027', 'Medical/surgical supplies')]
REMARKS = {'A1': "The provider's charge is more than the amount your plan allows for this service. An in-network provider agrees not to bill you for the difference.",
           'D1': 'This amount was applied to your annual deductible.',
           'C2': 'This is your coinsurance share of the allowed amount.',
           'P1': 'This is your copayment for this type of visit.',
           'N4': 'This service is included in the payment for another service on the same day and is not paid separately. You do not owe this amount.',
           'M7': 'Our records show this care may be related to a motor vehicle accident. If another insurer, such as an auto policy, is responsible, we may seek repayment from it. Please complete the accident questionnaire we mailed you.'}


def eob(c, rng, spec):
    """Seeded by the case and provider, so the hospital's statement can quote the same plan payment."""
    k = spec.get('provider', 0)
    rng = _crng(c, 'eob', k)
    hp = health_plan(c)
    prov = _provider(c, k)
    p = c['claimant']
    loss = _d(c['loss_date'])
    raw = []  # (date iso, description, code, billed)
    if k == 0:
        u = ub04(c)
        for prefix, label in ED_GROUPS:
            amt = round(sum(x['charge'] for x in u['lines'] if x['rev'].startswith(prefix)), 2)
            if amt:
                code = next(x['rev'] for x in u['lines'] if x['rev'].startswith(prefix))
                raw.append((loss.isoformat(), label, code, amt))
        acct = u['pcn']
        last = loss
    else:
        kind, vs = visits(c, k)
        n = min(len(vs), rng.choice([1, 2, 3, 4, 5, 6]) if kind not in ('imaging',) else 1)
        for v in vs[:n]:
            for ln in v['lines']:
                raw.append((v['date'], ln['desc'].title().replace('Ea 15 Min', '(each 15 min)').replace('Mri', 'MRI').replace('Pt ', 'PT ').replace(' Or ', ' or ').replace(' W/O ', ' w/o ').replace('X-Ray', 'X-ray'),
                            ln['code'], ln['charge']))
        acct = f"{rng.randrange(10000, 999999)}"
        last = _d(vs[n - 1]['date'])
    ded_left = round(hp['deductible'] * rng.choice([1.0, 0.6, 0.3, 0.15, 0.0, 0.0]), 2)
    rate = rng.uniform(0.38, 0.62) if k == 0 else rng.uniform(0.5, 0.78)
    lines = []
    for i, (iso, desc, code, billed) in enumerate(raw):
        rem = ['A1']
        if code in ('97010',) and rng.random() < 0.7:
            lines.append(dict(date=iso, desc=desc, code=code, billed=billed, allowed=0.0, ded=0.0, copay=0.0, coins=0.0, paid=0.0, owe=0.0, rem=['N4']))
            continue
        allowed = round(billed * rate * rng.uniform(0.93, 1.07), 2)
        copay = 0.0
        if k == 0 and i == 0:
            copay = min(hp['copay_er'], allowed)
            rem.append('P1')
        elif k > 0 and code.startswith('992') and hp['plan'] != 'HDHP 3000':
            copay = min(hp['copay_ov'], allowed)
            rem.append('P1')
        ded = min(ded_left, round(allowed - copay, 2))
        ded_left = round(ded_left - ded, 2)
        if ded:
            rem.append('D1')
        coins = round((allowed - copay - ded) * hp['coins'], 2)
        if coins:
            rem.append('C2')
        paid = round(allowed - copay - ded - coins, 2)
        lines.append(dict(date=iso, desc=desc, code=code, billed=billed, allowed=allowed, ded=ded, copay=copay, coins=coins, paid=paid,
                          owe=round(copay + ded + coins, 2), rem=rem))
    tot = {f: round(sum(x[f] for x in lines), 2) for f in ('billed', 'allowed', 'ded', 'copay', 'coins', 'paid', 'owe')}
    issued = last + timedelta(days=rng.randrange(18, 48))
    received = last + timedelta(days=rng.randrange(5, 16))
    used = [m for m in REMARKS if any(m in x['rem'] for x in lines)] + ['M7']
    for x in lines:
        if rng.random() < 0.5 and 'M7' not in x['rem']:
            x['rem'].append('M7')
    claim_no = b1.lookalike_id(rng, rng.choice(['9#9#9#9#9#9#9', 'E9#9#9#9#9#9', '99A9#9#9#9#9']))
    title = rng.choice(['Explanation of Benefits', 'EXPLANATION OF BENEFITS'])
    ded_met = round(hp['deductible'] - ded_left, 2)
    rows_p1 = 14
    pages = 2 if len(lines) > rows_p1 or rng.random() < 0.4 else 1
    return {
        'title': title, 'hp': hp, 'prov': prov, 'lines': lines, 'tot': tot, 'issued': _us(issued), 'received': _us(received),
        'claim_no': claim_no, 'acct': acct, 'remarks': [(m, REMARKS[m]) for m in used], 'pages': pages, 'rows_p1': rows_p1,
        'network': 'In-network' if rng.random() < 0.8 else 'Out-of-network', 'ded_met': ded_met, 'oop_met': round(min(hp['oop_max'], ded_met + tot['owe'] + rng.uniform(0, 300)), 2),
        'subscriber': p['name'] if rng.random() < 0.8 else None, 'check': f'{rng.randrange(100000000, 999999999)}' if tot['paid'] else None,
        'k': k, 'layout': rng.randrange(2),
        'key': {'member_name': p['name'], 'claim_number': claim_no, 'provider_name': prov['name'], 'statement_date': _us(issued),
                'you_owe': _m(tot['owe'])},
    }


# ---------------------------------------------------------------- towing and storage invoice (other)

def _veh_full(c, which):
    v = dict(c['insured_vehicle'] if which == 'insured' else c['claimant_vehicle'])
    owner = c['insured'] if which == 'insured' else c['claimant']
    return v, owner


def tow_invoice(c, rng, spec):
    which = spec.get('vehicle', 'insured')
    v, owner = _veh_full(c, which)
    loss = _d(c['loss_date'])
    sc = scene(c)
    hh = int(c['loss_time'][:2])
    after_hours = hh >= 18 or hh < 7 or loss.weekday() >= 5
    days = rng.randint(2, 6) if not (which == 'insured' and c['insured_vehicle']['total_loss']) else rng.randint(6, 21)
    released = loss + timedelta(days=days)
    released_to = (c['shop']['name'] if not (which == 'insured' and c['insured_vehicle']['total_loss'])
                   else rng.choice(['Salvage buyer per insurer release', f"{rng.choice(SURNAMES)} Auto Salvage Pool"]))
    miles = rng.randint(4, 23)
    lines = [('Hook-up / base tow' + (' (flatbed)' if rng.random() < 0.6 else ''), 1, round(rng.choice([125, 150, 175, 195, 225]) + 0.0, 2)),
             ('Loaded mileage', miles, round(rng.choice([4.0, 4.5, 5.0, 6.0]), 2))]
    if rng.random() < 0.45:
        lines.append(('Winching / recovery (per 1/2 hr)', rng.randint(1, 2), round(rng.choice([75.0, 95.0, 110.0]), 2)))
    if after_hours:
        lines.append(('After-hours / weekend surcharge', 1, round(rng.choice([50.0, 65.0, 75.0]), 2)))
    if rng.random() < 0.7:
        lines.append(('Scene cleanup - debris & absorbent', 1, round(rng.choice([35.0, 45.0, 60.0, 85.0]), 2)))
    if rng.random() < 0.3:
        lines.append(('Dollies / go-jaks', 1, round(rng.choice([45.0, 60.0]), 2)))
    rate = rng.choice([35.0, 40.0, 45.0, 55.0, 65.0])
    lines.append((f'Storage - {"outside" if rng.random() < 0.7 else "inside"} lot ({_us(loss)} - {_us(released)})', days, rate))
    lines.append(('Gate fee / release' + (' after hours' if rng.random() < 0.3 else ''), 1, round(rng.choice([50.0, 65.0, 75.0]), 2)))
    lines.append(('Administrative / lien processing fee', 1, round(rng.choice([35.0, 45.0, 50.0, 65.0]), 2)))
    lines = [{'desc': d, 'qty': q, 'rate': r_, 'amt': round(q * r_, 2)} for d, q, r_ in lines]
    sub = round(sum(x['amt'] for x in lines), 2)
    tax = round(sub * rng.choice([0.0, 0.0, 0.055, 0.06]), 2)
    total = round(sub + tax, 2)
    inv = f"{rng.choice(['T', 'INV-', ''])}{rng.randrange(10000, 99999)}"
    mins = int(c['loss_time'][:2]) * 60 + int(c['loss_time'][3:]) + rng.randrange(8, 45)
    t_disp = f'{(mins // 60) % 24:02d}:{mins % 60:02d}'
    title = rng.choice(['TOWING INVOICE', 'TOW & STORAGE INVOICE', 'INVOICE - TOWING & STORAGE'])
    return {
        'title': title, 'which': which, 'v': v, 'owner': owner, 'lines': lines, 'sub': sub, 'tax': tax, 'total': total, 'inv': inv,
        'date': _us(released), 'service_date': _us(loss), 'dispatched': t_disp, 'days': days, 'released_to': released_to, 'miles': miles,
        'call_no': f'{rng.randrange(100000, 999999)}', 'truck': f'{rng.randrange(1, 30):02d}', 'driver': f"{rng.choice(FIRST)} {rng.choice(SURNAMES)}",
        'requested_by': rng.choice(['Police rotation', 'Police rotation', 'Owner', 'Insurer roadside']) if sc['tow'] else 'Owner',
        'pickup': f"{c['location']['road']} at {c['location']['cross']}, {c['location']['town']}", 'keys_left': rng.choice(['Yes', 'Yes', 'No']),
        'odo': f"{int(v.get('mileage') or rng.randrange(18000, 140000)):,}", 'damage': rng.choice(['Front end', 'Rear end', 'Left side', 'Right side', 'Front & left side']),
        'drivable': 'No', 'paid': rng.random() < 0.25, 'lot_hours': rng.choice(['Mon-Fri 8-5, Sat 9-12', 'Mon-Fri 7:30-5:30', 'Mon-Sat 8-6']),
        'logo': rng.randrange(3), 'license': f"WM-TOW-{rng.randrange(1000, 9999)}", 'usdot': f'{rng.randrange(1000000, 3999999)}',
        'key': {'invoice_number': inv, 'vin': v['vin'], 'owner': owner['name'].upper(), 'invoice_date': _us(released), 'total': _m(total)},
    }


# ---------------------------------------------------------------- rental car closed invoice (other)

RENTAL_CLASSES = [('ICAR', 'Intermediate', 34, 46), ('SCAR', 'Standard', 38, 52), ('FCAR', 'Full Size', 42, 58), ('IFAR', 'Intermediate SUV', 46, 64),
                  ('CCAR', 'Compact', 30, 40)]


def rental_invoice(c, rng, spec):
    p = c['claimant']
    loss = _d(c['loss_date'])
    tl = timeline(c)
    out_d = wk(loss + timedelta(days=rng.randrange(1, 6)))
    in_d = wk(max(tl['supplement'], out_d + timedelta(days=5)) + timedelta(days=rng.randrange(2, 12)))
    days = (in_d - out_d).days
    code, cls, lo, hi = rng.choice(RENTAL_CLASSES)
    rate = rng.randrange(lo, hi) + 0.99
    auth_rate = rate if rng.random() < 0.7 else float(int(rate - rng.randrange(2, 6))) + 0.99
    auth_days = days if rng.random() < 0.6 else max(3, days - rng.randrange(1, 4))
    make, model, trims, body, engine, wmi, vds, (y0, y1), msrp = rng.choice(b1i.VEHICLES)
    ryear = min(y1, loss.year - rng.choice([0, 0, 1]))
    km_out = rng.randrange(8000, 42000)
    km_in = km_out + days * rng.randrange(14, 48)
    base = round(days * rate, 2)
    lines = [('Time & mileage', f'{days} day{"s" if days != 1 else ""} @ {rate:.2f}', base)]
    fees = [('Vehicle license recovery fee', f'{days} @ 1.45', round(days * 1.45, 2)), ('Energy recovery fee', f'{days} @ 0.89', round(days * 0.89, 2))]
    fuel = rng.random() < 0.3
    if fuel:
        gal = rng.randrange(3, 9)
        fees.append(('Fuel service charge', f'{gal} gal @ 6.49', round(gal * 6.49, 2)))
    sub = round(base + sum(x[2] for x in fees), 2)
    tax_rate = rng.choice([0.06, 0.065, 0.07, 0.0725])
    tax = round(sub * tax_rate, 2)
    total = round(sub + tax, 2)
    ins_share = round(min(total, auth_days * auth_rate * (1 + tax_rate)), 2)
    renter_share = round(total - ins_share, 2)
    ra = f"{rng.randrange(100, 999)}{rng.randrange(1000000, 9999999)}"
    title = rng.choice(['RENTAL AGREEMENT - CLOSED INVOICE', 'Rental Agreement / Invoice', 'CLOSED RENTAL INVOICE'])
    return {
        'title': title, 'ra': ra, 'out': _us(out_d), 'in': _us(in_d), 'out_t': f'{rng.randrange(8, 12)}:{rng.randrange(0, 60):02d} AM',
        'in_t': f'{rng.randrange(1, 5)}:{rng.randrange(0, 60):02d} PM', 'days': days, 'class': cls, 'code': code, 'rate': rate,
        'auth_rate': auth_rate, 'auth_days': auth_days, 'car': f'{ryear} {make} {model}', 'unit': f'{rng.randrange(100000, 999999)}',
        'plate': b1.lookalike_id(rng, 'AAA9#9#'), 'mi_out': km_out, 'mi_in': km_in, 'fuel_out': '8/8', 'fuel_in': rng.choice(['6/8', '5/8', '4/8']) if fuel else '8/8',
        'lines': lines, 'fees': fees, 'sub': sub, 'tax_rate': tax_rate, 'tax': tax, 'total': total, 'ins_share': ins_share, 'renter_share': renter_share,
        'auth': b1.lookalike_id(rng, 'AU9#9#9#'), 'dl': b1.lookalike_id(rng, rng.choice(['A999-999-99-999-9', 'A9999999', '99999999'])),
        'agent': f"{rng.choice(FIRST)} {rng.choice(SURNAMES)[0]}.", 'cdw': rng.random() < 0.75, 'layout': rng.randrange(2),
        'card': f"{rng.choice(['VISA', 'MC', 'AMEX'])} XXXX{rng.randrange(1000, 9999)}",
        'key': {'agreement_number': ra, 'renter': p['name'].upper(), 'claim_number': c['claim_number'], 'return_date': _us(in_d), 'total': _m(total)},
    }



# ---------------------------------------------------------------- the insured's homeowner declarations (other)

HO_ENDORSEMENTS = [('HO 04 90', 'Personal Property Replacement Cost'), ('HO 04 61', 'Scheduled Personal Property'),
                   ('HO 04 95', 'Water Back-Up and Sump Discharge or Overflow'), ('HO 04 20', 'Other Structures - Increased Limits'),
                   ('HO 04 16', 'Premises Alarm or Fire Protection System'), ('HO 04 11', 'Additional Limits of Liability - Increased Replacement Cost'),
                   ('HO 03 12', 'Windstorm or Hail Percentage Deductible'), ('HO 04 77', 'Ordinance or Law Increased Amount of Coverage'),
                   ('HO 24 82', 'Personal Injury'), ('HO 04 65', 'Coverage C Increased Special Limits of Liability')]


def home_dec_claim(c, rng, spec):
    ins = c['insured']
    loss = _d(c['loss_date'])
    same = rng.random() < 0.5
    carrier = c['insurer']['name'] if same else b1i.insurer(rng)
    start = loss - timedelta(days=rng.randrange(15, 330))
    end = start.replace(year=start.year + 1) if not (start.month == 2 and start.day == 29) else start.replace(year=start.year + 1, day=28)
    a = rng.randrange(165, 560) * 1000
    b = round(a * 0.10 / 100) * 100
    cc = round(a * rng.choice([0.5, 0.5, 0.6, 0.7]) / 100) * 100
    d = round(a * 0.20 / 100) * 100
    e = rng.choice([100000, 300000, 300000, 500000])
    f = rng.choice([1000, 2000, 5000])
    ded = rng.choice([500, 1000, 1000, 2500])
    wind = rng.choice(['1%', '2%', None])
    base = a * rng.uniform(0.0032, 0.0058)
    rows = [('A', 'Dwelling', a, round(base * 0.62, 2)), ('B', 'Other Structures', b, None), ('C', 'Personal Property', cc, round(base * 0.18, 2)),
            ('D', 'Loss of Use', d, None), ('E', 'Personal Liability - each occurrence', e, round(rng.uniform(18, 60), 2)),
            ('F', 'Medical Payments to Others - each person', f, round(rng.uniform(4, 15), 2))]
    ends = rng.sample(HO_ENDORSEMENTS, rng.randint(3, 6))
    if wind and not any('Windstorm' in x[1] for x in ends):
        ends.append(HO_ENDORSEMENTS[6])
    end_prem = [round(rng.uniform(8, 95), 2) for _ in ends]
    credits = rng.sample(['Protective devices', 'Claim-free', 'Paperless', 'Mature homeowner', 'Home buyer', 'Pay in full'], rng.randint(2, 4))
    if same:
        credits.insert(0, 'Multi-policy (auto)')
    sub = round(sum(x[3] or 0 for x in rows) + sum(end_prem), 2)
    disc = round(-sub * rng.uniform(0.05, 0.16), 2)
    fee = rng.choice([0.0, 5.0, 10.0])
    total = round(sub + disc + fee, 2)
    bank = cases._fmt(rng, cases.BANK_FORMS)
    pfx = ''.join(w[0] for w in carrier.split()[:2]).upper()
    pol = f"{pfx}H{rng.randrange(10, 99)}-{rng.randrange(1000000, 9999999)}"
    title = rng.choice(['HOMEOWNERS POLICY DECLARATIONS', 'Homeowners Policy Declarations', 'HOMEOWNER DECLARATIONS PAGE'])
    return {
        'title': title, 'carrier': carrier, 'same': same, 'pol': pol, 'start': _us(start), 'end': _us(end), 'issued': _us(start - timedelta(days=rng.randrange(20, 40))),
        'rows': rows, 'ded': ded, 'wind': wind, 'ends': list(zip(ends, end_prem)), 'credits': credits, 'sub': sub, 'disc': disc, 'fee': fee, 'total': total,
        'form': rng.choice([('HO 00 03', 'Special Form (HO-3)'), ('HO 00 03', 'Special Form (HO-3)'), ('HO 00 05', 'Comprehensive Form (HO-5)')]),
        'built': (built := rng.randrange(1952, 2019)), 'sqft': rng.randrange(1150, 3600), 'const': rng.choice(['Frame', 'Masonry Veneer', 'Brick', 'Frame']),
        'roof': rng.choice(['Asphalt shingle', 'Architectural shingle', 'Metal']), 'roof_yr': rng.randrange(max(built, 2006), start.year),
        'pc': rng.randrange(2, 7), 'family': rng.choice(['1 family', '1 family', '2 family']), 'occupancy': 'Owner occupied - primary residence',
        'hydrant': rng.choice(['Within 1,000 ft', 'Within 500 ft']), 'station': f'{rng.randrange(1, 6)} mi',
        'mortgagee': {'name': bank, 'address': cases.address(rng), 'loan': f'{rng.randrange(10 ** 9, 10 ** 10)}'},
        'agent': {'name': f'{rng.choice(SURNAMES)} Insurance Agency', 'phone': cases.phone(rng), 'code': f'{rng.randrange(100, 999)}-{rng.randrange(10000, 99999)}'},
        'pay': rng.choice(['Mortgagee billed (escrow)', 'Mortgagee billed (escrow)', 'Annual - insured billed']), 'logo': rng.randrange(3),
        'key': {'policy_number': pol, 'insured_name': ins['name'], 'property_address': cases.one_line(ins['address']), 'policy_start': _us(start),
                'total_premium': _m(total)},
    }



# ---------------------------------------------------------------- the hospital's itemised patient statement (hospital_bill)

def hospital_statement(c, rng, spec):
    """The same charges as the UB-04 for the emergency visit, as the hospital bills the patient. When a health plan was
    billed first, its payment and contractual adjustment are the EOB's figures."""
    u = ub04(c)
    p = c['claimant']
    h = c['hospital']
    bill = date(2000 + int(u['bill_date'][4:]), int(u['bill_date'][:2]), int(u['bill_date'][2:4]))
    lines = [{'date': f"{x['date'][:2]}/{x['date'][2:4]}/20{x['date'][4:]}", 'rev': x['rev'], 'desc': x['desc'], 'hcpcs': x['hcpcs'],
              'units': x['units'], 'charge': x['charge']} for x in u['lines']]
    total = u['total']
    acts = []
    if u['health']:
        e = eob(c, rng, {'provider': 0})
        pdate = datetime_from_us(e['issued']) + timedelta(days=rng.randrange(2, 9))
        acts.append((_us(bill), f"Claim billed to {e['hp']['name']}", None))
        if e['tot']['paid']:
            acts.append((_us(pdate), f"Payment - {e['hp']['name']}", -e['tot']['paid']))
        acts.append((_us(pdate), 'Contractual adjustment - in-network discount' if e['network'] == 'In-network' else 'Plan allowance adjustment',
                     -round(e['tot']['billed'] - e['tot']['allowed'], 2)))
        # the EOB groups by revenue code; anything it left out stays billed in full
        rest = round(total - e['tot']['billed'], 2)
        balance = round(e['tot']['owe'] + rest, 2)
        stmt = pdate + timedelta(days=rng.randrange(6, 20))
    else:
        payer = c['claimant_insurer']
        limit = rng.choice([1000.0, 2500.0, 5000.0, 10000.0])
        pdate = bill + timedelta(days=rng.randrange(20, 45))
        acts.append((_us(bill), f'Claim billed to {payer} - Medical Payments', None))
        paid = min(limit, total)
        acts.append((_us(pdate), f'Payment - {payer} (Med Pay limit reached)' if paid < total else f'Payment - {payer}', -paid))
        if rng.random() < 0.4 and paid < total:
            acts.append((_us(pdate + timedelta(days=3)), 'Self-pay discount applied', -round((total - paid) * 0.2, 2)))
        balance = round(total + sum(a for _, _, a in acts if a), 2)
        stmt = pdate + timedelta(days=rng.randrange(6, 20))
    due = stmt + timedelta(days=rng.choice([21, 25, 30]))
    title = rng.choice(['PATIENT ACCOUNT STATEMENT', 'STATEMENT', 'Itemized Patient Statement'])
    return {
        'title': title, 'lines': lines, 'total': total, 'acts': acts, 'balance': balance, 'stmt': _us(stmt), 'due': _us(due), 'acct': u['pcn'],
        'mrn': u['mrn'], 'visit': lines[0]['date'], 'notice': rng.randrange(1, 4), 'health': u['health'], 'layout': rng.randrange(2),
        'cs_phone': cases.phone(rng), 'portal': rng.random() < 0.6, 'fin_aid': rng.random() < 0.7,
        'key': {'patient_name': p['name'], 'account_number': u['pcn'], 'statement_date': _us(stmt), 'balance_due': _m(balance),
                'hospital_name': h['name']},
    }


def datetime_from_us(s):
    m, d, y = s.split('/')
    return date(int(y), int(m), int(d))



# ---------------------------------------------------------------- a clinic's statement of account (medical_bill)

def clinic_statement(c, rng, spec):
    """One month's statement from clinic k: the visits in that month (the same dates and charges the medical records and
    the demand letter quote), the balance carried from earlier months, and any payments."""
    k = max(1, spec.get('provider', 1))
    period = spec.get('period', 0)
    cl = c['clinics'][k - 1]
    kind, vs = visits(c, k)
    months = OrderedDict()
    for v in vs:
        months.setdefault(v['date'][:7], []).append(v)
    keys = list(months)
    m = min(period, len(keys) - 1)
    cur = months[keys[m]]
    r = _crng(c, 'clinic-statement', k)  # the account, and what was paid, are the same on every month's statement
    acct = f"{r.choice(['', 'P', 'A'])}{r.randrange(10000, 999999)}"
    lien = bool(c['attorney']) and r.random() < 0.6
    pay_rate = 0.0 if lien else r.choice([0.0, 0.45, 0.6])
    payer = c['claimant_insurer'] + ' (Med Pay)' if not lien else None
    prev_charges = round(sum(v['total'] for key in keys[:m] for v in months[key]), 2)
    prev_paid = round(prev_charges * pay_rate, 2) if m else 0.0
    charges = round(sum(v['total'] for v in cur), 2)
    y, mo = map(int, keys[m].split('-'))
    month_end = date(y + mo // 12, mo % 12 + 1, 1) - timedelta(days=1)
    stmt = month_end + timedelta(days=rng.randrange(2, 9))
    acts = []
    if m and prev_paid:
        acts.append((_us(date(y, mo, rng.randrange(3, 20))), f'Payment - {payer}', -prev_paid))
    rows = []
    detail = sum(len(v['lines']) for v in cur) <= 34
    for v in cur:
        if detail:
            for ln in v['lines']:
                rows.append({'date': _us(_d(v['date'])), 'code': ln['code'] + (('-' + ln['mod']) if ln['mod'] else ''), 'desc': ln['desc'],
                             'units': ln['units'], 'charge': ln['charge'], 'ins': 'Pending' if not lien else 'LOP'})
        else:
            rows.append({'date': _us(_d(v['date'])), 'code': ', '.join(ln['code'] for ln in v['lines']), 'desc': 'Office visit - treatment session' if kind in ('pt', 'rehab', 'chiro') else 'Office visit',
                         'units': sum(ln['units'] for ln in v['lines']), 'charge': v['total'], 'ins': 'Pending' if not lien else 'LOP'})
    balance = round(prev_charges + charges - prev_paid, 2)
    # aging buckets: current, 31-60, 61-90, over 90 days; payments go against the oldest charges first
    per = [round(sum(v['total'] for v in months[keys[j]]), 2) for j in range(m, -1, -1)]
    aging = per[:3] + [round(sum(per[3:]), 2)] + [0.0] * max(0, 3 - len(per))
    aging = aging[:4]
    left = prev_paid
    for j in range(3, -1, -1):
        take = min(left, aging[j])
        aging[j] = round(aging[j] - take, 2)
        left = round(left - take, 2)
    title = rng.choice(['STATEMENT OF ACCOUNT', 'Patient Statement', 'STATEMENT'])
    p = c['claimant']
    return {
        'title': title, 'kind': kind, 'rows': rows, 'detail': detail, 'charges': charges, 'prev_bal': round(prev_charges, 2) if m else 0.0,
        'acts': acts, 'balance': balance, 'acct': acct, 'stmt': _us(stmt), 'period': f'{_us(date(y, mo, 1))} - {_us(month_end)}',
        'lien': lien, 'payer': payer, 'aging': aging, 'first_visit': _us(_d(vs[0]['date'])), 'visits_to_date': sum(len(months[x]) for x in keys[:m + 1]),
        'layout': r.randrange(2), 'phone2': cases.phone(r), 'loss': _us(_d(c['loss_date'])),
        'key': {'patient_name': p['name'], 'account_number': acct, 'statement_date': _us(stmt), 'balance_due': _m(balance), 'provider_name': cl['name']},
    }


RECORDS = {'eob': eob, 'tow_invoice': tow_invoice, 'rental_invoice': rental_invoice, 'home_dec_claim': home_dec_claim,
           'hospital_statement': hospital_statement, 'clinic_statement': clinic_statement}
