"""Records for the standard mortgage forms in a loan file: the 1003 application, the 1004 appraisal, the 1005 employment
verification, the 4506-C transcript request and the borrowers' 1040.

Pay figures that appear on more than one form (the VOE's past-year earnings, the 1040's wages, the application's monthly
income) come from pay_history(), which is seeded from the case rather than the document, so the forms agree."""
import random
from datetime import date, timedelta

import case as cases

SURNAMES, TOWNS, FIRST = cases.SURNAMES, cases.TOWNS, cases.FIRST + cases.MORE_FIRST
STREET_WORDS, STREET_TYPES = cases.STREET_WORDS, cases.STREET_TYPES


def _d(iso):
    return date.fromisoformat(iso)


def _r2(v):
    return round(float(v), 2)


def _spouse_joint(case, who):
    """The other borrower, if they share the surname (a married couple filing jointly)."""
    b, co = case['borrower'], case['co_borrower']
    if not co or b['last'] != co['last']:
        return None
    return co if who == 'borrower' else b


# ---------------------------------------------------------------- pay history shared across forms

def pay_profile(case, who, j):
    """Overtime and bonus shares for one job, fixed per case."""
    job = case[who]['jobs'][j]
    r = random.Random(f"{case['seed']}-{who}-{j}-profile")
    ot = r.choice([0, 0, 0.04, 0.07, 0.11]) if job['pay_basis'] == 'hourly' else 0
    bonus = r.choice([0, 0, 0, 0.03, 0.06, 0.09]) if job['pay_basis'] == 'salary' else r.choice([0, 0, 0, 0.02])
    return {'raise': r.uniform(0.02, 0.045), 'ot': ot, 'bonus': bonus,
            'hours': r.choice([40, 40, 40, 36, 32]) if job['pay_basis'] == 'hourly' else None}


def _year_fraction(start, end, year):
    lo, hi = max(start, date(year, 1, 1)), min(end, date(year, 12, 31))
    return max(0.0, ((hi - lo).days + 1) / 365) if hi >= lo else 0.0


def pay_history(case, who, j, year):
    """W-2 earnings from job j in a calendar year before the application: base, overtime, bonus, commission, total."""
    job = case[who]['jobs'][j]
    applied = _d(case['applied'])
    prof = pay_profile(case, who, j)
    r = random.Random(f"{case['seed']}-{who}-{j}-{year}")
    base_rate = job['annual'] / (1 + prof['raise']) ** max(0, applied.year - year)
    frac = _year_fraction(_d(job['hired']), date(year, 12, 31), year)
    base = round(base_rate * frac, 2)
    ot = round(base * prof['ot'] * r.uniform(0.6, 1.4), 2) if prof['ot'] else 0.0
    bonus = round(base * prof['bonus'] * r.uniform(0.7, 1.3), -1) if prof['bonus'] and frac > 0.5 else 0.0
    return {'base': base, 'overtime': ot, 'bonus': bonus, 'commission': 0.0, 'total': round(base + ot + bonus, 2)}


def pay_ytd(case, who, j, thru):
    """Year-to-date earnings through a pay date in the application year."""
    job = case[who]['jobs'][j]
    prof = pay_profile(case, who, j)
    r = random.Random(f"{case['seed']}-{who}-{j}-ytd")
    start = max(_d(job['hired']), date(thru.year, 1, 1))
    frac = max(0, (thru - start).days + 1) / 365
    base = round(job['annual'] * frac, 2)
    ot = round(base * prof['ot'] * r.uniform(0.6, 1.4), 2) if prof['ot'] else 0.0
    bonus = round(job['annual'] * prof['bonus'] * r.uniform(0.7, 1.3), -1) if prof['bonus'] and thru.month > 3 else 0.0
    return {'base': base, 'overtime': ot, 'bonus': bonus, 'commission': 0.0, 'total': round(base + ot + bonus, 2)}


def previous_job(case, who):
    """The job before the current main one, for anyone who has held it under two years at application, or whose
    tax-year wages need it. Fixed per case."""
    p = case[who]
    hired = _d(p['jobs'][0]['hired'])
    r = random.Random(f"{case['seed']}-{who}-previous")
    end = hired - timedelta(days=r.randrange(1, 45))
    j = cases.job(r, end)
    start = end - timedelta(days=r.randrange(600, 2900))
    j.update(hired=start.isoformat(), ended=end.isoformat(), annual=round(p['jobs'][0]['annual'] * r.uniform(0.78, 0.96), -2),
             reason=r.choice(['Accepted position with higher pay', 'Relocated', 'Position eliminated', 'Career advancement', 'Contract ended']))
    return j


def previous_pay(case, who, year):
    j = previous_job(case, who)
    return round(j['annual'] * _year_fraction(_d(j['hired']), _d(j['ended']), year), 2)


def wages_for_year(case, who, year):
    return round(sum(pay_history(case, who, k, year)['total'] for k in range(len(case[who]['jobs']))) + previous_pay(case, who, year), 2)


