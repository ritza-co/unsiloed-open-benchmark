"""Records for the closing documents of a loan file: the Loan Estimate and Closing Disclosure (with one cost model, so
the two disclose the same deal a little apart), the title commitment, the homeowner's declarations, the purchase
contract and the copy of a borrower's driver's licence.

Values that several documents share (the earnest money deposit, the seller credit, the tax rate, the base closing
costs) come from a generator seeded by the case alone, so they agree whichever document is rendered. Everything else
uses the document's own `rng`."""
import math
import random
from datetime import date, timedelta

import case as cases

SURNAMES, TOWNS, FIRST = cases.SURNAMES, cases.TOWNS, cases.FIRST + cases.MORE_FIRST


def _d(iso):
    return date.fromisoformat(iso)


def _add_bdays(d, n):
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def _sub_bdays(d, n):
    while n > 0:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def _money(v, decimals=2):
    s = f'${abs(v):,.{decimals}f}'
    return f'-{s}' if v < 0 else s


def _names(c):
    ps = [c['borrower']] + ([c['co_borrower']] if c['co_borrower'] else [])
    return ps


def _joint(ps, key='name'):
    return ' and '.join(p[key] for p in ps)


# ---------------------------------------------------------------- the deal, shared by every closing document

def deal(c):
    """Terms of the sale and the loan that every closing document repeats."""
    g = random.Random(f'deal-{c["seed"]}')
    price, amount = c['property']['price'], c['loan']['amount']
    earnest = float(g.choice([round(price * g.choice([0.01, 0.01, 0.02, 0.03]), -3), 2500, 5000, 10000]))
    seller_credit = float(g.choice([0, 0, 0, 2500, 3000, 5000, round(price * 0.02, -2)]))
    tax_rate = g.choice([0.0095, 0.0112, 0.0128, 0.0141, 0.0163, 0.0187])
    annual_tax = round(c['property']['price'] * tax_rate / 12) * 12.0
    hoa = 0.0
    if c['property']['type'] in ('Townhouse', 'Condominium'):
        hoa = float(g.choice([145, 185, 210, 260, 325, 390]))
    contract_date = _d(c['applied']) - timedelta(days=g.randint(3, 16))
    payoff = 0.0
    if g.random() < 0.7:
        payoff = round(price * g.uniform(0.2, 0.65), 2)
    return {
        'earnest': earnest, 'seller_credit': seller_credit, 'annual_tax': annual_tax, 'hoa': hoa,
        'contract_date': contract_date.isoformat(), 'payoff': payoff,
        'payoff_lender': f'{g.choice(SURNAMES)} Mortgage Servicing' if g.random() < 0.5 else f'{g.choice(TOWNS)} Savings Bank',
        'inspection_days': g.choice([7, 10, 10, 14]), 'appraisal_days': g.choice([14, 17, 21]),
        'financing_days': g.choice([21, 25, 30]), 'escrow_agent': c['title']['company'],
        'commission_listing': g.choice([0.025, 0.0275, 0.03]), 'commission_buyer': g.choice([0.025, 0.025, 0.0275, 0.03]),
        'home_warranty': float(g.choice([0, 0, 495, 550, 625])),
        'owner_policy_by': g.choice(['seller', 'seller', 'buyer']),
        'transfer_rate': g.choice([0.001, 0.002, 0.0025, 0.0034]),
        'county_office': f"{c['property']['county']} Recorder",
        'flood_co': f'{g.choice(SURNAMES)} Flood Services', 'tax_co': f'{g.choice(SURNAMES)} Tax Service',
        'pest_co': f'{g.choice(SURNAMES)} Pest Control', 'survey_co': f'{g.choice(SURNAMES)} Land Surveying',
        'inspect_co': f'{g.choice(SURNAMES)} Home Inspections',
        'mic': f'{g.randrange(10, 99)}-{g.randrange(1000000, 9999999)}',
    }


def _pmt(amount, rate, n):
    i = rate / 1200
    return amount * i / (1 - (1 + i) ** -n)


def _balance(amount, rate, n, k):
    i = rate / 1200
    p = _pmt(amount, rate, n)
    return amount * (1 + i) ** k - p * ((1 + i) ** k - 1) / i


def mortgage_insurance(c):
    """(monthly MI, months it is paid, upfront label, upfront amount)."""
    L, price, rate = c['loan']['amount'], c['property']['price'], c['loan']['rate']
    n = c['loan']['term_years'] * 12
    ltv = L / price
    product = c['loan']['product']
    if product == 'FHA':
        months = n if ltv > 0.9 else min(n, 132)
        return round(L * 0.0055 / 12, 2), months, 'FHA Upfront Mortgage Insurance Premium', round(L * 0.0175, 2)
    if product == 'VA':
        fee = 0.0215 if ltv > 0.95 else 0.015 if ltv > 0.9 else 0.0125
        return 0.0, 0, 'VA Funding Fee', round(L * fee, 2)
    if ltv <= 0.8:
        return 0.0, 0, None, 0.0
    pct = 0.0062 if ltv > 0.95 else 0.0044 if ltv > 0.9 else 0.0032 if ltv > 0.85 else 0.0022
    k = next(k for k in range(1, n + 1) if _balance(L, rate, n, k) <= 0.78 * price)
    return round(L * pct / 12, 2), k, None, 0.0


def _line(label, amount, payee='', when='at', by='borrower'):
    return {'label': label, 'amount': amount, 'payee': payee, 'when': when, 'by': by}


