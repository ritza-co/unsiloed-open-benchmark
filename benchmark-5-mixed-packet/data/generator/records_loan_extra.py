"""Records for near-miss documents in a loan file: papers that are not any taxonomy type (they are filed as `other`) but
look like one. A Form 1099 looks like a W-2, a credit card statement like a bank statement, the title company's
settlement statement like the Closing Disclosure, and the borrower's current lease like the purchase contract.

Where a near-miss repeats figures from documents of its own type's look-alike, it takes them from the same histories:
the 1099-INT pays interest from one of the case's banks, the card statement's payment matches the card payment the
checking statement shows, the lease's landlord and rent match the rent payment, and the settlement statement is built
from the Closing Disclosure record."""
import random
from datetime import date, timedelta

import case as cases
import records_loan_closing as closing
import records_money as money

SURNAMES, TOWNS, FIRST = cases.SURNAMES, cases.TOWNS, cases.FIRST + cases.MORE_FIRST
ISO = date.fromisoformat


def _m(v):
    return round(v + 1e-9, 2)


def _money(v, sign='$'):
    s = f'{abs(v):,.2f}'
    return ('-' if v < 0 else '') + sign + s


def _person(c, who):
    p = c.get(who) if who in ('borrower', 'co_borrower') else None
    return p or c['borrower']


def _ein(rng):
    return f'{rng.choice(cases.b1f.EIN_PREFIXES)}-{rng.randrange(1000000, 9999999)}'


# ---------------------------------------------------------------- Form 1099-NEC / 1099-INT, copy B

NEC_PAYERS = ['{s} Event Services LLC', '{t} Lawn & Landscape', '{s} Design Studio', '{s} & {s2} Catering', '{t} Tutoring Center',
              '{s} Home Staging LLC', '{t} Photo & Video', '{s} Bookkeeping Services', '{t} Pet Sitting Co.', '{s} Handyman Services LLC',
              '{t} Music Academy', '{s} Courier Group']
NEC_WORK = ['event setup and staffing', 'weekend landscaping crew', 'freelance graphic design', 'catering assistant shifts', 'tutoring sessions',
            'home staging', 'event photography', 'contract bookkeeping', 'pet sitting', 'repair and installation jobs', 'music lessons', 'delivery routes']