def _years_months(start, end):
    m = (end.year - start.year) * 12 + end.month - start.month - (1 if end.day < start.day else 0)
    return max(0, m // 12), max(0, m % 12)


# ---------------------------------------------------------------- 1003

CARD = ['{s} Card Services', '{t} Bank Card', 'Northgate Rewards Visa', '{s} Retail Card / {t}', 'Lumen Platinum Card', '{t} Federal CU Visa']
AUTO = ['{t} Auto Finance', '{s} Motor Credit', '{t} Federal Credit Union', 'Crestline Auto Lending']
STUDENT = ['Keystone Student Loan Servicing', '{s} Education Finance', 'Commonwell Student Servicing']
OTHER_LOAN = ['{s} Personal Loans', '{t} Furniture Credit', '{s} Home Improvement Finance']


def _name(rng, forms):
    s, s2 = rng.sample(SURNAMES, 2)
    return rng.choice(forms).format(s=s, s2=s2, t=rng.choice(TOWNS))


def _acct(rng, n=4):
    return 'XXXX' + ''.join(rng.choice('0123456789') for _ in range(n))


def _liabilities(rng, joint):
    out = []
    n = rng.choice([2, 3, 4, 5, 5, 6, 7, 8, 9, 10, 11])
    for k in range(n):
        kind = rng.choices(['Revolving', 'Installment-Auto', 'Installment-Student', 'Installment-Other', 'Open 30-Day'], [6, 2, 2, 1, 1])[0]
        if kind == 'Revolving':
            bal = round(rng.uniform(120, 9800), 2)
            pay = max(25, round(bal * rng.uniform(0.02, 0.035)))
            cred = _name(rng, CARD)
        elif kind == 'Installment-Auto':
            bal = round(rng.uniform(4200, 38000), 2)
            pay = round(rng.uniform(260, 690))
            cred = _name(rng, AUTO)
        elif kind == 'Installment-Student':
            bal = round(rng.uniform(6000, 64000), 2)
            pay = round(bal * rng.uniform(0.008, 0.012))
            cred = _name(rng, STUDENT)
        elif kind == 'Installment-Other':
            bal = round(rng.uniform(900, 7500), 2)
            pay = round(rng.uniform(45, 220))
            cred = _name(rng, OTHER_LOAN)
        else:
            bal = round(rng.uniform(80, 900), 2)
            pay = bal
            cred = _name(rng, ['{s} Charge Card', '{t} Travel Charge'])
        out.append({'type': kind.split('-')[0], 'creditor': cred, 'account': _acct(rng), 'balance': bal, 'payment': float(pay),
                    'paid_off': kind == 'Revolving' and bal < 900 and rng.random() < 0.4, 'months': rng.randint(8, 70) if kind.startswith('Inst') else None})
    return out


def _person_block(case, rng, who, applied):
    p = case[who]
    other = case['co_borrower'] if who == 'borrower' else case['borrower']
    joint = _spouse_joint(case, who)
    jobs = []
    for k, j in enumerate(p['jobs']):
        prof = pay_profile(case, who, k)
        base = round(j['annual'] / 12, 2)
        y, m = _years_months(_d(j['hired']), applied)
        ly = y + rng.randint(0, 9)
        jobs.append({**j, 'years': y, 'months': m, 'line_years': ly, 'line_months': rng.randrange(12) if ly > y else m,
                     'base': base, 'overtime': round(base * prof['ot'], 2), 'bonus': round(base * prof['bonus'], 2),
                     'commission': 0.0, 'military': 0.0, 'other': 0.0,
                     'total': round(base * (1 + prof['ot'] + prof['bonus']), 2), 'self_employed': False,
                     'employed_by_party': False})
    prev = None
    if (applied - _d(p['jobs'][0]['hired'])).days < 730 or rng.random() < 0.35:
        pj = previous_job(case, who)
        prev = {**pj, 'monthly': round(pj['annual'] / 12, 2)}
    rent = round(rng.uniform(950, 2600), -1)
    y, m = rng.randint(0, 9), rng.randrange(12)
    former = None
    if y < 2:
        former = {'address': cases.address(rng), 'years': rng.randint(1, 6), 'months': rng.randrange(12), 'housing': rng.choice(['Rent', 'Own'])}
    eth = rng.choice(['nh', 'nh', 'h', 'nw'])
    return {
        'who': who, 'p': p, 'jobs': jobs, 'prev': prev,
        'citizen': rng.choice(['US Citizen'] * 8 + ['Permanent Resident Alien']),
        'credit': 'joint' if other else 'individual', 'other_names': other['short'] if other else '',
        'marital': 'Married' if joint else rng.choice(['Unmarried', 'Unmarried', 'Married', 'Separated']),
        'dependents': rng.choice([0, 0, 0, 1, 2, 3]) if joint or rng.random() < 0.4 else 0,
        'years': y, 'months': m, 'rent': rent, 'former': former,
        'ethnicity': eth, 'hisp_sub': rng.choice(['Mexican', 'Puerto Rican', 'Cuban', '']),
        'race': rng.sample(['White', 'Black or African American', 'Asian', 'American Indian or Alaska Native'], 1) if eth != 'nw' else [],
        'race_none': eth == 'nw', 'sex': rng.choice(['Female', 'Male']) if eth != 'nw' else None,
        'military': case['loan']['product'] == 'VA',
        'military_kind': rng.choice(['active', 'retired', 'retired']) if case['loan']['product'] == 'VA' else None,
        'ownership_3y': False, 'other_income': [],
    }


def loan_application(case, rng, spec):
    applied = _d(case['applied'])
    b = _person_block(case, rng, 'borrower', applied)
    co = _person_block(case, rng, 'co_borrower', applied) if case['co_borrower'] else None
    if rng.random() < 0.2:
        b['other_income'] = [rng.choice([('Interest and Dividends', round(rng.uniform(25, 160), 2)), ('Child Support', round(rng.uniform(300, 900), 2)),
                                         ('Disability', round(rng.uniform(400, 1300), 2)), ('Royalty Payments', round(rng.uniform(60, 400), 2))])]
    owns = rng.random() < 0.3
    for x in (b, co):
        if x:
            x['housing'] = 'Own' if owns else 'Rent'
            x['ownership_3y'] = owns
    joint = case['co_borrower'] is not None
    assets = []
    for a in case['accounts']:
        assets.append({'type': a['kind'], 'bank': a['bank'], 'number': a['number'], 'value': a['balance']})
    if rng.random() < 0.6:
        assets.append({'type': 'Retirement', 'bank': _name(rng, ['{s} Retirement Plan Services', '{t} 401(k) Plan Trust', '{s} Annuity & Pension Co.']),
                       'number': _acct(rng, 6), 'value': round(rng.uniform(8000, 140000), 2)})
    if case.get('brokerage'):
        assets.append({'type': 'Stocks', 'bank': case['brokerage'], 'number': _acct(rng, 6), 'value': round(rng.uniform(4000, 60000), 2)})
    liabilities = _liabilities(rng, joint)
    reo = None
    if owns:
        a = case['borrower']['address']
        val = round(rng.uniform(160000, 420000), -3)
        bal = round(val * rng.uniform(0.35, 0.75), 2)
        reo = {'address': a, 'value': val, 'status': 'Pending Sale', 'occupancy': 'Primary Residence', 'expenses': round(rng.uniform(260, 640), 2),
               'creditor': _name(rng, ['{t} Home Mortgage', '{s} Mortgage Servicing', '{s} Savings & Loan']), 'account': _acct(rng, 6),
               'payment': round(bal * rng.uniform(0.0055, 0.0075), 2), 'balance': bal, 'type': rng.choice(['Conventional', 'FHA'])}
    other_liab = []
    if rng.random() < 0.15:
        other_liab.append(('Child Care', round(rng.uniform(350, 1200), 2)))
    loan, prop = case['loan'], case['property']
    gifts = []
    if case['gift']:
        g = case['gift']
        gifts.append({'type': 'Cash Gift', 'deposited': rng.random() < 0.5, 'source': 'Relative', 'value': g['amount']})
    borrower_name = case['borrower']['name']
    rows = 7
    hoa = round(rng.uniform(95, 380), 2) if prop['type'] != 'Detached' else 0.0
    return {
        'title': 'Uniform Residential Loan Application',
        'b': b, 'co': co, 'assets': assets, 'liabilities': liabilities, 'liab_rows': rows, 'liab_main': liabilities[:rows],
        'liab_more': liabilities[rows:], 'other_liab': other_liab, 'reo': reo, 'gifts': gifts,
        'units': 1, 'mixed_use': False, 'manufactured': False, 'hoa': hoa,
        'sign_date': applied.isoformat(), 'agency_case': f'{rng.randrange(100, 999)}-{rng.randrange(1000000, 9999999)}' if loan['product'] in ('FHA', 'VA') else '',
        'channel': rng.choice(['Face-to-Face Interview', 'Telephone Interview', 'Fax or Mail', 'Email or Internet']),
        'state_license': f'WM-{rng.randrange(10000, 99999)}', 'lo_phone': cases.phone(rng),
        'lo_license': f'WM-LO-{rng.randrange(10000, 99999)}',
        'key': {'borrower_name': borrower_name, 'borrower_ssn': case['borrower']['ssn'], 'loan_number': loan['number'],
                'loan_amount': f"{loan['amount']:,.2f}", 'property_street': prop['street'], 'lender_name': case['lender']['name']},
    }


# ---------------------------------------------------------------- 1004

DESIGNS = ['Ranch', 'Colonial', 'Cape Cod', 'Split Level', 'Contemporary', 'Bungalow', 'Traditional', '2 Story']


def _comp(rng, case, k, subject, value, eff):
    prop = case['property']
    gla = int(round(subject['gla'] * rng.uniform(0.84, 1.17), -1))
    age = max(1, subject['age'] + rng.randint(-14, 14))
    beds = max(2, subject['beds'] + rng.choice([-1, 0, 0, 0, 1]))
    baths = max(1.0, subject['baths'] + rng.choice([-0.5, 0, 0, 0, 0.5, 1]))
    garage = max(0, subject['garage'] + rng.choice([-1, 0, 0, 1]))
    cond = rng.choice(['C3', 'C3', 'C4', subject['condition']])
    site = int(round(subject['site'] * rng.uniform(0.75, 1.3), -1))
    ppsf = rng.choice([25, 30, 35, 40, 45, 50])
    adj = {
        'site': round((subject['site'] - site) * 1.5, -2) if abs(subject['site'] - site) > 1500 else 0,
        'age': round((age - subject['age']) * 250, -2) if abs(age - subject['age']) > 5 else 0,
        'condition': {('C3', 'C4'): 7500, ('C4', 'C3'): -7500}.get((subject['condition'], cond), 0),
        'baths': round((subject['baths'] - baths) * 5000),
        'gla': round((subject['gla'] - gla) * ppsf, -2) if abs(subject['gla'] - gla) > 100 else 0,
        'garage': (subject['garage'] - garage) * 5000,
        'porch': rng.choice([0, 0, 0, 2000, -2000, 3500]),
    }
    net = sum(adj.values())
    target = value * rng.uniform(0.975, 1.03)
    price = round(target - net, -3)
    gross = sum(abs(v) for v in adj.values())
    days = rng.randrange(20, 330)
    sold = eff - timedelta(days=days)
    contract = sold - timedelta(days=rng.randrange(18, 50))
    return {
        'street': f'{rng.randrange(100, 9999)} {rng.choice(STREET_WORDS)} {rng.choice(STREET_TYPES)}', 'town': prop['town'], 'zip': prop['zip'],
        'proximity': f"{rng.uniform(0.08, 1.4):.2f} miles {rng.choice(['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'])}",
        'price': price, 'ppsf': round(price / gla, 2), 'mls': f'MLS #{rng.randrange(1000000, 9999999)};DOM {rng.randrange(3, 120)}',
        'verify': rng.choice(['Deed/Doc #', 'MLS/Agent', 'Assessor/Deed']) + f' {rng.randrange(100000, 999999)}',
        'sale_type': 'ArmLth', 'financing': rng.choice(['Conv;0', 'FHA;0', 'VA;0', 'Cash;0', f"Conv;{rng.choice([1500, 3000, 4000])}"]),
        'date': f"s{sold.strftime('%m/%y')};c{contract.strftime('%m/%y')}", 'site': site, 'design': rng.choice(DESIGNS + [subject['design']] * 3),
        'age': age, 'cond': cond, 'rooms': beds + 3, 'beds': beds, 'baths': baths, 'gla': gla,
        'basement': rng.choice([subject['basement'], '0sf', f"{rng.randrange(6, 14)}00sf{rng.randrange(0, 9)}00sfwo"]),
        'garage': garage, 'porch': rng.choice(['Porch', 'Deck', 'Patio', 'Porch/Deck', 'Patio/Fence']), 'adj': adj, 'net': net,
        'net_pct': round(abs(net) / price * 100, 1), 'gross_pct': round(gross / price * 100, 1), 'adjusted': price + net,
    }


def _sketch(rng, rooms, subject, gla):
    """Floor plan for the sketch addendum. Each floor is a rectangle (dimensions in feet, areas summing to about the
    GLA); rooms are packed into rows inside it as fractions of the floor's width and depth."""
    up_idx = set()
    if subject['stories'] >= 1.5:
        up_idx = {k for k, x in enumerate(rooms) if 'Bedroom' in x[0]}
        baths = [k for k, x in enumerate(rooms) if x[0] == 'Bath']
        if len(baths) > 1:
            up_idx.add(baths[0])
    upstairs = [x for k, x in enumerate(rooms) if k in up_idx]
    down = [x for k, x in enumerate(rooms) if k not in up_idx]
    groups = [('First Floor', down)] + ([('Second Floor', upstairs)] if upstairs else [])
    share = [sum(w * h for _, w, h in g) for _, g in groups]
    floors = []
    for (label, g), s in zip(groups, share):
        area = gla * s / sum(share)
        width = round((area * rng.uniform(1.2, 1.7)) ** 0.5, 1)
        depth = round(area / width, 1)
        n_rows = 2 if len(g) <= 5 else 3
        rows = [g[k::n_rows] for k in range(n_rows)]
        rows = [x for x in rows if x]
        heights = [max(h for _, _, h in row) for row in rows]
        packed, y = [], 0.0
        for row, h in zip(rows, heights):
            tw, x = sum(w for _, w, _ in row), 0.0
            for name, w, _ in row:
                packed.append({'name': name, 'x': x, 'y': y / sum(heights), 'w': w / tw, 'h': h / sum(heights),
                               'dims': f'{w}\' x {h}\''})
                x += w / tw
            y += h
        floors.append({'label': label, 'w': width, 'd': depth, 'area': round(width * depth, 1), 'rooms': packed})
    return {'floors': floors, 'garage': subject['garage'], 'garage_dims': (round(11.5 * subject['garage'] + 1, 1), 22.0) if subject['garage'] else None}


def appraisal_report(case, rng, spec):
    prop, applied = case['property'], _d(case['applied'])
    eff = applied + timedelta(days=rng.randrange(8, 22))
    signed = eff + timedelta(days=rng.randrange(1, 6))
    value = prop['appraised']
    age = max(1, eff.year - prop['built'])
    eff_age = max(1, min(age, rng.choice([5, 8, 10, 12, 15, 20, 25])))
    baths = float(prop['baths'])
    subject = {'gla': prop['sqft'], 'age': age, 'beds': prop['beds'], 'baths': baths, 'garage': rng.choice([0, 1, 2, 2, 2, 3]),
               'condition': rng.choice(['C3', 'C3', 'C4']), 'site': rng.randrange(4200, 14500) if prop['type'] == 'Detached' else rng.randrange(1400, 3600),
               'design': rng.choice(DESIGNS), 'basement': rng.choice(['0sf', f"{rng.randrange(6, 14)}00sf{rng.randrange(0, 9)}00sfin"]),
               'stories': rng.choice([1, 1.5, 2, 2]) if prop['type'] == 'Detached' else 2}
    comps = [_comp(rng, case, k, subject, value, eff) for k in range(3)]
    lo, hi = min(c['price'] for c in comps), max(c['price'] for c in comps)
    land = round(value * rng.uniform(0.16, 0.26), -3)
    cpsf = rng.choice([128, 135, 142, 150, 158, 165])
    dwelling = round(subject['gla'] * cpsf, 0)
    garage_cost = subject['garage'] * 14500
    cost_new = dwelling + garage_cost
    phys = round(cost_new * eff_age / rng.choice([60, 65, 70]), 0)
    site_imp = rng.choice([8000, 10000, 12000, 15000])
    cost_value = round(cost_new - phys + site_imp + land, -3)
    addenda = sorted(rng.sample(['sketch', 'map', 'photos'], rng.randint(1, 3)), key=['sketch', 'map', 'photos'].index)
    yr = eff.strftime('%y')
    file_no = f'{yr}-{rng.randrange(1000, 9999)}{rng.choice(["", "A", "R"])}'
    apr = case['appraiser']
    pud = prop['type'] != 'Detached'
    b = case['borrower']['short'] + (f" and {case['co_borrower']['short']}" if case['co_borrower'] else '')
    rooms = []
    # rooms for the sketch: (name, w, h) in feet-ish units scaled later
    for k in range(prop['beds']):
        rooms.append(('Bedroom' if k else 'Primary Bedroom', rng.randint(10, 14), rng.randint(10, 13)))
    for k in range(int(round(baths))):
        rooms.append(('Bath', rng.randint(6, 9), rng.randint(5, 8)))
    rooms += [('Living', rng.randint(14, 20), rng.randint(13, 17)), ('Kitchen', rng.randint(11, 15), rng.randint(10, 13)),
              ('Dining', rng.randint(10, 13), rng.randint(10, 12))]
    sketch = _sketch(rng, rooms, subject, prop['sqft'])
    # location map: subject and comparables placed in a unit square, streets as grid lines
    pins = [{'label': 'SUBJECT', 'x': rng.uniform(0.35, 0.65), 'y': rng.uniform(0.35, 0.65)}]
    for k, cp in enumerate(comps):
        for _ in range(200):  # keep the labels apart
            x, y = rng.uniform(0.1, 0.85), rng.uniform(0.12, 0.9)
            if all(abs(x - q['x']) > 0.2 or abs(y - q['y']) > 0.12 for q in pins):
                break
        pins.append({'label': f'COMPARABLE {k + 1}', 'x': x, 'y': y, 'note': cp['proximity']})
    streets = {'h': sorted(rng.sample(range(8, 92, 7), 5)), 'v': sorted(rng.sample(range(6, 94, 8), 6)),
               'names_h': [f'{rng.choice(STREET_WORDS)} {rng.choice(STREET_TYPES)}' for _ in range(5)],
               'names_v': [f'{rng.choice(STREET_WORDS)} {rng.choice(STREET_TYPES)}' for _ in range(6)],
               'hwy': rng.choice(cases.ROADS).format(n=rng.randrange(2, 99)), 'hwy_at': rng.randrange(20, 80), 'creek': rng.random() < 0.5}
    supervisor = None
    if rng.random() < 0.3:
        supervisor = {'name': f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}', 'license': f'CG{rng.randrange(100000, 999999)}',
                      'exp': date(eff.year + rng.randint(1, 2), rng.randrange(1, 13), 28).isoformat(), 'inspected': rng.random() < 0.3}
    return {
        'title': 'Uniform Residential Appraisal Report', 'file_no': file_no, 'eff': eff.isoformat(), 'signed': signed.isoformat(),
        'value': value, 'subject': subject, 'comps': comps, 'borrower': b,
        'owner': ' & '.join(s['short'] for s in case['sellers']),
        'tax_year': eff.year - 1, 'taxes': round(prop['price'] * rng.uniform(0.011, 0.021), 2),
        'tract': f'{rng.randrange(1, 99):04d}.{rng.randrange(0, 99):02d}', 'map_ref': f'{rng.randrange(10, 99)}-{rng.choice("ABCDEFGH")}{rng.randrange(1, 9)}',
        'hoa': round(rng.uniform(95, 380)) if pud else 0, 'pud': pud,
        'neighborhood': f"{rng.choice(SURNAMES)} {rng.choice(['Heights', 'Addition', 'Park', 'Estates', 'Village', 'Meadows'])}",
        'location': rng.choice(['Suburban', 'Suburban', 'Urban', 'Rural']), 'built_up': rng.choice(['Over 75%', '25-75%', 'Over 75%']),
        'growth': rng.choice(['Stable', 'Stable', 'Rapid']), 'values': rng.choice(['Increasing', 'Stable', 'Stable']),
        'demand': rng.choice(['Shortage', 'In Balance', 'In Balance']), 'marketing': rng.choice(['Under 3 mths', '3-6 mths']),
        'price_lo': round(value * rng.uniform(0.45, 0.65), -3) // 1000, 'price_hi': round(value * rng.uniform(1.4, 2.1), -3) // 1000,
        'price_pred': round(value * rng.uniform(0.85, 1.05), -3) // 1000, 'age_lo': rng.randint(0, 10), 'age_hi': rng.randint(80, 125),
        'age_pred': rng.randint(18, 60),
        'land_use': (lambda one: [one, rng.choice([5, 5, 10]), rng.choice([5, 10]), 0])(rng.choice([70, 75, 80, 85])),
        'bounds': (rng.choice(STREET_WORDS) + ' ' + rng.choice(STREET_TYPES), rng.choice(STREET_WORDS) + ' ' + rng.choice(STREET_TYPES),
                   rng.choice(cases.ROADS).format(n=rng.randrange(2, 99)), rng.choice(STREET_WORDS) + ' Creek'),
        'dims': f'{rng.randrange(45, 95)} x {rng.randrange(100, 160)}' if not pud else 'Per plat', 'zoning': rng.choice(['R-1', 'R-2', 'RS-7', 'R-1A', 'PUD-R']),
        'flood_map': f'{rng.randrange(10000, 99999)}C{rng.randrange(100, 999)}{rng.choice("DEFG")}', 'flood_date': (eff - timedelta(days=rng.randrange(900, 4000))).isoformat(),
        'contract_date': (applied - timedelta(days=rng.randrange(4, 25))).isoformat(), 'concessions': rng.choice([0, 0, 0, 3000, 5000, 7500]),
        'exterior': rng.choice(['Vinyl/Avg', 'Brick/Avg', 'Wood/Avg', 'Fiber cement/Gd']), 'roof': rng.choice(['Comp shingle/Avg', 'Asphalt/Gd', 'Metal/Avg']),
        'foundation': rng.choice(['Full Basement', 'Partial Basement', 'Crawl Space', 'Concrete Slab']),
        'heat': rng.choice(['FWA', 'FWA', 'HWBB', 'Heat pump']), 'fuel': rng.choice(['Gas', 'Gas', 'Electric']),
        'fireplaces': rng.choice([0, 0, 1, 1, 2]), 'eff_age': eff_age, 'land': land, 'cpsf': cpsf, 'dwelling': dwelling, 'garage_cost': garage_cost,
        'cost_new': cost_new, 'phys': phys, 'site_imp': site_imp, 'cost_value': cost_value, 'rent': round(value * rng.uniform(0.0055, 0.0075), -1),
        'listings': (rng.randint(3, 19), round(value * 0.8, -3), round(value * 1.3, -3)),
        'sales12': (rng.randint(8, 48), round(value * 0.7, -3), round(value * 1.45, -3)),
        'range': (lo, hi), 'addenda': addenda, 'rooms': rooms,
        'apr_phone': cases.phone(rng), 'apr_email': f"{apr['name'].split()[0][0].lower()}{apr['name'].split()[-1].lower()}@exampleappraisal.com",
        'apr_exp': date(eff.year + rng.randint(1, 2), rng.randrange(1, 13), 28).isoformat(),
        'amc': rng.random() < 0.5, 'roads': rng.randint(5, 8), 'sketch': sketch, 'pins': pins, 'streets': streets,
        'supervisor': supervisor, 'lender_email': f"appraisals@{case['lender']['name'].split()[0].lower().strip('.,&')}lending.example",
        'key': {'borrower': b, 'property_street': prop['street'], 'file_no': file_no, 'value': f'{value:,.0f}',
                'effective_date': eff.strftime('%m/%d/%Y'), 'appraiser': apr['name']},
    }