def closing_costs(c, rng, final):
    """Sections A-H of the cost tables. `final` makes the Closing Disclosure's version: cents, payees, small changes from
    the estimate, seller-paid lines and items paid before closing. Base amounts come from the case so that the estimate
    and the disclosure start from the same numbers."""
    g = random.Random(f'costs-{c["seed"]}')
    dl = deal(c)
    L, price, rate = c['loan']['amount'], c['property']['price'], c['loan']['rate']
    lender, title = c['lender']['name'], c['title']['company']
    drift = (lambda v, lo=0.0, hi=0.0: v * (1 + rng.uniform(lo, hi))) if final else (lambda v, lo=0.0, hi=0.0: v)
    r = (lambda v: round(v, 2)) if final else (lambda v: float(round(v)))
    secs = {k: [] for k in 'ABCEFGH'}
    points = g.choice([0, 0, 0.25, 0.5, 0.75, 1.0])
    lender_credit = float(g.choice([0, 0, 0, 500, 750, 1000]))
    secs['A'].append(_line(f'{points:g}% of Loan Amount (Points)' if points else '% of Loan Amount (Points)', r(L * points / 100), lender))
    if g.random() < 0.5:
        secs['A'].append(_line('Application Fee', float(g.choice([295, 395, 495])), lender))
    secs['A'].append(_line(g.choice(['Origination Fee', 'Processing Fee', 'Loan Origination Fee']), float(g.choice([995, 1195, 1295, 1495])), lender))
    secs['A'].append(_line('Underwriting Fee', float(g.choice([695, 795, 895, 995, 1095])), lender))
    secs['B'].append(_line('Appraisal Fee', float(c['appraiser']['fee']), c['appraiser']['firm'], 'before' if g.random() < 0.6 and final else 'at'))
    secs['B'].append(_line('Credit Report Fee', float(g.choice([38, 52.5, 64, 79.95])), c['bureau']['name'], 'before' if g.random() < 0.4 and final else 'at'))
    secs['B'].append(_line('Flood Determination Fee', float(g.choice([8, 12.5, 14, 16])), dl['flood_co']))
    if g.random() < 0.5:
        secs['B'].append(_line('Flood Monitoring Fee', float(g.choice([3, 4, 6])), dl['flood_co']))
    secs['B'].append(_line('Tax Monitoring Fee', float(g.choice([68, 75, 82, 95])), dl['tax_co']))
    if g.random() < 0.6:
        secs['B'].append(_line('Tax Status Research Fee', float(g.choice([45, 60, 75])), dl['tax_co']))
    mi, mi_months, up_label, up_amt = mortgage_insurance(c)
    if up_label:
        secs['B'].append(_line(up_label, r(up_amt), lender if c['loan']['product'] == 'FHA' else 'Dept. of Veterans Affairs'))
    if g.random() < 0.5:
        secs['C'].append(_line('Pest Inspection Fee', float(g.choice([95, 125, 150, 175])), dl['pest_co']))
    if g.random() < 0.6:
        secs['C'].append(_line('Survey Fee', r(drift(g.choice([350, 425, 495, 575, 650]), -0.02, 0.06)), dl['survey_co']))
    secs['C'].append(_line('Title – Closing Protection Letter', float(g.choice([25, 35, 50])), title))
    secs['C'].append(_line("Title – Lender's Title Insurance", r(drift(L * g.uniform(0.0018, 0.0032), -0.04, 0.04)), title))
    secs['C'].append(_line('Title – Settlement Agent Fee', r(drift(g.choice([450, 550, 650, 750, 895]), 0, 0.08)), title))
    secs['C'].append(_line('Title – Title Search', float(g.choice([175, 225, 275, 350])), title))
    if g.random() < 0.6:
        secs['C'].append(_line('Title – Endorsement Fees', float(g.choice([75, 100, 150, 225])), title))
    if final and rng.random() < 0.6:
        secs['C'].append(_line(rng.choice(['Title – Wire Transfer Fee', 'Title – Courier Fee', 'Title – E-Recording Fee']), float(rng.choice([25, 35, 45, 50])), title))
    # E: government fees
    rec = g.choice([125, 145, 168, 190, 212])
    if final:
        deed, mort = round(rec * 0.35 + rng.choice([0, 2, 4, 6]), 2), round(rec * 0.65 + rng.choice([0, 3, 6, 9]), 2)
        secs['E'].append(dict(_line('Recording Fees', deed + mort, dl['county_office']), deed=deed, mortgage=mort))
    else:
        secs['E'].append(dict(_line('Recording Fees and Other Taxes', float(rec), dl['county_office'])))
    transfer = round(price * dl['transfer_rate'], 2)
    if final:
        secs['E'].append(_line('Transfer Tax', transfer, dl['county_office'], by='seller'))
    else:
        secs['E'].append(_line('Transfer Taxes', 0.0))
    # F: prepaids
    closing = _d(c['loan']['closing'])
    per_day = round(L * rate / 100 / 365, 2)
    eom = (closing.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    days = (eom - closing).days + 1
    short = g.random() < 0.6
    if not final and short:  # the estimate assumes a mid-month closing
        days = 15
    ins = float(c['hazard']['premium'])
    secs['F'].append(dict(_line("Homeowner's Insurance Premium", r(ins), c['hazard']['insurer']), months=12))
    secs['F'].append(dict(_line('Mortgage Insurance Premium', 0.0), months=None))
    secs['F'].append(dict(_line('Prepaid Interest', r(per_day * days), lender), per_day=per_day, days=days, start=closing.isoformat(), end=(closing + timedelta(days=days - 1)).isoformat()))
    secs['F'].append(dict(_line('Property Taxes', 0.0), months=None))
    # G: initial escrow
    ins_m, tax_m = round(ins / 12, 2), round(dl['annual_tax'] / 12, 2)
    ins_n = g.choice([2, 3])
    tax_n = 2 + (closing.month + 3) % 9 if g.random() < 0.6 else g.choice([3, 4, 6])
    if final:
        tax_n = max(2, tax_n + rng.choice([-1, 0, 0, 1]))
    secs['G'].append(dict(_line("Homeowner's Insurance", r(ins_m * ins_n)), per=ins_m, n=ins_n))
    secs['G'].append(dict(_line('Mortgage Insurance', 0.0), per=mi if mi else None, n=None))
    secs['G'].append(dict(_line('Property Taxes', r(tax_m * tax_n)), per=tax_m, n=tax_n))
    if final:
        secs['G'].append(_line('Aggregate Adjustment', -round(rng.uniform(0.5, 1.6) * ins_m, 2)))
    # H: other
    owner = round(price * g.uniform(0.0035, 0.0055) - L * 0.0012, 2)
    if final:
        secs['H'].append(_line("Title – Owner's Title Insurance (optional)", round(drift(owner, -0.03, 0.03), 2), title, by='borrower' if dl['owner_policy_by'] == 'buyer' else 'seller'))
        if dl['hoa']:
            secs['H'].append(_line('HOA Capital Contribution', dl['hoa'] * 2, f"{c['property']['town']} Owners Association"))
            secs['H'].append(_line('HOA Transfer / Estoppel Fee', 250.0, f"{c['property']['town']} Owners Association", by='seller'))
        secs['H'].append(_line('Home Inspection Fee', float(g.choice([375, 425, 450, 495, 550])), dl['inspect_co'], 'before'))
        if dl['home_warranty']:
            secs['H'].append(_line('Home Warranty Fee', dl['home_warranty'], f'{g.choice(SURNAMES)} Home Warranty Co.', by='seller'))
        secs['H'].append(_line('Real Estate Commission', round(price * dl['commission_listing'], 2), c['agents']['listing']['firm'], by='seller'))
        secs['H'].append(_line('Real Estate Commission', round(price * dl['commission_buyer'], 2), c['agents']['buyer']['firm'], by='seller'))
    else:
        if dl['owner_policy_by'] == 'buyer':
            secs['H'].append(_line("Title – Owner's Title Insurance (optional)", r(owner), title))
        if dl['hoa']:
            secs['H'].append(_line('HOA Capital Contribution', dl['hoa'] * 2))
    if not final:  # the estimate rounds every line to whole dollars, and its totals add the rounded lines
        for lines in secs.values():
            for x in lines:
                x['amount'] = float(round(x['amount']))
    return secs, lender_credit, (mi, mi_months, up_label, up_amt)


def _total(lines, by='borrower', when=None):
    return round(sum(x['amount'] for x in lines if x['by'] == by and (when is None or x['when'] == when)), 2)


def _payments_schedule(c, mi, mi_months):
    """Projected payments columns: list of dicts (label, years, pi, mi, escrow, total)."""
    n = c['loan']['term_years'] * 12
    pi = round(_pmt(c['loan']['amount'], c['loan']['rate'], n), 2)
    if not mi or mi_months >= n:
        return [{'years': f"Years 1-{n // 12}", 'pi': pi, 'mi': mi}], pi
    y = math.ceil(mi_months / 12)
    return [{'years': f'Years 1-{y}', 'pi': pi, 'mi': mi}, {'years': f'Years {y + 1}-{n // 12}', 'pi': pi, 'mi': 0.0}], pi


def _apr(amount_financed, payments):
    lo, hi = 0.0, 0.03
    for _ in range(80):
        mid = (lo + hi) / 2
        pv = sum(p / (1 + mid) ** k for k, p in enumerate(payments, 1))
        lo, hi = (mid, hi) if pv > amount_financed else (lo, mid)
    return (lo + hi) / 2 * 1200


def _disclosure(c, rng, final):
    """Everything the Loan Estimate and the Closing Disclosure compute."""
    dl = deal(c)
    L, rate, price = c['loan']['amount'], c['loan']['rate'], c['property']['price']
    n = c['loan']['term_years'] * 12
    secs, lender_credit, (mi, mi_months, up_label, up_amt) = closing_costs(c, rng, final)
    cols, pi = _payments_schedule(c, mi, mi_months)
    ins_m, tax_m = round(c['hazard']['premium'] / 12, 2), round(dl['annual_tax'] / 12, 2)
    escrow = round(ins_m + tax_m, 2)
    for col in cols:
        col['escrow'] = escrow if final else float(round(escrow))
        col['total'] = round(col['pi'] + col['mi'] + col['escrow'], 2) if final else float(round(col['pi'] + round(col['mi']) + round(escrow)))
    tia = round(escrow + dl['hoa'], 2)
    # section totals: on the estimate every borrower line counts; on the disclosure only borrower-paid, at or before
    tot = {k: _total(secs[k]) for k in secs}
    D = round(tot['A'] + tot['B'] + tot['C'], 2)
    I = round(tot['E'] + tot['F'] + tot['G'] + tot['H'], 2)
    J = round(D + I - lender_credit, 2)
    before = round(sum(_total(secs[k], when='before') for k in secs), 2)
    seller_at = round(sum(_total(secs[k], by='seller') for k in secs), 2)
    down = round(price - L, 2)
    closing = _d(c['loan']['closing'])
    proration_days = (closing - date(closing.year, 1, 1)).days
    proration = round(dl['annual_tax'] * proration_days / 365, 2) if final else 0.0
    adjustments = -proration
    cash = round(J - before + down - dl['earnest'] - dl['seller_credit'] + adjustments, 2)
    # finance charge and APR
    pfc = tot['A'] + _total(secs['F'][2:3]) + up_amt + sum(x['amount'] for x in secs['C'] if 'Settlement' in x['label']) \
        + sum(x['amount'] for x in secs['B'] if x['label'] in ('Tax Monitoring Fee', 'Flood Monitoring Fee', 'Tax Status Research Fee'))
    amount_financed = round(L - pfc, 2)
    pays = [pi + (mi if k < mi_months else 0) for k in range(n)]
    apr = _apr(amount_financed, pays)
    total_interest = sum(pays) - sum(mi if k < mi_months else 0 for k in range(n)) - L
    tip = total_interest / L * 100
    five = round(60 * pi + mi * min(60, mi_months) + D)
    principal5 = round(L - _balance(L, rate, n, 60))
    total_payments = round(sum(pays) + D, 2)
    finance_charge = round(sum(pays) - amount_financed, 2)
    return {
        'secs': secs, 'tot': tot, 'D': D, 'I': I, 'J': J, 'lender_credit': lender_credit, 'before': before, 'seller_at': seller_at,
        'cols': cols, 'pi': pi, 'mi': mi, 'mi_months': mi_months, 'escrow': escrow, 'tia': tia, 'ins_m': ins_m, 'tax_m': tax_m,
        'down': down, 'deposit': dl['earnest'], 'seller_credit': dl['seller_credit'], 'adjustments': adjustments,
        'proration': proration, 'proration_from': date(closing.year, 1, 1).isoformat(), 'cash': cash,
        'apr': round(apr, 3), 'tip': round(tip, 3), 'five': five, 'principal5': principal5,
        'amount_financed': amount_financed, 'total_payments': total_payments, 'finance_charge': finance_charge,
        'annual_tax': dl['annual_tax'], 'hoa': dl['hoa'], 'deal': dl,
        'escrow_year1': round(escrow * 12, 2), 'nonescrow_year1': round(dl['hoa'] * 12, 2),
        'late_pct': 4 if c['loan']['product'] != 'VA' else 4, 'late_days': 15,
        'ltv': L / price,
    }


def loan_estimate(c, rng, spec):
    issued = _add_bdays(_d(c['applied']), rng.randint(0, 3))
    x = _disclosure(c, rng, final=False)
    locked = rng.random() < 0.55
    ps = _names(c)
    applicants = _joint(ps)
    x.update({
        'title': 'Loan Estimate', 'issued': issued.isoformat(), 'locked': locked,
        'lock_until': (issued + timedelta(days=rng.choice([30, 45, 60]))).isoformat(),
        'lock_time': rng.choice(['5:00 p.m. EDT', '5:00 p.m. CDT', '4:00 p.m. EST', '5:00 p.m. EST']),
        'expire': _add_bdays(issued, 10).isoformat(), 'applicants': applicants, 'ps': ps,
        'key': {'applicants': applicants, 'loan_id': c['loan']['number'], 'date_issued': issued.strftime('%m/%d/%Y'),
                'loan_amount': _money(c['loan']['amount'], 0), 'cash_to_close': _money(x['cash'], 0)},
    })
    return x


def closing_disclosure(c, rng, spec):
    closing = _d(c['loan']['closing'])
    issued = _sub_bdays(closing, rng.randint(3, 5))
    x = _disclosure(c, rng, final=True)
    le = _disclosure(c, random.Random(0), final=False)
    ps = _names(c)
    borrowers = _joint(ps)
    sellers = _joint(c['sellers'])
    disb = closing if closing.weekday() < 5 else _add_bdays(closing, 1)
    payoff = x['deal']['payoff']
    m_total = c['property']['price']
    n_lines = []
    n_lines.append(('Excess Deposit', None))
    n_lines.append(('Closing Costs Paid at Closing (J)', x['seller_at']))
    n_lines.append(('Existing Loan(s) Assumed or Taken Subject to', None))
    n_lines.append((f"Payoff of First Mortgage Loan to {x['deal']['payoff_lender']}" if payoff else 'Payoff of First Mortgage Loan', payoff or None))
    n_lines.append(('Payoff of Second Mortgage Loan', None))
    n_total = round(x['seller_at'] + payoff + x['seller_credit'] + x['proration'], 2)
    K = round(c['property']['price'] + x['J'] - x['before'], 2)
    Ltot = round(x['deposit'] + c['loan']['amount'] + x['seller_credit'] + x['proration'], 2)
    cs = {}
    for k, lines in x['secs'].items():
        cs[k] = [round(sum(v['amount'] for v in lines if v['by'] == by and v['when'] == when), 2)
                 for by, when in (('borrower', 'at'), ('borrower', 'before'), ('seller', 'at'), ('seller', 'before'))]
    cs['D'] = [round(cs['A'][i] + cs['B'][i] + cs['C'][i], 2) for i in range(4)]
    cs['I'] = [round(cs['E'][i] + cs['F'][i] + cs['G'][i] + cs['H'][i], 2) for i in range(4)]
    cs['DI'] = [round(cs['D'][i] + cs['I'][i], 2) for i in range(4)]
    la, ba = c['agents']['listing'], c['agents']['buyer']
    contacts = {'lender_email': c['lender']['officer_email'],
                'buyer_addr': cases.address(rng), 'listing_addr': cases.address(rng),
                'buyer_email': f"{ba['name'].split()[0][0].lower()}{ba['name'].split()[-1].lower()}@examplerealty.com",
                'listing_email': f"{la['name'].split()[0][0].lower()}{la['name'].split()[-1].lower()}@examplerealty.com",
                'buyer_phone': cases.phone(rng), 'listing_phone': cases.phone(rng),
                'buyer_firm_lic': f'WM-RB{rng.randrange(10000, 99999)}', 'listing_firm_lic': f'WM-RB{rng.randrange(10000, 99999)}',
                'title_lic': f'WM-TA{rng.randrange(10000, 99999)}', 'title_officer_lic': f'WM-EO{rng.randrange(10000, 99999)}',
                'title_email': f"{c['title']['officer'].split()[0][0].lower()}{c['title']['officer'].split()[-1].lower()}@exampletitle.com"}
    x.update({
        'title': 'Closing Disclosure', 'cs': cs, 'contacts': contacts, 'issued': issued.isoformat(), 'closing': closing.isoformat(), 'disbursement': disb.isoformat(),
        'borrowers': borrowers, 'sellers': sellers, 'ps': ps, 'le': le, 'K': K, 'L': Ltot, 'M': m_total, 'N': n_total,
        'n_lines': n_lines, 'to_seller': round(m_total - n_total, 2),
        'key': {'borrowers': borrowers, 'loan_id': c['loan']['number'], 'date_issued': issued.strftime('%m/%d/%Y'),
                'closing_date': closing.strftime('%m/%d/%Y'), 'loan_amount': _money(c['loan']['amount'], 0), 'cash_to_close': _money(x['cash'])},
    })
    assert abs(round(K - Ltot, 2) - x['cash']) < 0.02, (K, Ltot, x['cash'])
    return x


# ---------------------------------------------------------------- title commitment

PLAT_WORDS = ['Plat Book', 'Plat Cabinet', 'Map Book']
EASEMENTS = ['a utility easement {w} feet in width along the rear lot line', 'a drainage easement {w} feet in width along the {side} lot line',
             'an easement for electric transmission lines granted to {town} Light & Power Cooperative',
             'a sanitary sewer easement in favor of the City of {town}', 'an access and maintenance easement in favor of the adjoining owner to the {side}',
             'a telephone and telegraph line right-of-way granted to {town} Mutual Telephone Company']


def _book(rng):
    return f'Book {rng.randrange(180, 3900)}, Page {rng.randrange(1, 899)}'


def _instr(rng, year):
    return f'Instrument No. {year}-{rng.randrange(1000, 99999):05d}'


def title_commitment(c, rng, spec):
    applied = _d(c['applied'])
    eff = applied + timedelta(days=rng.randint(4, 15))
    dl = deal(c)
    ps = _names(c)
    buyers = _joint(ps)
    sellers = _joint(c['sellers'])
    town = c['property']['town']
    built = c['property']['built']
    plat_year = max(1905, built - rng.randint(0, 3))
    plat = f"{rng.choice(PLAT_WORDS)} {rng.randrange(2, 48)}, Page {rng.randrange(1, 220)}"
    acq_year = rng.randint(max(plat_year, 1985), applied.year - 1)
    sides = ['north', 'south', 'east', 'west']
    req = [
        'Payment of the full consideration to, or for the account of, the grantors or mortgagors.',
        'Payment of all premiums, fees and charges for the Policy or Policies to the Company.',
        f'Warranty Deed from {sellers}{", husband and wife" if len(c["sellers"]) == 2 and rng.random() < 0.5 else ""}, to {buyers}, conveying the Land, to be properly executed, acknowledged and recorded.',
        f'Mortgage from {buyers} to {c["lender"]["name"]}, securing the principal amount of {_money(c["loan"]["amount"])}, to be properly executed, acknowledged and recorded.',
    ]
    if dl['payoff']:
        req.append(f'Satisfaction and release of record of the Mortgage from {sellers} to {dl["payoff_lender"]}, dated {date(acq_year, rng.randint(1, 12), rng.randint(1, 28)).strftime("%B %d, %Y")}, recorded in {_book(rng)}, {c["property"]["county"]} records, securing the original principal amount of {_money(round(c["property"]["price"] * rng.uniform(0.5, 0.9), -3))}. A written payoff statement from the holder must be furnished to the Company prior to closing.')
    if rng.random() < 0.5:
        req.append(f'Release or satisfaction of the judgment in favor of {rng.choice(SURNAMES)} Supply Co. against {rng.choice(FIRST)} {c["sellers"][0]["last"]}, entered {date(applied.year - rng.randint(1, 6), rng.randint(1, 12), rng.randint(1, 28)).strftime("%B %d, %Y")}, Case No. {rng.randrange(10, 25)}-CV-{rng.randrange(1000, 9999)}, in the amount of {_money(rng.uniform(1800, 14000))}, or evidence satisfactory to the Company that the judgment debtor is not the same person as the record owner.')
    req.append('Owner\'s Affidavit as to Debts, Liens and Possession, on the Company\'s form, executed by the record owner(s) and delivered to the Company at closing.')
    req.append(f'Payment of all taxes, charges and assessments levied and assessed against the Land which are due and payable. Tax Parcel No. {c["property"]["parcel"]}. {applied.year - 1} taxes in the amount of {_money(dl["annual_tax"] * rng.uniform(0.93, 0.99))} are shown as PAID. {applied.year} taxes are a lien not yet due and payable.')
    if c['property']['type'] in ('Townhouse', 'Condominium'):
        req.append(f'Estoppel letter or paid assessment certificate from the {town} Owners Association showing all dues and assessments paid through the date of closing.')
    if rng.random() < 0.6:
        req.append('Survey of the Land, certified to the Company and the proposed insured lender, made by a registered land surveyor, sufficient for the Company to remove the standard survey exception from the Policy or Policies.')
    if rng.random() < 0.4 and len(c['sellers']) == 1:
        req.append(f'Evidence of the marital status of {c["sellers"][0]["name"]} at the time of acquisition and at present. If married, the spouse must join in the execution of the deed to release any homestead or marital rights.')
    if rng.random() < 0.5:
        req.append('Execution of the Company\'s Gap Indemnity and Name Affidavit by the proposed insureds named in Schedule A.')
    extra = [
        f'Termination statement for the fixture filing recorded as {_instr(rng, applied.year - rng.randint(2, 9))}, naming {c["sellers"][0]["name"]} as debtor and {rng.choice(SURNAMES)} Solar Finance LLC as secured party.',
        f'Payment in full of the special assessment levied by the City of {town} for {rng.choice(["street resurfacing", "sidewalk replacement", "storm sewer improvements", "water main extension"])} under Resolution No. {rng.randrange(10, 99)}-{rng.randrange(100, 999)}, with an unpaid balance of {_money(rng.uniform(600, 5200))} as of the Commitment Date.',
        'Proposed insured purchasers must complete and return the Company\'s Buyer Information Statement so that the Company may examine the names of the Proposed Insureds for judgments, liens and bankruptcies.',
        f'Release of the Notice of Lis Pendens recorded as {_instr(rng, applied.year - 1)}, in Case No. {rng.randrange(10, 25)}-CH-{rng.randrange(100, 999)}, or a certified copy of the order dismissing the action with prejudice.',
        f'Recording of an affidavit of continuous marriage, or of the death certificate of {rng.choice(FIRST)} {c["sellers"][0]["last"]}, a former joint owner, together with an affidavit of survivorship and evidence that no estate taxes are owed.',
        'Survey affidavit (no-change affidavit) executed by the record owner stating that no improvements, fences or easements have been added since the date of the last survey furnished to the Company.',
        'Receipt by the Company of a closing protection letter request from the Proposed Insured lender, and wiring instructions verified by telephone with the issuing office before any funds are disbursed.',
        f'Verification that the water and sewer charges owed to the City of {town} have been paid through the date of closing. A final meter reading should be ordered not less than five (5) business days before closing.',
    ]
    req += rng.sample(extra, rng.randint(0, 5))
    req.append('The Company reserves the right to make further requirements and/or exceptions upon review of the proposed documents or upon further examination of the title.')
    notes = []
    if rng.random() < 0.7:
        notes.append(f'NOTE FOR INFORMATION: The only conveyance affecting the Land recorded within the twenty-four (24) months before the Commitment Date is: none, other than the vesting deed shown in Schedule A, Item 4.' if rng.random() < 0.5 else
                     f'NOTE FOR INFORMATION: A search of the Public Records against the names of the Proposed Insureds disclosed no judgments, federal tax liens or bankruptcy filings as of the Commitment Date.')
    if rng.random() < 0.5:
        notes.append(f'NOTE: Effective with this Commitment, the closing and recording fees of {c["property"]["county"]} are charged per document. Electronic recording is available through the issuing office.')
    if rng.random() < 0.5:
        notes.append(f'NOTE: Funds for closing over {_money(rng.choice([10000, 25000, 50000]), 0)} must be received by wire transfer. The Company will not accept wiring instructions by e-mail alone.')
    std = [
        'Matters first recorded, created or disclosed after the Commitment Date and before every Requirement in Schedule B, Part I has been met.',
        'Rights of persons in possession of the Land, other than the record owner, that are not shown in the Public Records.',
        'Easements or claimed easements that are not shown in the Public Records.',
        'Boundary disputes, encroachments, overlaps, shortages in area and any other matter an accurate survey or inspection of the Land would reveal.',
        'Liens or rights to a lien for labor, services or materials, whether furnished before or after the Commitment Date, that the law imposes and the Public Records do not show.',
        f'Taxes and assessments for the year {applied.year} and subsequent years, which are not yet due and payable.',
    ]
    special = []
    for e in rng.sample(EASEMENTS, rng.randint(1, 4)):
        txt = e.format(w=rng.choice([5, 7.5, 10, 15, 20]), side=rng.choice(sides), town=rng.choice(TOWNS))
        special.append(f'Easement as shown on the recorded plat of {c["property"]["legal"].split(", ")[-1]}, recorded in {plat}, and as further granted by instrument recorded in {_book(rng)}: {txt}.')
    special.append(f'Building setback line(s) of {rng.choice([20, 25, 30, 35])} feet from the front lot line as shown on the recorded plat.')
    special.append(f'Covenants, conditions and restrictions set out in the Declaration recorded in {_book(rng)}. Any provision in it that would restrict sale, lease or occupancy on the basis of race, religion, sex, national origin, disability, familial status or any other class protected by law is unenforceable and is not excepted.')
    if c['property']['type'] in ('Townhouse', 'Condominium'):
        special.append(f'Terms, provisions, assessments and lien rights of the {town} Owners Association, as set out in the Declaration of {"Condominium" if c["property"]["type"] == "Condominium" else "Covenants"} recorded as {_instr(rng, rng.randint(1990, 2015))}, and all amendments thereto.')
    if rng.random() < 0.5:
        special.append(f'Reservation of all oil, gas and other minerals in, on and under the Land, together with rights incident thereto, as contained in deed recorded in {_book(rng)}. The Company makes no representation as to the present ownership of such interest.')
    if rng.random() < 0.4:
        special.append(f'Right-of-way for {rng.choice(["County Road", "State Route"])} {rng.randrange(2, 99)} over the {rng.choice(sides)} {rng.choice([17, 25, 33, 40])} feet of the Land.')
    if rng.random() < 0.4:
        special.append(f'Rights of tenants, as tenants only, under unrecorded leases, if any.')
    if rng.random() < 0.5:
        special.append(f'Any minerals or mineral rights leased, granted or retained by current or prior owners.')
    special.append(f'Any lien in favor of the City of {town} for unpaid water, sewer or refuse charges, not shown by the Public Records.')
    pres = f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}'
    sec = f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}'
    owner_amt, loan_amt = c['property']['price'], c['loan']['amount']
    vest_year = acq_year
    vest_instr = _instr(rng, vest_year)
    return {
        'title': 'COMMITMENT FOR TITLE INSURANCE', 'number': c['title']['file'], 'office_file': f"{c['title']['file']}-{rng.choice(['R', 'P', 'C'])}{rng.randrange(1, 9)}",
        'effective': eff.isoformat(), 'effective_time': rng.choice(['8:00 a.m.', '7:30 a.m.', '8:00 A.M.', '12:00 p.m.']),
        'revision': rng.choice(['', '', 'A', 'B']), 'revision_date': (eff + timedelta(days=rng.randint(3, 12))).isoformat(),
        'buyers': buyers, 'sellers': sellers, 'owner_amount': owner_amt, 'loan_amount': loan_amt,
        'vest_instr': vest_instr, 'vest_year': vest_year, 'plat': plat, 'plat_year': plat_year,
        'requirements': req, 'standard': std, 'special': special, 'president': pres, 'secretary': sec,
        'owner_premium': round(owner_amt * rng.uniform(0.0035, 0.005), 2), 'loan_premium': round(loan_amt * rng.uniform(0.0018, 0.0026), 2),
        'notes': notes, 'sch_font': rng.choice([10.4, 11.0, 11.8, 12.4]), 'privacy': rng.random() < 0.4,
        'logo': rng.randrange(3), 'big_conditions': rng.random() < 0.35, 'bii_same_page': rng.random() < 0.3,
        'state_of_inc': rng.choice(['Nebraska', 'Missouri', 'Minnesota', 'Texas', 'Florida']), 'countersign': rng.random() < 0.7,
        'key': {'commitment_no': c['title']['file'], 'vested': sellers, 'effective_date': f'{eff:%B} {eff.day}, {eff.year}',
                'loan_amount': _money(loan_amt), 'proposed_insured': buyers},
    }