def form_1099(c, rng, spec):
    variant = spec.get('variant', 'nec')
    who = spec.get('who', 'borrower')
    p = _person(c, who)
    year = int(spec.get('year', ISO(c['applied']).year - 1))
    a = p['address']
    rec = {'title': 'Nonemployee Compensation' if variant == 'nec' else 'Interest Income', 'variant': variant, 'year': year,
           'recipient': p['name'].upper(), 'recipient_tin': f"XXX-XX-{p['ssn'][-4:]}", 'recipient_street': a['street'].upper(),
           'recipient_city': f"{a['town']}, {a['state']} {a['zip']}".upper(), 'fatca': False, 'second_tin': False,
           'corrected': False, 'void': False}
    if variant == 'nec':
        s, s2 = rng.sample(SURNAMES, 2)
        k = rng.randrange(len(NEC_PAYERS))
        payer = NEC_PAYERS[k].format(s=s, s2=s2, t=rng.choice(TOWNS))
        pa = cases.address(rng)
        amount = _m(rng.choice([rng.uniform(1200, 6000), rng.uniform(4000, 14000), rng.uniform(9000, 26000)]))
        if rng.random() < 0.3:
            amount = float(round(amount, -1))
        withheld = _m(amount * 0.24) if rng.random() < 0.08 else 0.0
        state_tax = _m(amount * rng.uniform(0.03, 0.05)) if rng.random() < 0.25 else 0.0
        rec.update({'payer': payer, 'payer_street': pa['street'], 'payer_city': f"{pa['town']}, {pa['state']} {pa['zip']}",
                    'payer_phone': cases.phone(rng), 'payer_tin': _ein(rng), 'amount': amount, 'withheld': withheld,
                    'state_tax': state_tax, 'state_no': f"WM-{rng.randrange(1000000, 9999999)}", 'state_income': amount,
                    'account': f"{rng.choice(['V', 'C', 'P'])}{rng.randrange(1000, 99999)}" if rng.random() < 0.6 else '',
                    'work': NEC_WORK[k], 'direct_sales': False})
        key = {'recipient': rec['recipient'], 'payer': payer.upper(), 'nonemployee_comp': _money(amount, ''), 'tax_year': str(year)}
    else:
        accts = c['accounts']
        ai = next((i for i, x in enumerate(accts) if x['kind'] == 'Savings'), 0)
        if 'account' in spec:
            ai = spec['account']
        acct = accts[ai]
        apy = money._acct_profile(c, ai)['apy']
        if acct['kind'] == 'Checking':
            apy = max(apy, rng.choice([0.05, 0.10, 0.15]))
        amount = _m(max(acct['balance'] * rng.uniform(0.6, 0.95) * apy / 100, rng.uniform(10.2, 18.9)))
        ba = acct['bank_address']
        rec.update({'payer': acct['bank'], 'payer_street': ba['street'], 'payer_city': f"{ba['town']}, {ba['state']} {ba['zip']}",
                    'payer_phone': f'1-800-555-{rng.randrange(1000, 9999)}', 'payer_tin': _ein(rng), 'amount': amount, 'withheld': 0.0,
                    'rtn': acct['routing'] if rng.random() < 0.5 else '', 'account': acct['number'], 'acct_kind': acct['kind'],
                    'penalty': 0.0, 'state_tax': 0.0, 'state_no': ''})
        names = [c['borrower']['name'].upper()]
        if acct['holder'] == 'joint' and c['co_borrower'] and who == 'borrower':
            names.append(c['co_borrower']['name'].upper())
        rec['recipient_2'] = names[1] if len(names) > 1 else ''
        key = {'recipient': rec['recipient'], 'payer': acct['bank'].upper(), 'interest_income': _money(amount, ''),
               'account_number': acct['number'], 'tax_year': str(year)}
    rec['key'] = key
    rec['dx'], rec['dy'] = rng.randint(-3, 5), rng.randint(-2, 3)
    rec['batch'] = f"{rng.randrange(100000, 999999)}-{rng.randrange(10, 99)}"
    return rec


# ---------------------------------------------------------------- credit card statement

CARD_PRODUCTS = ['Cash Rewards Card', 'Platinum Card', 'Everyday Rewards Card', 'Travel Miles Card', 'Classic Card', 'Preferred Rewards Card']


CARD_MESSAGES = [
    'Your card now works with mobile wallets. Add it in the app and pay in stores with your phone; your rewards and protections stay the same.',
    'We will never ask for your full card number, PIN or security code by phone, text or email. If you get a request like that, do not reply. Call the number on the back of your card.',
    'Planning a trip? You no longer need to tell us before you travel. We watch for unusual activity and will text you if a purchase looks out of place.',
    'Get alerts when a payment is due, when a large purchase posts or when your balance passes an amount you choose. Turn alerts on in the app or online.',
    'Paperless statements are ready on the first business day after your closing date. Switch at any time online, and your past statements stay available for seven years.',
]


def _card_issuer(c):
    """The card company whose autopay the checking statements show, as the issuer prints its own name."""
    co = money._acct_profile(c, 0)['card_co']  # e.g. 'HOLLIS CARD SVCS'
    return co.replace(' CARD SVCS', '').title() + ' Card Services'


def _payoff_months(bal, apr, floor=35.0, pct=0.01):
    """Months and total paid when paying only the minimum (1% of balance plus interest, at least the floor)."""
    i = apr / 100 / 12
    n, total = 0, 0.0
    while bal > 0.005 and n < 1200:
        interest = bal * i
        pay = min(bal + interest, max(floor, bal * pct + interest))
        bal = bal + interest - pay
        total += pay
        n += 1
    return n, total


def _card_payments(c, k):
    prof = money._acct_profile(c, 0)
    chk = money.account_month(c, 0, k)[2]
    pays = [t for t in chk if prof['card_co'] in t['desc']]
    return pays, _m(sum(-t['amt'] for t in pays))