# ---------------------------------------------------------------- 1005

def verification_of_employment(case, rng, spec):
    who, j = spec.get('who', 'borrower'), spec.get('job', 0)
    p = case[who]
    job = p['jobs'][j]
    applied = _d(case['applied'])
    sent = applied + timedelta(days=rng.randrange(1, 7))
    done = sent + timedelta(days=rng.randrange(2, 11))
    thru = done - timedelta(days=rng.randrange(3, 16))
    prof = pay_profile(case, who, j)
    years = [applied.year - 1, applied.year - 2]
    hist = [pay_history(case, who, j, y) for y in years]
    ytd = pay_ytd(case, who, j, thru)
    hourly = job['pay_basis'] == 'hourly'
    if hourly:
        base_amt, period = job['hourly_rate'], 'Hourly'
    else:
        period = rng.choice(['Annual', 'Annual', 'Monthly'])
        base_amt = job['annual'] if period == 'Annual' else round(job['annual'] / 12, 2)
    last_raise = date(applied.year if applied.month > 3 else applied.year - 1, rng.randrange(1, 4), rng.choice([1, 15]))
    long_remarks = rng.random() < 0.35
    if 'printout' in spec:  # the packet builder can force the attached payroll printout on (or off)
        long_remarks = bool(spec['printout'])
    remarks = rng.choice([
        'Employee is in good standing. No leave of absence in the past 24 months.',
        f"Full-time, {prof['hours'] or 40} hrs/wk. Overtime is available but not guaranteed." if hourly else 'Full-time salaried, exempt. Eligible for annual discretionary bonus.',
        'Employee took 3 weeks paid parental leave in ' + str(applied.year - 1) + '; returned to full schedule.',
        '', '',
    ])
    periods = []
    if long_remarks:
        n = {'weekly': 52, 'biweekly': 26, 'semimonthly': 24, 'monthly': 12}[job['frequency']]
        step = {'weekly': 7, 'biweekly': 14, 'semimonthly': 15, 'monthly': 30}[job['frequency']]
        per = job['annual'] / n
        d = thru
        for k in range(rng.randint(8, 14)):
            ot = round(per * prof['ot'] * rng.uniform(0.3, 1.8), 2) if prof['ot'] else 0.0
            periods.append({'date': d.isoformat(), 'base': round(per, 2), 'ot': ot, 'total': round(per + ot, 2)})
            d -= timedelta(days=step)
    fill = rng.choice(['courier', 'courier', 'hand'])
    present = 'Hourly' if hourly else 'Salaried'
    return {
        'title': 'Request for Verification of Employment', 'who': who, 'p': p, 'job': job, 'sent': sent.isoformat(), 'done': done.isoformat(),
        'thru': thru.isoformat(), 'years': years, 'hist': hist, 'ytd': ytd, 'prof': prof, 'base_amt': base_amt, 'period': period,
        'probability': rng.choice(['Excellent', 'Good', 'Very good', 'Permanent position', 'No reason to believe otherwise']),
        'ot_likely': bool(prof['ot']), 'bonus_likely': bool(prof['bonus']) and rng.random() < 0.6,
        'next_raise': rng.choice(['Unknown', f'{rng.randrange(1, 13):02d}/{applied.year + 1}', 'Annual review ' + str(applied.year + 1)]),
        'next_amt': rng.choice(['Unknown', 'N/A', 'Merit based', '2-4%']), 'last_raise': last_raise.isoformat(),
        'last_amt': f"{round(prof['raise'] * 100, 1)}%" if rng.random() < 0.5 else (f"${job['hourly_rate'] * prof['raise']:.2f}/hr" if hourly else f"${job['annual'] * prof['raise']:,.0f}/yr"),
        'remarks': remarks, 'long': long_remarks, 'periods': periods, 'fill': fill, 'badge': f'{rng.randrange(1000, 99999)}' if rng.random() < 0.6 else '',
        'present': present, 'lender_title': rng.choice(['Loan Processor', 'Processor', 'Loan Officer Assistant']),
        'key': {'applicant': p['name'], 'employer': job['employer'], 'position': job['title'], 'hired': _d(job['hired']).strftime('%m/%d/%Y'),
                'loan_number': case['loan']['number']},
    }