# ---------------------------------------------------------------- homeowner's declarations

def homeowners_insurance(c, rng, spec):
    h = c['hazard']
    closing = _d(c['loan']['closing'])
    eff = closing
    exp = date(eff.year + 1, eff.month, eff.day if not (eff.month == 2 and eff.day == 29) else 28)
    issued = closing - timedelta(days=rng.randint(4, 20))
    A = float(h['dwelling'])
    B = round(A * 0.10, -2)
    C = round(A * rng.choice([0.5, 0.5, 0.6, 0.7]), -2)
    D = round(A * rng.choice([0.2, 0.2, 0.3]), -2)
    E = float(rng.choice([300000, 300000, 500000, 100000]))
    F = float(rng.choice([1000, 2000, 5000, 5000]))
    aop = float(rng.choice([1000, 1000, 1500, 2500, 5000]))
    wind = rng.choice([None, 1, 2, 2])
    ps = _names(c)
    total = float(h['premium'])
    endorsements = [('HE 490', 'Personal Property Replacement Cost Loss Settlement', round(rng.uniform(45, 140), 2)),
                    ('HE 495', 'Water Back-Up and Sump Discharge or Overflow', round(rng.uniform(40, 95), 2)),
                    ('HE 461', 'Scheduled Personal Property', round(rng.uniform(30, 90), 2)),
                    ('HE 420', 'Specified Additional Amount of Insurance for Coverage A', round(rng.uniform(35, 110), 2)),
                    ('HE 416', 'Premises Alarm or Fire Protection System', 0.0),
                    ('HE 477', 'Ordinance or Law Increased Amount of Coverage', round(rng.uniform(25, 80), 2)),
                    ('HE 448', 'Other Structures on the Residence Premises – Increased Limits', round(rng.uniform(20, 60), 2)),
                    ('HE 282', 'Personal Injury', round(rng.uniform(15, 35), 2))]
    chosen = rng.sample(endorsements, rng.randint(2, 6))
    discounts = rng.sample([('New Home Purchase Discount', 0.08), ('Protective Device Discount', 0.04), ('Multi-Policy Discount', 0.10),
                            ('Claim-Free Discount', 0.06), ('Paid-in-Full Discount', 0.03)], rng.randint(1, 3))
    endo_total = round(sum(e[2] for e in chosen), 2)
    disc_rate = sum(d[1] for d in discounts)
    fees = [('Policy Fee', float(rng.choice([25, 30, 35])))]
    if rng.random() < 0.5:
        fees.append(('State Fire Marshal Tax', round(total * 0.01, 2)))
    fee_total = round(sum(f[1] for f in fees), 2)
    base = round((total - fee_total - endo_total) / (1 - disc_rate), 2)
    disc = [(name, -round(base * pct, 2)) for name, pct in discounts]
    base = round(total - fee_total - endo_total - sum(d[1] for d in disc), 2)
    form = rng.choice(['HM 300', 'HM 300', 'HM 500']) if c['property']['type'] != 'Condominium' else 'HM 600'
    form_name = {'HM 300': 'Homeowners Policy – Special Form (HO-3)', 'HM 500': 'Homeowners Policy – Comprehensive Form (HO-5)', 'HM 600': 'Unit-Owners Policy (HO-6)'}[form]
    if form == 'HM 600':
        A = round(A * 0.25, -3)
        B = 0.0
    forms = [(form, '03 22', form_name), ('HA ' + str(rng.randrange(100, 160)), '05 11', 'Special Provisions – WM'),
             ('GN 001', '01 04', 'Notice of Privacy Practices'), ('HE 496', '04 91', 'No Section II – Liability Coverages for Home Day Care Business'),
             ('HE ' + str(rng.randrange(230, 290)), '10 16', 'Limited Fungi, Wet or Dry Rot, or Bacteria Coverage'),
             ('HE 481', '05 11', 'Actual Cash Value Loss Settlement – Windstorm or Hail Losses to Roof Surfacing')] + [(e[0], rng.choice(['05 11', '03 22', '10 00']), e[1]) for e in chosen]
    pages = rng.choice([1, 2, 2, 3])
    named = _joint(ps)
    return {
        'title': rng.choice(['HOMEOWNERS POLICY DECLARATIONS', 'HOMEOWNERS POLICY DECLARATIONS', 'Homeowners Declarations Page']),
        'issued': issued.isoformat(), 'effective': eff.isoformat(), 'expires': exp.isoformat(), 'named': named, 'ps': ps,
        'cov': [('A', 'Dwelling', A), ('B', 'Other Structures', B), ('C', 'Personal Property', C), ('D', 'Loss of Use', D),
                ('E', 'Personal Liability – each occurrence', E), ('F', 'Medical Payments to Others – each person', F)],
        'aop': aop, 'wind': wind, 'wind_amt': round(A * wind / 100, -1) if wind else None,
        'endorsements': chosen, 'discounts': disc, 'fees': fees, 'base': base, 'total': total, 'form': form, 'form_name': form_name,
        'forms': forms, 'pages': pages, 'construction': rng.choice(['Frame', 'Masonry Veneer', 'Brick', 'Frame']),
        'roof': rng.choice(['Architectural Shingle', 'Composition Shingle', 'Metal', 'Asphalt Shingle']),
        'roof_year': rng.randint(max(c['property']['built'], 2004), 2024), 'protection': rng.randint(2, 6),
        'hydrant': rng.choice(['Within 1,000 ft', 'Within 500 ft']), 'station': f'{rng.randint(1, 5)} miles',
        'territory': rng.randrange(10, 80), 'agent_code': f'{rng.randrange(100, 999)}-{rng.randrange(1000, 9999)}',
        'agent_addr': cases.address(rng), 'insurer_addr': cases.address(rng), 'naic': f'{rng.randrange(10000, 43999)}',
        'billing': 'Mortgagee Bill' if rng.random() < 0.8 else 'Insured Bill – Paid in Full', 'style': rng.randrange(2),
        'rep': f"{rng.choice(FIRST)} {h['agent'].split()[0]}",
        'key': {'policy_number': h['policy'], 'named_insured': named, 'mortgagee': c['lender']['name'],
                'premium': _money(total), 'effective_date': eff.strftime('%m/%d/%Y')},
    }