BIG_BUYS = [('SKYWAY AIRLINES {n}', 180, 1400), ('LAKESIDE FURNITURE {t}', 300, 2600), ('BRIGHTVIEW ELECTRONICS #{n}', 120, 1900),
            ('HARBOR INN & SUITES {t}', 140, 900), ('{t} TIRE & AUTO CENTER', 160, 1100), ('HOMEWORKS HARDWARE {t}', 90, 800),
            ('{t} VETERINARY CLINIC', 85, 950), ('COASTLINE CRUISE LINES', 400, 2400), ('{t} DENTAL ASSOCIATES', 95, 1200)]


def credit_card_statement(c, rng, spec):
    k = spec.get('month', 0)
    start, end = money._month_bounds(c, k)
    prof = money._acct_profile(c, 0)
    p = c['borrower']
    issuer = _card_issuer(c)
    g = random.Random(f"card-{c['seed']}")  # facts about the card that stay the same month to month
    product = g.choice(CARD_PRODUCTS)
    biggest = max(_card_payments(c, m)[1] for m in range(4))
    limit = float(max(g.choice([3000, 5000, 7500, 9000, 12000, 15000, 18500, 22000]), -(-biggest * 2.2 // 500) * 500))
    apr = g.choice([19.99, 21.24, 22.99, 24.49, 26.99, 28.24])
    cash_apr = round(apr + g.choice([3, 4, 5]) + 0.25, 2)
    last4 = prof['card_last4'] if g.random() < 0.0 else f'{g.randrange(1000, 9999)}'
    number = f'XXXX XXXX XXXX {last4}'
    # payments: what the checking account sent the card company this month
    pays, pay_total = _card_payments(c, k)
    if not pays:
        pay_total = _m(rng.uniform(150, 900))
        pays = [{'date': start + timedelta(days=rng.randrange(3, 20)), 'amt': -pay_total}]
    revolving = rng.random() < 0.45
    prev = _m(pay_total * (rng.uniform(1.15, 2.4) if revolving else 1.0))
    prev = min(prev, limit * 0.9)
    pay_total = min(pay_total, prev)
    if len(pays) == 1:
        pays[0] = {**pays[0], 'amt': -pay_total}
    # purchases
    target = max(180.0, pay_total * rng.uniform(0.7, 1.3))
    target = min(target, limit * 0.6, max(60.0, limit * 0.92 - (prev - pay_total)))
    days = (end - start).days + 1
    lo_hi = {'grocery': (18, 185), 'fuel': (22, 74), 'food': (6, 68), 'retail': (8, 160), 'pharmacy': (6, 60), 'online': (5, 120)}
    tx = []
    for _ in range(rng.randint(6, 18)):
        cat = rng.choices(list(money.MERCHANTS), [30, 14, 26, 16, 5, 9])[0]
        nm = rng.choice(money.MERCHANTS[cat]).format(n=rng.randrange(100, 9999), t=rng.choice(TOWNS).upper()[:10])
        tx.append({'desc': nm, 'cat': cat, 'amt': _m(rng.uniform(*lo_hi[cat]))})
    while sum(t['amt'] for t in tx) < target and len(tx) < 36:
        if target - sum(t['amt'] for t in tx) > 400 and rng.random() < 0.5:
            nm, lo, hi = rng.choice(BIG_BUYS)
            tx.append({'desc': nm.format(n=rng.randrange(100, 9999), t=rng.choice(TOWNS).upper()[:10]), 'cat': 'big', 'amt': _m(rng.uniform(lo, hi))})
        else:
            cat = rng.choices(list(money.MERCHANTS), [30, 14, 26, 16, 5, 9])[0]
            nm = rng.choice(money.MERCHANTS[cat]).format(n=rng.randrange(100, 9999), t=rng.choice(TOWNS).upper()[:10])
            tx.append({'desc': nm, 'cat': cat, 'amt': _m(rng.uniform(*lo_hi[cat]))})
    for t in tx:
        t['date'] = start + timedelta(days=rng.randrange(days))
        t['where'] = 'WM' if t['cat'] != 'online' else 'WWW.EXAMPLE'
    refunds = []
    if rng.random() < 0.3:
        r0 = rng.choice(tx)
        refunds.append({'date': r0['date'] + timedelta(days=rng.randrange(1, 6)), 'desc': r0['desc'] + ' RETURN', 'amt': -_m(r0['amt'] * rng.choice([1, 0.5]))})
    refunds = [r for r in refunds if r['date'] <= end]
    purchases = _m(sum(t['amt'] for t in tx))
    credits = _m(-sum(r['amt'] for r in refunds))
    # interest: charged when last month's balance was not paid in full
    carried = _m(prev - pay_total)
    adb = _m(carried + purchases * 0.45) if carried > 0 else 0.0
    interest = _m(adb * apr / 100 / 365 * days) if carried > 0 else 0.0
    fees = 0.0
    new_bal = _m(prev - pay_total - credits + purchases + fees + interest)
    minimum = new_bal if new_bal <= 35 else _m(max(35.0, round(new_bal * 0.01 + interest + fees)))
    due = end + timedelta(days=25)
    months_min, total_min = _payoff_months(new_bal, apr)
    pay3 = 0.0
    total3 = 0.0
    if new_bal > 0:
        i = apr / 1200
        pay3 = _m(new_bal * i / (1 - (1 + i) ** -36))
        total3 = _m(pay3 * 36)
    rows = [{'date': t['date'], 'post': min(end, t['date'] + timedelta(days=rng.choice([0, 1, 1, 2]))), 'desc': f"{t['desc']} {t['where']}", 'amt': t['amt'],
             'ref': f'{rng.randrange(10 ** 9, 10 ** 10)}'} for t in tx]
    rows.sort(key=lambda r: r['post'])
    pay_rows = [{'date': t['date'], 'post': t['date'], 'desc': 'PAYMENT - THANK YOU' if rng.random() < 0.5 else 'AUTOPAY PAYMENT RECEIVED - THANK YOU',
                 'amt': t['amt'], 'ref': f'{rng.randrange(10 ** 9, 10 ** 10)}'} for t in pays]
    cred_rows = [{'date': r['date'], 'post': r['date'], 'desc': r['desc'], 'amt': r['amt'], 'ref': f'{rng.randrange(10 ** 9, 10 ** 10)}'} for r in refunds]
    ytd_months = end.month
    ytd_int = _m(interest + (interest * rng.uniform(0.5, 1.4) * (ytd_months - 1) if revolving else 0))
    iso = lambda d: d.isoformat()
    for lst in (rows, pay_rows, cred_rows):
        for r in lst:
            r['date'], r['post'] = iso(r['date']), iso(r['post'])
    holder = f"{p['first']} {p['middle']} {p['last']}".upper()
    return {
        'title': None, 'issuer': issuer, 'product': product, 'number': number, 'last4': last4, 'holder': holder, 'address': p['address'],
        'start': iso(start), 'end': iso(end), 'days': days, 'due': iso(due), 'limit': limit, 'cash_limit': float(round(limit * 0.3, -2)),
        'available': _m(max(0.0, limit - new_bal)), 'cash_available': _m(min(limit * 0.3, max(0.0, limit - new_bal))),
        'apr': apr, 'cash_apr': cash_apr, 'prev': prev, 'payments': pay_total, 'credits': credits, 'purchases': purchases,
        'cash_adv': 0.0, 'bal_xfer': 0.0, 'fees': fees, 'interest': interest, 'new_bal': new_bal, 'minimum': minimum,
        'adb': adb, 'months_min': months_min, 'total_min': _m(total_min), 'pay3': pay3, 'total3': total3,
        'ytd_fees': 0.0, 'ytd_int': ytd_int, 'year': end.year, 'rows': rows, 'pay_rows': pay_rows, 'cred_rows': cred_rows,
        'rewards': _m(purchases * 0.015) if 'Rewards' in product or 'Miles' in product else None,
        'rewards_bal': _m(purchases * 0.015 + g.uniform(20, 300)),
        'messages': rng.sample(CARD_MESSAGES, 2),
        'phone': f'1-800-555-{g.randrange(1000, 9999)}', 'po_box': g.randrange(1000, 99999), 'pay_town': g.choice(TOWNS),
        'pay_zip': f'{g.randrange(60000, 79999)}', 'scan': f"{rng.randrange(10 ** 11, 10 ** 12)} {rng.randrange(1000, 9999)} {int(new_bal * 100):09d} {int(minimum * 100):07d} 3",
        'key': {'cardholder': holder, 'issuer': issuer, 'account_ending': last4, 'closing_date': end.strftime('%m/%d/%Y'),
                'new_balance': _money(new_bal), 'minimum_due': _money(minimum)},
    }


# ---------------------------------------------------------------- ALTA settlement statement

def _cat(sec, label):
    if sec == 'A':
        return 'loan'
    if sec == 'B':
        return 'other_loan'
    if sec == 'C':
        return 'title' if label.startswith('Title') else 'misc'
    if sec == 'E':
        return 'gov'
    if sec == 'F':
        return 'loan' if label == 'Prepaid Interest' else 'misc'
    if sec == 'G':
        return 'impounds'
    if 'Commission' in label:
        return 'commission'
    return 'title' if label.startswith('Title') else 'misc'


CATS = [('loan', 'Loan Charges to {lender}'), ('other_loan', 'Other Loan Charges'), ('impounds', 'Impounds'),
        ('title', 'Title Charges & Escrow / Settlement Charges'), ('commission', 'Commission'),
        ('gov', 'Government Recording and Transfer Charges'), ('payoff', 'Payoff(s)'), ('misc', 'Miscellaneous')]


def settlement_statement(c, rng, spec):
    """The title company's ALTA settlement statement for the closing. Figures come from the Closing Disclosure record:
    spec `cd_seed` (the Closing Disclosure document's seed) makes every cent agree with the one in the packet; without
    it a case-seeded run is used, so the deal terms agree and a few title and recording fees may differ by a little."""
    cd = closing.closing_disclosure(c, random.Random(spec.get('cd_seed', f"settle-cd-{c['seed']}")), {})
    version = spec.get('version') or rng.choice(['combined', 'combined', 'buyer'])
    combined = version == 'combined'
    L, price = c['loan']['amount'], c['property']['price']
    lender = c['lender']['name']
    rows = []

    def row(desc, bd=None, bc=None, sd=None, sc=None, field=None):
        rows.append({'k': 'row', 'desc': desc, 'bd': bd, 'bc': bc, 'sd': sd, 'sc': sc, 'field': field})

    def hdr(t):
        rows.append({'k': 'hdr', 'desc': t})

    hdr('Financial')
    row('Sale Price of Property', bd=price, sc=price, field='sale_price')
    row(f"Deposit including earnest money held by {c['title']['company']}", bc=cd['deposit'])
    row(f'Loan Amount — {lender}', bc=L, field='loan_amount')
    if cd['seller_credit']:
        row('Seller Credit toward Buyer closing costs', bc=cd['seller_credit'], sd=cd['seller_credit'])
    if cd['lender_credit']:
        row(f'Lender Credit — {lender}', bc=cd['lender_credit'])
    hdr('Prorations/Adjustments')
    closing_d = ISO(cd['closing'])
    row(f"County Taxes {dt_s(cd['proration_from'])} to {closing_d.strftime('%m/%d/%y')} ({money_s(cd['annual_tax'])}/yr)", bc=cd['proration'], sd=cd['proration'])
    groups = {k: [] for k, _ in CATS}
    for sec, lines in cd['secs'].items():
        for x in lines:
            if not x['amount'] or x['by'] not in ('borrower', 'seller'):
                continue  # the Closing Disclosure counts only borrower- and seller-paid lines
            if x['by'] == 'seller' and not combined:
                continue
            desc = x['label'].replace('Title – ', 'Title - ')
            if x.get('per_day'):
                desc = f"Prepaid Interest {money_s(x['per_day'])}/day from {dt_s(x['start'])} to {dt_s(x['end'])}"
            elif x.get('n'):
                desc = f"{x['label']} {x['n']:.2f} mo. @ {money_s(x['per'])}/mo."
            elif x.get('months'):
                desc = f"{x['label']} {x['months']} mo."
            elif x.get('deed') is not None:
                desc = f"Recording Fees Deed {money_s(x['deed'])} Mortgage {money_s(x['mortgage'])}"
            if x['payee'] and not x.get('per_day'):
                desc += f" to {x['payee']}"
            g = {'desc': desc}
            if x['when'] == 'before':
                g['desc'] += f" (POC {money_s(x['amount'])} {'Borrower' if x['by'] == 'borrower' else 'Seller'})"
            elif x['by'] == 'seller':
                g['sd'] = x['amount']
            elif x['amount'] < 0:
                g['bc'] = -x['amount']
            else:
                g['bd'] = x['amount']
            groups[_cat(sec, x['label'])].append(g)
    if combined and cd['deal']['payoff']:
        interest = round(cd['deal']['payoff'] * rng.uniform(0.002, 0.006), 2)
        principal = round(cd['deal']['payoff'] - interest, 2)
        groups['payoff'].append({'desc': f"Payoff of First Mortgage Loan to {cd['deal']['payoff_lender']}", 'sd': cd['deal']['payoff']})
        groups['payoff'].append({'desc': f"    Principal balance {money_s(principal)}; interest to {dt_s(cd['disbursement'])} {money_s(interest)}", 'note': True})
    for k, title in CATS:
        if groups[k]:
            hdr(title.format(lender=lender))
            for g in groups[k]:
                rows.append({'k': 'note' if g.get('note') else 'row', 'desc': g['desc'], 'bd': g.get('bd'), 'bc': g.get('bc'), 'sd': g.get('sd'), 'sc': g.get('sc'), 'field': None})
    bd = round(sum(r['bd'] or 0 for r in rows if r['k'] == 'row'), 2)
    bc = round(sum(r['bc'] or 0 for r in rows if r['k'] == 'row'), 2)
    sd = round(sum(r['sd'] or 0 for r in rows if r['k'] == 'row'), 2)
    sc = round(sum(r['sc'] or 0 for r in rows if r['k'] == 'row'), 2)
    due_b = round(bd - bc, 2)
    due_s = round(sc - sd, 2)
    assert abs(due_b - cd['cash']) < 0.02, (due_b, cd['cash'])
    if combined:
        assert abs(due_s - cd['to_seller']) < 0.02, (due_s, cd['to_seller'])
    ps = closing._names(c)
    buyers = closing._joint(ps)
    printed = ISO(cd['disbursement']) + timedelta(days=rng.choice([0, 0, 1, 3]))
    return {
        'title': 'ALTA Combined Settlement Statement' if combined else "ALTA Buyer's Settlement Statement", 'combined': combined,
        'rows': rows, 'bd': bd, 'bc': bc, 'sd': sd, 'sc': sc, 'due_b': due_b, 'due_s': due_s,
        'buyers': buyers, 'ps': ps, 'sellers': closing._joint(c['sellers']), 'settlement': cd['closing'], 'disbursement': cd['disbursement'],
        'printed': printed.isoformat(), 'printed_time': (lambda h: f"{(h - 1) % 12 + 1}:{rng.randrange(60):02d} {'AM' if h < 12 else 'PM'}")(rng.randint(8, 17)),
        'officer_lic': cd['contacts']['title_lic'], 'escrow_no': f"{c['title']['file']}-{rng.randrange(10, 99)}",
        'buyer_sig': [p['short'] for p in ps], 'seller_sig': [p['short'] for p in c['sellers']],
        'key': {'buyers': buyers, 'file_no': c['title']['file'], 'settlement_date': closing_d.strftime('%m/%d/%Y'),
                'sale_price': _money(price, ''), 'loan_amount': _money(L, ''), 'due_from_buyer': _money(due_b)},
    }


def money_s(v):
    return _money(v)


def dt_s(iso):
    return ISO(iso).strftime('%m/%d/%y')


# ---------------------------------------------------------------- residential lease (the borrowers rent now)

def _landlord(c):
    """The landlord the checking account pays rent to, as the lease names it, and the usual rent."""
    prof = money._acct_profile(c, 0)
    words = prof['landlord'].split(' ')  # e.g. 'OKAFOR RENTALS' or 'OKAFOR MGMT LLC'
    tail = {'PROPERTIES': 'Properties, LLC', 'APTS': 'Apartments LLC', 'RENTALS': 'Rentals LLC', 'MGMT': 'Property Management LLC'}[words[1]]
    name = f"{words[0].title()} {tail}"
    rents = []
    for k in range(3):
        rents += [-t['amt'] for t in money.account_month(c, 0, k)[2] if prof['landlord'] in t['desc']]
    rent = float(round(sum(rents) / len(rents) / 5) * 5) if rents else None
    return name, rent


def residential_lease(c, rng, spec):
    applied = ISO(c['applied'])
    ps = closing._names(c)
    landlord, rent = _landlord(c)
    if rent is None:
        rent = float(rng.randrange(1100, 2600, 25))
    # the current term started before the application and runs past it
    term = rng.choice([12, 12, 12, 18, 24])
    back = rng.randint(1, term - 2)
    mi = applied.year * 12 + applied.month - 1 - back
    start = date(mi // 12, mi % 12 + 1, 1)
    mi += term
    end = date(mi // 12, mi % 12 + 1, 1) - timedelta(days=1)
    deposit = float(rng.choice([rent, rent, round(rent * 1.5, -1), rent + 500]))
    a = c['borrower']['address']
    unit = rng.choice(['', '', f"Unit {rng.randrange(1, 40)}", f"Apt. {rng.choice('ABCD')}{rng.randrange(1, 12)}"])
    agent = f"{rng.choice(FIRST)} {rng.choice(SURNAMES)}"
    office = cases.address(rng)
    signed = start - timedelta(days=rng.randint(6, 30))
    pets = rng.random() < 0.3
    tenants = closing._joint(ps)
    return {
        'title': 'Residential Lease Agreement', 'landlord': landlord, 'agent': agent, 'agent_title': rng.choice(['Property Manager', 'Leasing Manager', 'Authorized Agent']),
        'office': office, 'office_phone': cases.phone(rng), 'tenants': tenants, 'ps': ps, 'unit': unit,
        'premises': f"{a['street']}{', ' + unit if unit else ''}, {a['town']}, {a['state']} {a['zip']}",
        'start': start.isoformat(), 'end': end.isoformat(), 'term': term, 'rent': rent, 'deposit': deposit,
        'late_fee': float(rng.choice([50, 75, 100])), 'grace': rng.choice([3, 5, 5]), 'nsf': float(rng.choice([35, 40, 50])),
        'pets': pets, 'pet_deposit': float(rng.choice([250, 300, 400])) if pets else 0.0, 'pet_rent': float(rng.choice([25, 35, 50])) if pets else 0.0,
        'parking': rng.choice(['one assigned off-street space', 'the driveway serving the Premises', 'two spaces in the rear lot', 'street parking only']),
        'utilities_t': rng.sample(['electricity', 'natural gas', 'internet and cable television', 'telephone'], 2) + ['any other utility not listed as paid by Landlord'],
        'utilities_l': rng.sample(['water', 'sewer', 'trash collection', 'snow removal', 'lawn care'], 3),
        'notice_days': rng.choice([30, 60]), 'signed': signed.isoformat(), 'form_no': f"RL-{rng.randrange(100, 999)} (Rev. {rng.randrange(1, 13):02d}/{rng.randrange(18, 24)})",
        'appliances': rng.sample(['range/oven', 'refrigerator', 'dishwasher', 'microwave', 'washer', 'dryer', 'window air conditioner'], rng.randint(3, 5)),
        'renewal': rng.random() < 0.4,
        'key': {'tenants': tenants, 'landlord': landlord, 'premises': f"{a['street']}{', ' + unit if unit else ''}, {a['town']}, {a['state']} {a['zip']}",
                'monthly_rent': _money(rent), 'lease_start': start.strftime('%m/%d/%Y')},
    }


RECORDS = {'form_1099': form_1099, 'credit_card_statement': credit_card_statement, 'settlement_statement': settlement_statement,
           'residential_lease': residential_lease}