# ---------------------------------------------------------------- 4506-C

def tax_transcript_request(case, rng, spec):
    who = spec.get('who', 'borrower')
    p = case[who]
    spouse = _spouse_joint(case, who)
    applied = _d(case['applied'])
    signed = applied + timedelta(days=rng.randrange(0, 4))
    years = [applied.year - 1, applied.year - 2] + ([applied.year - 3] if rng.random() < 0.3 else [])
    ives = _name(rng, ['{s} Income Verification LLC', '{t} Transcript Services, Inc.', '{s} & {s2} Tax Data Services', 'Ledgerpoint Verification Co.'])
    return {
        'title': 'IVES Request for Transcript of Tax Return', 'p': p, 'spouse': spouse, 'years': years, 'signed': signed.isoformat(),
        'ives': ives, 'ives_addr': cases.address(rng), 'sor': f'SOR{rng.randrange(100000, 999999)}', 'unique': f'{rng.randrange(10 ** 9, 10 ** 10)}',
        'w2': rng.random() < 0.5, 'account': rng.random() < 0.2, 'prev_name': '', 'rev': rng.choice(['10-2022', '6-2022', '3-2023']),
        'key': {'name': f"{p['first']} {p['middle']} {p['last']}", 'ssn': p['ssn'], 'customer_file': case['loan']['number'],
                'signed': signed.strftime('%m/%d/%Y')},
    }