# ---------------------------------------------------------------- purchase agreement

def purchase_agreement(c, rng, spec):
    dl = deal(c)
    ps = _names(c)
    buyers = _joint(ps)
    sellers = _joint(c['sellers'])
    signed = _d(dl['contract_date'])
    accept = signed + timedelta(days=rng.randint(0, 2))
    closing = _d(c['loan']['closing'])
    addenda = []
    if rng.random() < 0.55:
        addenda.append('financing')
    if rng.random() < 0.5:
        addenda.append('disclosure')
    if c['property']['built'] < 1978:
        addenda.append('lead')
    assoc = rng.choice(['West Meridian Association of Real Estate Licensees', 'WM Residential Brokers Council', 'Meridian State Realty Forms Board'])
    form_no = f'Form {rng.choice(["RPA", "PSA", "RE"])}-{rng.randrange(10, 60)}'
    rev = f'Rev. {rng.randint(1, 12):02d}/{rng.randint(19, 24)}'
    return {
        'title': rng.choice(['RESIDENTIAL REAL ESTATE PURCHASE AGREEMENT', 'RESIDENTIAL PURCHASE CONTRACT', 'AGREEMENT OF SALE – RESIDENTIAL REAL ESTATE']),
        'buyers': buyers, 'sellers': sellers, 'ps': ps, 'signed': signed.isoformat(), 'accepted': accept.isoformat(),
        'closing': closing.isoformat(), 'possession': rng.choice(['at closing and funding', 'at closing and funding', 'three (3) days after closing']),
        'earnest': dl['earnest'], 'seller_credit': dl['seller_credit'], 'deal': dl, 'addenda': addenda, 'assoc': assoc, 'form_no': form_no, 'rev': rev,
        'offer_expires': (signed + timedelta(days=2)).isoformat(), 'font': rng.choice([11.4, 11.8, 12.2, 12.6, 13.2]),
        'personal': rng.sample(['range/oven', 'refrigerator', 'dishwasher', 'microwave', 'washer', 'dryer', 'window coverings', 'garage door openers and remotes', 'ceiling fans', 'water softener', 'storage shed'], rng.randint(3, 7)),
        'excluded': rng.choice(['None', "Seller's dining room chandelier", 'Garage freezer', 'Wall-mounted television in family room', 'None']),
        'appraisal_contingent': rng.random() < 0.8, 'sale_contingent': rng.random() < 0.15,
        'initials_b': [f"{q['first'][0]}{q['middle']}{q['last'][0]}" for q in ps],
        'initials_s': [f"{q['first'][0]}{q['middle']}{q['last'][0]}" for q in c['sellers']],
        'offer_time': rng.choice(['5:00 p.m.', '8:00 p.m.', '9:00 p.m.', '12:00 noon']), 'rate_cap': round(c['loan']['rate'] + rng.choice([0.25, 0.5, 0.75]), 3),
        'points_cap': rng.choice([1, 1.5, 2]), 'apply_days': rng.choice([3, 5, 5, 7]), 'title_days': rng.choice([10, 14, 15]),
        'objection_days': rng.choice([5, 7, 10]), 'walk_hours': rng.choice([24, 48, 72]), 'em_days': rng.choice([2, 3, 3]),
        'mediation': rng.random() < 0.6, 'warranty_by': 'Seller' if deal(c)['home_warranty'] else None,
        'disclosure_answers': [rng.random() < 0.12 for _ in range(34)], 'disclosure_unknown': [rng.random() < 0.08 for _ in range(34)],
        'roof_age': rng.randint(2, 22), 'water_heater_age': rng.randint(1, 14), 'hvac_age': rng.randint(1, 20),
        'buyer_notice_addr': c['borrower']['address'], 'seller_notice_addr': cases.address(rng),
        'key': {'buyers': buyers, 'sellers': sellers, 'price': _money(c['property']['price']), 'property': c['property']['street'],
                'date': signed.strftime('%m/%d/%Y')},
    }


# ---------------------------------------------------------------- photo ID

def photo_id(c, rng, spec):
    who = spec.get('who', 'borrower')
    p = c[who] or c['borrower']
    dob = _d(p['dob'])
    applied = _d(c['applied'])
    exp_year = applied.year + rng.randint(1, 7)
    exp = date(exp_year, dob.month, min(dob.day, 28))
    iss = date(exp_year - 8, rng.randint(1, 12), rng.randint(1, 28))
    if iss > applied:
        iss = applied - timedelta(days=rng.randint(60, 900))
    dl_no = f'{p["last"][0]}{rng.randrange(100, 999)}-{rng.randrange(1000, 9999)}-{rng.randrange(1000, 9999)}'
    marks = rng.choice(['none', 'copy', 'stamp', 'certified', 'copy'])
    return {
        'title': 'DRIVER LICENSE', 'p': p, 'dl': dl_no, 'dob': dob.isoformat(), 'exp': exp.isoformat(), 'iss': iss.isoformat(),
        'cls': rng.choice(['D', 'D', 'C']), 'sex': rng.choice(['F', 'M']), 'hgt': f"{rng.randint(5, 6)}-{rng.randint(0, 11):02d}",
        'wgt': rng.randint(118, 240), 'eyes': rng.choice(['BRO', 'BLU', 'GRN', 'HAZ']), 'hair': rng.choice(['BRO', 'BLK', 'BLN', 'GRY', 'RED']),
        'dd': f'{rng.randrange(10 ** 9, 10 ** 10)}{rng.choice("ABCDEFGH")}{rng.randrange(100, 999)}', 'donor': rng.random() < 0.4,
        'restr': rng.choice(['NONE', 'NONE', 'B', 'A']), 'end': 'NONE', 'marks': marks, 'veteran': rng.random() < 0.1,
        'rot': [round(rng.uniform(-1.4, 1.4), 2), round(rng.uniform(-1.4, 1.4), 2)], 'pos': [rng.randrange(60, 150), rng.randrange(70, 120), rng.randrange(60, 150)],
        'layout': rng.choice(['stack', 'stack', 'side']), 'officer': c['lender']['processor'], 'certified_on': (applied + timedelta(days=rng.randint(0, 6))).isoformat(),
        'lender': c['lender']['name'], 'tint': rng.choice(['#e9eef4', '#efece4', '#e8efe9']),
        'key': {'name': f"{p['first'].upper()} {p['middle'].upper()} {p['last'].upper()}", 'dl_number': dl_no,
                'dob': dob.strftime('%m/%d/%Y'), 'expires': exp.strftime('%m/%d/%Y')},
    }


RECORDS = {'loan_estimate': loan_estimate, 'closing_disclosure': closing_disclosure, 'title_commitment': title_commitment,
           'homeowners_insurance': homeowners_insurance, 'purchase_agreement': purchase_agreement, 'photo_id': photo_id}