# ---------------------------------------------------------------- 1040

STD = {2021: (12550, 25100), 2022: (12950, 25900), 2023: (13850, 27700), 2024: (14600, 29200), 2025: (15750, 31500)}
BRACKETS = [(0.10, 11600), (0.12, 47150), (0.22, 100525), (0.24, 191950), (0.32, 243725), (0.35, 609350), (0.37, 10 ** 9)]


def _tax(income, mfj):
    tax, lo = 0.0, 0
    for rate, top in BRACKETS:
        top = top * 2 if mfj and top < 609350 else (731200 if mfj and top == 609350 else top)
        if income > lo:
            tax += (min(income, top) - lo) * rate
        lo = top
    return round(tax)


BUSINESSES = [('Bookkeeping services', '541219'), ('Wedding photography', '541920'), ('Handyman services', '236118'),
              ('Freelance graphic design', '541430'), ('Tutoring', '611000'), ('Dog grooming', '812910'), ('Consulting', '541611')]


def tax_return(case, rng, spec):
    year = int(spec['year'])
    b = case['borrower']
    sp = _spouse_joint(case, 'borrower')
    mfj = sp is not None
    wages = wages_for_year(case, 'borrower', year) + (wages_for_year(case, 'co_borrower', year) if mfj else 0)
    wages = round(wages)
    sched = rng.choices([[], ['B'], ['1'], ['1', 'C'], ['1', 'B'], ['1', 'B', 'C']], [3, 2, 2, 2, 1, 1])[0]
    # interest and dividends
    payers = []
    for a in case['accounts']:
        payers.append((a['bank'], round(rng.uniform(8, 60) if a['kind'] == 'Checking' else a['balance'] * rng.uniform(0.01, 0.045))))
    if 'B' in sched:
        payers.append((_name(rng, ['{t} Federal Savings', '{s} Treasury Direct Acct', '{t} Community Credit Union']), round(rng.uniform(400, 2200))))
    interest = sum(v for _, v in payers)
    divs = []
    if case.get('brokerage') and ('B' in sched or rng.random() < 0.4):
        divs = [(case['brokerage'], round(rng.uniform(300, 2600)))]
    if 'B' in sched and len(divs) == 0:
        divs = [(_name(rng, ['{s} Index Fund', '{s} Dividend Growth Fund']), round(rng.uniform(150, 1400)))]
    dividends = sum(v for _, v in divs)
    qual = round(dividends * rng.uniform(0.6, 0.9))
    # schedule C
    sc = None
    if 'C' in sched:
        biz, code = rng.choice(BUSINESSES)
        gross = round(rng.uniform(6000, 42000))
        exp = {'8 Advertising': round(gross * rng.uniform(0, 0.04)), '9 Car and truck expenses': round(gross * rng.uniform(0.02, 0.1)),
               '13 Depreciation': round(gross * rng.uniform(0, 0.06)), '15 Insurance (other than health)': round(rng.uniform(0, 900)),
               '18 Office expense': round(gross * rng.uniform(0.01, 0.05)), '22 Supplies': round(gross * rng.uniform(0.03, 0.12)),
               '24b Deductible meals': round(rng.uniform(0, 600)), '25 Utilities': round(rng.uniform(0, 1100)),
               '27a Other expenses': round(rng.uniform(0, 900))}
        total_exp = sum(exp.values())
        sc = {'business': biz, 'code': code, 'gross': gross, 'returns': round(gross * rng.uniform(0, 0.02)), 'exp': exp, 'total_exp': total_exp,
              'cogs': 0, 'ein': '', 'method': rng.choice(['Cash', 'Cash', 'Accrual']),
              'address': b['address'], 'name': rng.choice([f"{b['last']} {biz.split()[-1].title()}", '', f"{rng.choice(TOWNS)} {biz.split()[-1].title()} Co."])}
        sc['gross_income'] = sc['gross'] - sc['returns']
        sc['net'] = sc['gross_income'] - total_exp
        sc['home_office'] = round(rng.uniform(0, 1800)) if rng.random() < 0.4 else 0
        sc['net'] -= sc['home_office']
    se_tax = round(max(0, sc['net']) * 0.9235 * 0.153) if sc else 0
    s1 = None
    if '1' in sched:
        add = {}
        if sc:
            add['3'] = sc['net']
        if not sc or rng.random() < 0.3:
            add[rng.choice(['7', '8z'])] = round(rng.uniform(400, 6800))
        adj = {}
        if sc:
            adj['15'] = round(se_tax / 2)
        for line, lo, hi in [('11', 50, 300), ('13', 600, 4150), ('20', 1000, 7000), ('21', 300, 2500)]:
            if rng.random() < 0.35:
                adj[line] = round(rng.uniform(lo, hi))
        if not adj and not sc:
            adj['21'] = round(rng.uniform(300, 2500))
        s1 = {'add': add, 'adj': adj, 'total_add': sum(add.values()), 'total_adj': sum(adj.values()),
              'other_desc': rng.choice(['Jury duty pay', 'Prize winnings', 'Gambling winnings'])}
    total_income = wages + interest + dividends + (s1['total_add'] if s1 else 0)
    agi = total_income - (s1['total_adj'] if s1 else 0)
    std = STD.get(year, STD[2024])[1 if mfj else 0]
    taxable = max(0, agi - std)
    tax = _tax(taxable, mfj)
    deps = []
    if mfj:
        for k in range(rng.choice([0, 0, 1, 2, 2, 3])):
            deps.append({'name': f"{rng.choice(FIRST)} {b['last']}", 'ssn': f'9{rng.randrange(10, 99)}-{rng.randrange(10, 99)}-{rng.randrange(1000, 9999)}',
                         'rel': rng.choice(['Son', 'Daughter'])})
    ctc = min(tax, 2000 * len(deps))
    after = tax - ctc
    total_tax = after + se_tax
    withheld = round(tax * rng.uniform(0.9, 1.25) + (0 if tax else rng.uniform(100, 900)))
    est = round(se_tax * rng.uniform(0.5, 1.1), -2) if sc else 0
    payments = withheld + est
    diff = payments - total_tax
    prep = None
    if rng.random() < 0.55:
        prep = {'name': f"{rng.choice(FIRST)} {rng.choice(SURNAMES)}", 'firm': _name(rng, ['{s} Tax Service', '{t} Tax & Accounting', '{s} & {s2} CPAs']),
                'ptin': f'P0{rng.randrange(1000000, 9999999)}', 'ein': f'{rng.randrange(10, 99)}-{rng.randrange(1000000, 9999999)}',
                'addr': cases.address(rng), 'phone': cases.phone(rng)}
    filed = date(year + 1, rng.randrange(2, 5), rng.randrange(1, 28))
    return {
        'title': 'U.S. Individual Income Tax Return', 'year': year, 'b': b, 'sp': sp, 'mfj': mfj, 'status': 'Married filing jointly' if mfj else 'Single',
        'wages': wages, 'interest': interest, 'tax_exempt': round(rng.uniform(0, 120)) if rng.random() < 0.15 else 0, 'payers': payers,
        'divs': divs, 'dividends': dividends, 'qual': qual, 'sched': sched, 'sc': sc, 's1': s1, 'se_tax': se_tax,
        'total_income': total_income, 'agi': agi, 'std': std, 'taxable': taxable, 'tax': tax, 'deps': deps, 'ctc': ctc,
        'after': after, 'total_tax': total_tax, 'withheld': withheld, 'est': est, 'payments': payments,
        'refund': diff if diff > 0 else 0, 'owe': -diff if diff < 0 else 0, 'prep': prep, 'filed': filed.isoformat(),
        'routing': case['accounts'][0]['routing'], 'acct': case['accounts'][0]['number'],
        'occ': b['jobs'][0]['title'], 'sp_occ': sp['jobs'][0]['title'] if sp else '',
        'signed_by_hand': rng.random() < 0.6, 'pin': rng.random() < 0.3,
        'key': {'name': f"{b['first']} {b['middle']}", 'last': b['last'], 'ssn': b['ssn'], 'year': str(year), 'wages': f'{wages:,}', 'agi': f'{agi:,}'},
    }


RECORDS = {'loan_application': loan_application, 'appraisal_report': appraisal_report, 'verification_of_employment': verification_of_employment,
           'tax_transcript_request': tax_transcript_request, 'tax_return': tax_return}
