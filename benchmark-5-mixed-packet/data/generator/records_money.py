"""Records for the money documents in a loan or claim file: pay stubs, bank statements, the credit report, the gift
letter and letters of explanation.

Documents that must agree with each other are built from histories seeded by the case, not by the document's own
rng: a job's pay history (so year-to-date totals run across stubs, and the net pay lands in the checking account on
the pay date), each account's month-by-month history (so balances chain), the credit history (so a letter of
explanation can name the inquiry or the late payment the report shows) and the choice of letter topics."""
import random
from datetime import date, timedelta

from case import SURNAMES, TOWNS, FIRST, MORE_FIRST, STREET_WORDS, STREET_TYPES, address

ISO = date.fromisoformat


def _r(*parts):
    return random.Random('|'.join(str(p) for p in parts))


def _m(v):
    return round(v + 1e-9, 2)


def _money(v, sign=''):
    s = f'{abs(v):,.2f}'
    return ('-' if v < 0 else '') + sign + s


def _person(case, who):
    return case['claimant'] if who == 'claimant' else case[who]


def _last_bday(d):
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _month_end(y, m):
    return (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))


# ---------------------------------------------------------------- pay history

PPY = {'weekly': 52, 'biweekly': 26, 'semimonthly': 24, 'monthly': 12}


def _job_profile(case, who, ji):
    """Fixed facts about one job's payroll: deductions, filing status, numbering."""
    p = _person(case, who)
    j = p['jobs'][ji]
    g = _r(case['seed'], case['kind'], who, ji, 'job')
    part_time = ji > 0
    married = case['kind'] == 'loan' and case.get('co_borrower') is not None and g.random() < 0.8
    prof = {
        'anchor_friday': g.randrange(2),  # which alternate Friday biweekly pay falls on
        'lag': g.choice([5, 6, 7]) if j['frequency'] in ('weekly', 'biweekly') else g.choice([0, 0, 5]),
        'k401': 0 if part_time or g.random() < 0.2 else g.choice([0.03, 0.04, 0.05, 0.06, 0.06, 0.08, 0.10]),
        'roth': (not part_time) and g.random() < 0.15,
        'medical': 0 if part_time or g.random() < 0.15 else g.choice([46.15, 61.54, 88.20, 112.75, 148.30, 196.40, 241.85]),
        'dental': 0 if part_time or g.random() < 0.3 else g.choice([4.62, 7.85, 11.40, 16.92]),
        'vision': 0 if part_time or g.random() < 0.5 else g.choice([1.85, 3.10, 4.75]),
        'hsa': 0 if part_time or g.random() < 0.75 else g.choice([25.0, 40.0, 50.0, 75.0]),
        'life': 0 if part_time or g.random() < 0.6 else g.choice([2.31, 3.46, 5.77]),
        'union': g.random() < 0.12 and j['pay_basis'] == 'hourly',
        'status': 'Married' if married else g.choice(['Single', 'Single', 'Head of Household']),
        'allow': g.randint(0, 3),
        'emp_id': f'{g.randrange(1000, 99999):05d}',
        'dept': f'{g.randrange(100, 990)}',
        'co_code': ''.join(g.choice('ABCDEFGHJKLMNPRSTUVWXYZ') for _ in range(3)),
        'check_base': g.randrange(10000, 880000),
        'state_rate': g.choice([0.0315, 0.0349, 0.0425, 0.0465]),
        'deposit_bank': None,
        'pto_rate': g.choice([3.08, 4.0, 4.62, 6.15]),
        'pto_start': g.uniform(8, 90),
        'sick_start': g.uniform(4, 48),
        'bank_routing': f'{g.randrange(10000000, 99999999)}{g.randrange(10)}',
        'payroll_bank': f"{g.choice(TOWNS)} {g.choice(['National Bank', 'Bank & Trust', 'Commerce Bank', 'Savings Bank'])}",
    }
    # direct deposit goes to the borrower's checking account; claimants have their own bank
    if case['kind'] == 'loan':
        chk = next((a for a in case['accounts'] if a['kind'] == 'Checking'), case['accounts'][0])
        prof['deposit_bank'] = chk['bank']
        prof['deposit_acct'] = chk['number']
    else:
        prof['deposit_bank'] = f"{g.choice(TOWNS)} {g.choice(['Community Bank', 'Federal Credit Union', 'Savings Bank'])}"
        prof['deposit_acct'] = f'{g.randrange(10 ** 8, 10 ** 9)}'
    prof['direct_deposit'] = g.random() < 0.85
    return p, j, prof


def _pay_dates(j, prof, start, end):
    out = []
    f = j['frequency']
    if f in ('weekly', 'biweekly'):
        ref = date(2024, 1, 5) + timedelta(days=7 * prof['anchor_friday'])  # a Friday
        d = start + timedelta(days=(4 - start.weekday()) % 7)
        while d <= end:
            if f == 'weekly' or (d - ref).days % 14 == 0:
                out.append(d)
            d += timedelta(days=7)
    else:
        y, m = start.year, start.month
        while date(y, m, 1) <= end:
            cands = [_month_end(y, m)] if f == 'monthly' else [date(y, m, 15), _month_end(y, m)]
            for c in cands:
                pd = _last_bday(c)
                if start <= pd <= end:
                    out.append(pd)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _period_of(j, prof, pd):
    f = j['frequency']
    if f in ('weekly', 'biweekly'):
        end = pd - timedelta(days=prof['lag'])
        return end - timedelta(days=6 if f == 'weekly' else 13), end
    if f == 'monthly':
        return date(pd.year, pd.month, 1), _month_end(pd.year, pd.month)
    if pd.day <= 15:
        return date(pd.year, pd.month, 1), date(pd.year, pd.month, 15)
    return date(pd.year, pd.month, 16), _month_end(pd.year, pd.month)


def _fed_tax(taxable_period, ppy, status):
    std = {'Married': 30000, 'Single': 15000, 'Head of Household': 22500}[status]
    a = taxable_period * ppy - std
    br = [(0.10, 11925), (0.12, 48475), (0.22, 103350), (0.24, 197300), (0.32, 10 ** 9)]
    if status == 'Married':
        br = [(r, w * 2) for r, w in br]
    tax, lo = 0.0, 0.0
    for rate, hi in br:
        if a > lo:
            tax += (min(a, hi) - lo) * rate
        lo = hi
    return max(0.0, tax / ppy)


def _one_period(case, who, ji, pd):
    """Current-period lines for the pay date pd: earnings and deductions as [(label, hours, rate, amount)]."""
    p, j, prof = _job_profile(case, who, ji)
    g = _r(case['seed'], case['kind'], who, ji, pd.isoformat())
    ppy = PPY[j['frequency']]
    earn = []
    if j['pay_basis'] == 'hourly':
        rate = j['hourly_rate']
        std = j['annual'] / rate / ppy
        hours = round(std * g.uniform(0.9, 1.02) * 4) / 4 if ji == 0 else round(std * g.uniform(0.7, 1.25) * 4) / 4
        hol = 8.0 if g.random() < 0.12 and hours > 30 else 0
        pto = 8.0 * g.randint(1, 2) if g.random() < 0.15 and hours > 40 else 0
        reg = hours - hol - pto
        earn.append(('Regular', reg, rate, _m(reg * rate)))
        if g.random() < 0.45:
            ot = round(g.uniform(1, 9.5) * 4) / 4
            earn.append(('Overtime', ot, _m(rate * 1.5), _m(ot * rate * 1.5)))
        if hol:
            earn.append(('Holiday', hol, rate, _m(hol * rate)))
        if pto:
            earn.append(('Vacation', pto, rate, _m(pto * rate)))
        if g.random() < 0.15:
            sh = round(g.uniform(8, 32) * 4) / 4
            earn.append(('Shift Diff', sh, 1.25, _m(sh * 1.25)))
    else:
        amt = _m(j['annual'] / ppy)
        hrs = round(2080 / ppy, 2)
        if g.random() < 0.15:
            v = 8.0 * g.randint(1, 3)
            earn.append(('Salary', round(hrs - v, 2), None, _m(amt * (hrs - v) / hrs)))
            earn.append(('Vacation', v, None, _m(amt - _m(amt * (hrs - v) / hrs))))
        else:
            earn.append(('Salary', hrs, None, amt))
        if g.random() < 0.05:
            earn.append(('Bonus', None, None, _m(g.choice([250, 500, 750, 1000, 1500]))))
    gross = _m(sum(e[3] for e in earn))
    pre = []
    if prof['k401']:
        pre.append(('Roth 401(k)' if prof['roth'] else '401(k)', _m(gross * prof['k401'])))
    s125 = []
    for lab, k in (('Medical', 'medical'), ('Dental', 'dental'), ('Vision', 'vision'), ('HSA', 'hsa')):
        if prof[k]:
            v = _m(prof[k] * 26 / ppy)
            s125.append((lab, v))
    sec125 = sum(v for _, v in s125)
    k401 = 0 if prof['roth'] else sum(v for _, v in pre)
    fit_wages = gross - sec125 - k401
    fica_wages = gross - sec125
    taxes = [('Federal Income Tax', _m(_fed_tax(fit_wages, ppy, prof['status']) - prof['allow'] * 0)),
             ('Social Security Tax', _m(fica_wages * 0.062)), ('Medicare Tax', _m(fica_wages * 0.0145)),
             ('WM State Income Tax', _m(max(0, fit_wages - 4000 / ppy) * prof['state_rate']))]
    post = []
    if prof['life']:
        post.append(('Supp Life', _m(prof['life'] * 26 / ppy)))
    if prof['union']:
        post.append(('Union Dues', _m(g.choice([22.5, 22.5]) * 26 / ppy)))
    ded = pre + s125 + post
    net = _m(gross - sum(v for _, v in taxes) - sum(v for _, v in ded))
    return {'earn': earn, 'gross': gross, 'taxes': taxes, 'pre': pre + s125, 'post': post, 'net': net,
            'fit_wages': _m(fit_wages), 'fica_wages': _m(fica_wages)}


def _pay_anchor(case, who, ji):
    if case['kind'] == 'loan':
        return ISO(case['applied']) - timedelta(days=1)
    return ISO(case['loss_date']) + timedelta(days=_r(case['seed'], 'claim-anchor').randrange(14, 36))


def net_deposits(case, who, ji, start, end):
    """[(pay date, net)] for pays falling in [start, end], for the bank statement."""
    p, j, prof = _job_profile(case, who, ji)
    hired = ISO(j['hired'])
    return [(d, _one_period(case, who, ji, d)['net']) for d in _pay_dates(j, prof, max(start, hired), end)]


def _words(n):
    ones = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
    tens = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()

    def w(x):
        if x < 20:
            return ones[x]
        if x < 100:
            return tens[x // 10 - 2] + ('-' + ones[x % 10] if x % 10 else '')
        if x < 1000:
            return ones[x // 100] + ' hundred' + (' ' + w(x % 100) if x % 100 else '')
        return w(x // 1000) + ' thousand' + (' ' + w(x % 1000) if x % 1000 else '')
    d = int(n)
    c = int(round((n - d) * 100))
    return f'{w(d).capitalize()} and {c:02d}/100 Dollars'


def pay_stub(case, rng, spec):
    who = spec.get('who', 'claimant' if case['kind'] == 'claim' else 'borrower')
    ji = spec.get('job', 0)
    k = spec.get('period', 0)
    p, j, prof = _job_profile(case, who, ji)
    anchor = _pay_anchor(case, who, ji)
    dates = _pay_dates(j, prof, date(anchor.year - 2, 1, 1), anchor)
    pd = dates[-1 - k]
    hired = ISO(j['hired'])
    year_dates = [d for d in dates if d.year == pd.year and d <= pd and d >= hired]
    cur = _one_period(case, who, ji, pd)
    ytd = {}
    ytd_hours = {}
    tot = {'gross': 0.0, 'net': 0.0, 'fit': 0.0, 'fica': 0.0}
    for d in year_dates:
        x = cur if d == pd else _one_period(case, who, ji, d)
        for lab, h, _, a in x['earn']:
            ytd[('e', lab)] = ytd.get(('e', lab), 0) + a
            ytd_hours[lab] = ytd_hours.get(lab, 0) + (h or 0)
        for lab, a in x['taxes']:
            ytd[('t', lab)] = ytd.get(('t', lab), 0) + a
        for lab, a in x['pre'] + x['post']:
            ytd[('d', lab)] = ytd.get(('d', lab), 0) + a
        tot['gross'] += x['gross']
        tot['net'] += x['net']
        tot['fit'] += x['fit_wages']
        tot['fica'] += x['fica_wages']
    cur_e = {lab: (h, r, a) for lab, h, r, a in cur['earn']}
    order = ['Regular', 'Salary', 'Overtime', 'Holiday', 'Vacation', 'Shift Diff', 'Bonus']
    earnings = []
    for lab in order:
        if ('e', lab) in ytd:
            h, r, a = cur_e.get(lab, (None, None, 0.0))
            base_rate = j['hourly_rate'] if j['pay_basis'] == 'hourly' else None
            earnings.append({'label': lab, 'hours': h, 'rate': r if lab in cur_e else None,
                             'current': a, 'ytd': _m(ytd[('e', lab)]), 'ytd_hours': ytd_hours.get(lab) or None})
    cur_t = dict(cur['taxes'])
    taxes = [{'label': lab, 'current': cur_t[lab], 'ytd': _m(ytd[('t', lab)])} for lab, _ in cur['taxes']]
    cur_d = dict(cur['pre'] + cur['post'])
    pre_labels = {lab for lab, _ in cur['pre']}
    deductions = [{'label': lab, 'current': cur_d.get(lab, 0.0), 'ytd': _m(v), 'pretax': lab in pre_labels or lab in ('401(k)', 'Medical', 'Dental', 'Vision', 'HSA')}
                  for (kind, lab), v in ytd.items() if kind == 'd']
    period_begin, period_end = _period_of(j, prof, pd)
    idx = len([d for d in dates if d <= pd])
    n_in_year = len(year_dates)
    pto_used_ytd = ytd_hours.get('Vacation', 0)
    accrued = round(prof['pto_rate'] * n_in_year, 2)
    pto = {'accrued_ytd': accrued, 'used_ytd': pto_used_ytd, 'available': round(prof['pto_start'] + accrued - pto_used_ytd, 2),
           'sick_available': round(prof['sick_start'] + 1.54 * n_in_year, 2)}
    er_match = _m(min(cur['gross'] * 0.04, cur['gross'] * prof['k401'])) if prof['k401'] else 0
    name = f"{p['first']} {p['middle']}. {p['last']}"
    check_no = str(prof['check_base'] + idx)
    advice = str(prof['check_base'] + idx)
    dd = prof['direct_deposit']
    return {
        'title': None, 'who': who, 'person': p, 'job': j, 'prof': prof, 'pay_date': pd.isoformat(),
        'period_begin': period_begin.isoformat(), 'period_end': period_end.isoformat(),
        'earnings': earnings, 'taxes': taxes, 'deductions': deductions,
        'gross': cur['gross'], 'gross_ytd': _m(tot['gross']), 'net': cur['net'], 'net_ytd': _m(tot['net']),
        'fit_wages': cur['fit_wages'], 'fit_wages_ytd': _m(tot['fit']), 'fica_wages_ytd': _m(tot['fica']),
        'tax_total': _m(sum(t['current'] for t in taxes)), 'tax_total_ytd': _m(sum(t['ytd'] for t in taxes)),
        'ded_total': _m(sum(d['current'] for d in deductions)), 'ded_total_ytd': _m(sum(d['ytd'] for d in deductions)),
        'pto': pto, 'er_match': er_match, 'check_no': check_no, 'advice_no': advice, 'direct_deposit': dd,
        'net_words': _words(cur['net']), 'rate_display': j['hourly_rate'] if j['pay_basis'] == 'hourly' else _m(j['annual'] / PPY[j['frequency']]),
        'memo': rng.choice(['', '', 'Open enrollment for benefits begins November 1. Review your elections in the employee portal.',
                            'Please verify your mailing address with Human Resources before year end so your W-2 reaches you.',
                            'Your pay statement is also available online. Contact Payroll with any questions about this statement.',
                            'Reminder: timesheets are due by 10:00 a.m. on the Monday following the end of each pay period.']),
        'key': {'employee_name': name, 'employer': j['employer'], 'pay_date': pd.strftime('%m/%d/%Y'),
                'net_pay': _money(cur['net']), 'gross_pay': _money(cur['gross'])},
    }


# ---------------------------------------------------------------- bank history

MERCHANTS = {
    'grocery': ['FRESHWAY MARKET #{n}', 'HOMETOWN FOODS {t}', 'SAVEMORE GROCERY {n}', 'GREENLEAF CO-OP', 'PRICEWISE FOODS #{n}'],
    'fuel': ['QUIKFILL #{n} {t}', 'ROADRUNNER FUEL {n}', 'CORNER STOP GAS {t}', 'PETROMAX {n}'],
    'food': ['MAPLE STREET DINER', 'LUCKY DRAGON {t}', 'BEAN & LEAF COFFEE', 'PIZZA DEPOT #{n}', 'TACO VERDE {t}', 'THE GRILLHOUSE {t}'],
    'retail': ['HOMEWORKS HARDWARE {t}', 'BARGAIN BARN #{n}', 'TARGETLINE STORES {n}', 'BOOKNOOK {t}', 'PETPAL SUPPLY {n}', 'OFFICELAND #{n}'],
    'pharmacy': ['WELLCARE PHARMACY #{n}', 'CORNER DRUG {t}'],
    'online': ['WEBMART*MKTPLACE', 'STREAMFLIX.EXAMPLE', 'TUNEBOX MUSIC', 'CLOUDSTORE*{n}'],
}


def _acct_profile(case, ai):
    a = case['accounts'][ai]
    g = _r(case['seed'], 'acct', ai)
    return {'target_n': g.randint(22, 82), 'apy': g.choice([0.01, 0.05, 0.25, 0.50, 1.10, 3.75]) if a['kind'] == 'Savings' else 0.01,
            'check_base': g.randrange(1100, 6800), 'rent': g.choice(['RENT PAYMENT', 'PROPERTY MGMT']),
            'landlord': f"{g.choice(SURNAMES).upper()} {g.choice(['PROPERTIES', 'APTS', 'RENTALS', 'MGMT LLC'])}",
            'card_last4': f'{g.randrange(1000, 9999)}', 'stmt_cycle': g.randrange(1, 30),
            'customer_no': f'{g.randrange(10 ** 9, 10 ** 10)}', 'member_no': f'{g.randrange(100000, 999999)}',
            'car': g.random() < 0.6, 'car_co': f"{g.choice(TOWNS).upper()} AUTO FINANCE",
            'card_co': f"{g.choice(SURNAMES).upper()} CARD SVCS", 'ins_co': f"{g.choice(SURNAMES).upper()} MUTUAL INS",
            'phone_co': g.choice(['CELLWAVE WIRELESS', 'TOWERLINK MOBILE', 'SKYCELL']),
            'net_co': g.choice(['FIBERNET HOME', 'CABLECO INTERNET', 'BRIGHTLINE BROADBAND']),
            'util': f"{g.choice(TOWNS).upper()} POWER & LIGHT", 'water': f"CITY OF {g.choice(TOWNS).upper()} UTIL",
            'student': g.random() < 0.4, 'gym': g.random() < 0.4}


def _month_bounds(case, k):
    ap = ISO(case['applied'])
    end = date(ap.year, ap.month, 1) - timedelta(days=1)
    for _ in range(k):
        end = date(end.year, end.month, 1) - timedelta(days=1)
    return date(end.year, end.month, 1), end


def _savings_transfer(case, k):
    g = _r(case['seed'], 'xfer', k)
    return _m(g.choice([100, 150, 200, 250, 300, 400, 500, 750, 1000])) if g.random() < 0.85 else 0


def _paired_savings(case, ai):
    a = case['accounts'][ai]
    for bi, b in enumerate(case['accounts']):
        if bi != ai and b['bank'] == a['bank'] and b['kind'] != a['kind']:
            return bi
    return None


def _month_txns(case, ai, k, closing):
    """Transactions for month k of account ai, ending at `closing`. Returns (opening, txns sorted by date)."""
    a = case['accounts'][ai]
    prof = _acct_profile(case, ai)
    g = _r(case['seed'], 'acct', ai, 'month', k)
    start, end = _month_bounds(case, k)
    days = (end - start).days + 1
    rd = lambda lo=0, hi=None: start + timedelta(days=g.randrange(lo, days if hi is None else hi))
    tx = []
    pair = _paired_savings(case, ai)
    if a['kind'] == 'Checking':
        income = 0
        people = [('borrower', case['borrower'])] + ([('co_borrower', case['co_borrower'])] if case['co_borrower'] and a['holder'] == 'joint' else [])
        for who, p in people:
            for ji, j in enumerate(p['jobs']):
                ein = j['ein'].replace('-', '')
                co = j['employer'].upper().replace(',', '')[:22]
                for d, net in net_deposits(case, who, ji, start, end):
                    tx.append({'date': d, 'amt': net, 'kind': 'dep', 'desc': f'{co} PAYROLL', 'det': f'PPD ID: 1{ein} {p["first"].upper()} {p["last"].upper()}'})
                    income += net
        income = max(income, 1800)
        n = max(20, int(prof['target_n'] * g.uniform(0.85, 1.15)))
        if prof['rent'] and g.random() < 0.97:
            tx.append({'date': start + timedelta(days=g.randrange(0, 4)), 'amt': -_m(income * g.uniform(0.24, 0.33)), 'kind': 'ach',
                       'desc': f"{prof['landlord']} {prof['rent']}", 'det': f'WEB ID: {g.randrange(10 ** 8, 10 ** 9)}'})
        for nm, lo, hi in ((prof['util'], 60, 240), (prof['water'], 35, 110), (prof['phone_co'], 55, 190), (prof['net_co'], 45, 95)):
            tx.append({'date': rd(), 'amt': -_m(g.uniform(lo, hi)), 'kind': 'ach', 'desc': f'{nm} BILLPAY', 'det': f'PPD ID: {g.randrange(10 ** 9, 10 ** 10)}'})
        if prof['car']:
            tx.append({'date': start + timedelta(days=_r(case['seed'], ai, 'carday').randrange(3, 25)), 'amt': -_m(_r(case['seed'], ai, 'carpmt').uniform(289, 640)),
                       'kind': 'ach', 'desc': f"{prof['car_co']} AUTO PMT", 'det': f'PPD ID: {_r(case["seed"], "carid").randrange(10 ** 9, 10 ** 10)}'})
        if prof['student']:
            tx.append({'date': rd(), 'amt': -_m(_r(case['seed'], ai, 'stu').uniform(140, 410)), 'kind': 'ach', 'desc': 'STUDENT LN SVCG PAYMENT', 'det': 'PPD ID: 9100002214'})
        tx.append({'date': rd(), 'amt': -_m(_r(case['seed'], ai, 'ins').uniform(98, 260)), 'kind': 'ach', 'desc': f"{prof['ins_co']} PREM", 'det': 'PPD ID: 4400318820'})
        if pair is not None and _savings_transfer(case, k):
            tx.append({'date': start + timedelta(days=_r(case['seed'], 'xferday', k).randrange(2, 26)), 'amt': -_savings_transfer(case, k), 'kind': 'xfer',
                       'desc': f"ONLINE TRANSFER TO SAV XXXXXX{case['accounts'][pair]['number'][-4:]}", 'det': f'REF #IB0{g.randrange(10 ** 7, 10 ** 8)}'})
        if prof['gym']:
            tx.append({'date': rd(), 'amt': -_m(g.choice([24.99, 39.99, 49.0])), 'kind': 'card', 'desc': 'IRONWORKS FITNESS CLUB', 'det': ''})
        for _ in range(g.randint(0, 4)):
            tx.append({'date': rd(), 'amt': -_m(g.choice([g.uniform(20, 200), g.uniform(150, 900)])), 'kind': 'check', 'desc': 'CHECK', 'det': ''})
        for _ in range(g.randint(0, 3)):
            tx.append({'date': rd(), 'amt': -float(g.choice([40, 60, 80, 100, 200, 300])), 'kind': 'atm', 'desc': f'ATM WITHDRAWAL {g.choice(TOWNS).upper()} WM', 'det': f'#{g.randrange(1000, 9999)}'})
        for _ in range(g.randint(0, 2)):
            who = f'{g.choice(FIRST + MORE_FIRST).upper()} {g.choice(SURNAMES).upper()}'
            if g.random() < 0.5:
                tx.append({'date': rd(), 'amt': _m(g.uniform(20, 260)), 'kind': 'dep', 'desc': f'ZAPPAY FROM {who}', 'det': f'CONF# {g.randrange(10 ** 7, 10 ** 8)}'})
            else:
                tx.append({'date': rd(), 'amt': -_m(g.uniform(20, 300)), 'kind': 'ach', 'desc': f'ZAPPAY TO {who}', 'det': f'CONF# {g.randrange(10 ** 7, 10 ** 8)}'})
        if g.random() < 0.25:
            tx.append({'date': rd(), 'amt': _m(g.uniform(40, 380)), 'kind': 'dep', 'desc': 'MOBILE DEPOSIT', 'det': f'REF #{g.randrange(10 ** 8, 10 ** 9)}'})
        ld = _large_deposit(case)
        if ld and ld['account'] == ai and ld['month'] == k:
            tx.append({'date': ISO(ld['date']), 'amt': ld['amount'], 'kind': 'dep', 'desc': ld['desc'], 'det': ld['det']})
        while len(tx) < n - 1:
            cat = g.choices(list(MERCHANTS), [30, 14, 26, 16, 5, 9])[0]
            nm = g.choice(MERCHANTS[cat]).format(n=g.randrange(100, 9999), t=g.choice(TOWNS).upper()[:10])
            lo, hi = {'grocery': (18, 185), 'fuel': (22, 74), 'food': (6, 68), 'retail': (8, 160), 'pharmacy': (6, 60), 'online': (5, 120)}[cat]
            tx.append({'date': rd(), 'amt': -_m(g.uniform(lo, hi)), 'kind': 'card', 'desc': nm, 'det': ''})
        # balance the month toward a plausible opening with a card payment or a transfer
        dep = sum(t['amt'] for t in tx if t['amt'] > 0)
        wd = -sum(t['amt'] for t in tx if t['amt'] < 0)
        nat_open = closing - dep + wd
        target = max(450.0, closing * g.uniform(0.8, 1.25))
        diff = float(round(target - nat_open))
        if diff > 0:
            tx.append({'date': rd(5), 'amt': -diff, 'kind': 'ach', 'desc': f"{prof['card_co']} AUTOPAY", 'det': f'PPD ID: {g.randrange(10 ** 9, 10 ** 10)}'})
        elif diff < 0:
            src = f"ONLINE TRANSFER FROM SAV XXXXXX{case['accounts'][pair]['number'][-4:]}" if pair is not None else 'BRANCH DEPOSIT'
            tx.append({'date': rd(1), 'amt': -diff, 'kind': 'dep' if pair is None else 'xferin', 'desc': src, 'det': f'REF #IB0{g.randrange(10 ** 7, 10 ** 8)}'})
        # keep the running balance above water: if it dips, the money must have been there at the start, and it
        # went out after the low point (a card payment made once the paycheck landed)
        for _ in range(3):
            tx.sort(key=lambda t: (t['date'], -t['amt']))
            opening = closing - sum(t['amt'] for t in tx)
            run, low, low_i = opening, opening, -1
            for i, t in enumerate(tx):
                run += t['amt']
                if run < low:
                    low, low_i = run, i
            floor = 120 + g.uniform(0, 400)
            if low >= floor:
                break
            after = [t['date'] for t in tx[low_i + 1:] if t['amt'] > 0]
            when = max(after) if after else end
            tx.append({'date': when, 'amt': -float(round(floor - low + 50)), 'kind': 'ach', 'desc': f"{prof['card_co']} ONLINE PMT",
                       'det': f'WEB ID: {g.randrange(10 ** 9, 10 ** 10)}', 'late': True})
    else:
        apy = prof['apy']
        chk = _paired_savings(case, ai)
        if chk is not None and _savings_transfer(case, k):
            tx.append({'date': start + timedelta(days=_r(case['seed'], 'xferday', k).randrange(2, 26)), 'amt': _savings_transfer(case, k), 'kind': 'xferin',
                       'desc': f"ONLINE TRANSFER FROM CHK XXXXXX{case['accounts'][chk]['number'][-4:]}", 'det': ''})
        for _ in range(g.randint(0, 3)):
            tx.append({'date': rd(), 'amt': _m(g.choice([50, 100, 200, 25, 500])), 'kind': 'dep', 'desc': g.choice(['DEPOSIT', 'MOBILE DEPOSIT', 'AUTO SAVE TRANSFER']), 'det': ''})
        if g.random() < 0.25:
            tx.append({'date': rd(), 'amt': -_m(g.choice([200, 300, 500, 800, 1000])), 'kind': 'xfer', 'desc': 'ONLINE TRANSFER TO CHECKING', 'det': ''})
        if g.random() < 0.3:
            tx.append({'date': rd(), 'amt': -float(g.choice([100, 200])), 'kind': 'atm', 'desc': 'WITHDRAWAL - BRANCH', 'det': ''})
        ld = _large_deposit(case)
        if ld and ld['account'] == ai and ld['month'] == k:
            tx.append({'date': ISO(ld['date']), 'amt': ld['amount'], 'kind': 'dep', 'desc': ld['desc'], 'det': ld['det']})
        net = sum(t['amt'] for t in tx)
        interest = _m((closing - net) * apy / 100 / 12)
        tx.append({'date': end, 'amt': interest, 'kind': 'int', 'desc': 'INTEREST PAYMENT', 'det': f'APY EARNED {apy:.2f}%'})
    net = sum(t['amt'] for t in tx)
    opening = _m(closing - net)
    order = {'int': 9}
    tx.sort(key=lambda t: (t['date'], order.get(t['kind'], 0), -t['amt']))
    for t in tx:
        t['amt'] = _m(t['amt'])
    return opening, tx


def account_month(case, ai, k):
    """Opening and closing balance and transactions of month k; month k+1 closes where month k opens."""
    closing = case['accounts'][ai]['balance']
    for m in range(k + 1):
        opening, tx = _month_txns(case, ai, m, closing)
        if m < k:
            closing = opening
    return opening, closing, tx


def _holder_names(case, a):
    names = [f"{case['borrower']['first']} {case['borrower']['middle']} {case['borrower']['last']}"]
    if a['holder'] == 'joint' and case['co_borrower']:
        co = case['co_borrower']
        names.append(f"{co['first']} {co['middle']} {co['last']}")
    return [n.upper() for n in names]


CHECK_PAYEES = [  # (payee pattern, memo choices, largest plausible amount) for checks the history wrote as a bare "CHECK"
    ('{s} Plumbing & Heating', ['Water heater', 'Kitchen sink repair', 'Service call'], 2000),
    ('{s} Roofing Co.', ['Gutter repair', 'Roof inspection'], 2000),
    ('{f} {s}', ['Yard work', 'Babysitting', 'Piano lessons', 'Dog walking', 'House cleaning'], 400),
    ('{t} Youth Soccer League', ['Fall registration', 'Spring season fee'], 300),
    ('Grace Community Church', ['Donation', 'Building fund'], 600),
    ('{s} Family Dentistry', ['Balance due', 'Crown - patient portion'], 900),
    ('{t} Lawn & Garden', ['Mowing - monthly', 'Mulch & edging'], 700),
    ('{s} Painting LLC', ['Deposit - interior', 'Balance - exterior paint'], 2000),
]


def _check_details(case, ai, k, tx, end):
    """Fronts of the checks paid in month k, for the check-images page. If fewer than two checks cleared, some
    withdrawals the person would plausibly pay by check (rent, a contractor paid by app, an insurance premium, the
    water bill) become checks instead. Each keeps its amount and date, so every balance, the opening and the closing,
    and the chain to the months either side are exactly as without the images."""
    g = _r(case['seed'], 'chkimg', ai, k)
    prof = _acct_profile(case, ai)
    have = [t for t in tx if t['kind'] == 'check']
    want = g.randint(2, 4)
    trades = ['Deck repair - balance', 'Tile work', 'Fence repair', 'Drywall patch & paint', 'Gutter cleaning']
    rules = [
        (lambda t: prof['landlord'] in t['desc'], lambda t: (prof['landlord'].title().replace('Llc', 'LLC'), f"Rent {end.strftime('%B')}")),
        (lambda t: t['desc'].startswith('ZAPPAY TO '), lambda t: (t['desc'][10:].title(), g.choice(trades))),
        (lambda t: t['desc'].endswith(' PREM'), lambda t: (prof['ins_co'].title(), f"Policy {g.randrange(100000, 999999)}")),
        (lambda t: t['desc'] == f"{prof['water']} BILLPAY", lambda t: (prof['water'].title().replace(' Of ', ' of ').replace('Util', 'Utilities'), f"Acct {g.randrange(10000, 99999)}-{g.randrange(10, 99)}")),
    ]
    for match, make in rules:
        if len(have) >= want:
            break
        for t in tx:
            if t['kind'] != 'check' and t['amt'] < 0 and match(t):
                t['payee'], t['memo'] = make(t)
                t['kind'], t['desc'], t['det'] = 'check', 'CHECK', ''
                have.append(t)
                break
    pool = g.sample(CHECK_PAYEES, len(CHECK_PAYEES))
    surnames = [x for x in SURNAMES if x.upper() != case['borrower']['last'].upper()]
    for t in have:
        if 'payee' not in t:
            fits = [x for x in pool if x[2] >= -t['amt']] or [x for x in CHECK_PAYEES if x[2] >= -t['amt']] or CHECK_PAYEES[:1]
            pat, memos, _cap = fits[0]
            if pat in [x[0] for x in pool]:
                pool = [x for x in pool if x[0] != pat]
            t['payee'] = pat.format(s=g.choice(surnames), f=g.choice(FIRST + MORE_FIRST), t=g.choice(TOWNS))
            t['memo'] = g.choice(memos)
        t['written'] = (t['date'] - timedelta(days=g.randrange(1, 7))).isoformat()
        t['words'] = _words(-t['amt'])


def bank_statement(case, rng, spec):
    ai = spec.get('account', 0)
    k = spec.get('month', 0)
    a = case['accounts'][ai]
    prof = _acct_profile(case, ai)
    start, end = _month_bounds(case, k)
    opening, closing, tx = account_month(case, ai, k)
    images = bool(spec.get('check_images')) and a['kind'] == 'Checking'  # a page of check fronts after the activity
    if images:
        _check_details(case, ai, k, tx, end)
    cnum = prof['check_base'] - 7 * k
    bal = opening
    daily = {}
    for t in tx:
        if t['kind'] == 'check':
            t['check_no'] = str(cnum)
            cnum += rng.choice([1, 1, 1, 2])
            t['desc'] = f"CHECK # {t['check_no']}"
        bal = _m(bal + t['amt'])
        t['bal'] = bal
        daily[t['date']] = bal
        t['date'] = t['date'].isoformat()
    deps = [t for t in tx if t['amt'] > 0]
    wds = [t for t in tx if t['amt'] < 0 and t['kind'] != 'check']
    checks = [t for t in tx if t['kind'] == 'check']
    names = _holder_names(case, a)
    other = None
    pair = _paired_savings(case, ai)
    if pair is not None:
        o_open, o_close, o_tx = account_month(case, pair, k)
        other = {'kind': case['accounts'][pair]['kind'], 'number': case['accounts'][pair]['number'], 'opening': o_open, 'closing': o_close,
                 'deposits': _m(sum(t['amt'] for t in o_tx if t['amt'] > 0)), 'withdrawals': _m(-sum(t['amt'] for t in o_tx if t['amt'] < 0))}
    dividends_ytd = 0.0
    if a['kind'] == 'Savings':
        for m in range(k, k + 12):
            s, _e = _month_bounds(case, m)
            if s.year != end.year:
                break
            dividends_ytd += sum(t['amt'] for t in account_month(case, ai, m)[2] if t['kind'] == 'int')
    return {
        'title': None, 'account': a, 'kind': a['kind'], 'names': names, 'address': case['borrower']['address'],
        'start': start.isoformat(), 'end': end.isoformat(), 'days': (end - start).days + 1,
        'opening': opening, 'closing': closing, 'tx': tx, 'deposits': deps, 'withdrawals': wds, 'checks': checks,
        'dep_total': _m(sum(t['amt'] for t in deps)), 'wd_total': _m(-sum(t['amt'] for t in wds)), 'chk_total': _m(-sum(t['amt'] for t in checks)),
        'daily': [(d.isoformat(), b) for d, b in sorted(daily.items())],
        'interest': _m(sum(t['amt'] for t in tx if t['kind'] == 'int')), 'dividends_ytd': _m(dividends_ytd), 'apy': prof['apy'],
        'avg_balance': _m(sum(daily.get(start + timedelta(days=i), 0) for i in range(0)) or (opening + closing) / 2),
        'min_balance': _m(min([opening] + [t['bal'] for t in tx])),
        'customer_no': prof['customer_no'], 'member_no': prof['member_no'], 'other': other, 'card_last4': prof['card_last4'],
        'check_images': images, 'routing': a['routing'],
        'blank_back': rng.random() < 0.35,
        'stmt_code': f"{rng.randrange(100, 999)} {rng.choice('ABCDEFGHJK')}{rng.randrange(10, 99)} {rng.randrange(1000, 9999)}",
        'branch_phone': f"1-800-555-{rng.randrange(1000, 9999)}",
        'message': rng.choice([
            'Protect yourself from fraud. We will never call, text or email you to ask for your password, PIN or one-time passcode. If someone contacts you claiming to be from the bank and asks for this information, hang up and call the number on the back of your card.',
            'Your account terms are changing. Beginning next month, the fee for a paper statement will be $3.00 per statement cycle unless you enroll in electronic statements. All other terms of your account remain the same.',
            'Overdraft protection can help you avoid declined transactions. Link a savings account to your checking account at any branch or through online banking. Transfers made for overdraft protection are free of charge.',
            'Our branches will be closed on federal holidays. Deposits made on a holiday will be processed on the next business day. Online and mobile banking remain available.']),
        'key': {'account_holder': names[0], 'bank': a['bank'], 'account_number': a['number'],
                'period_end': end.strftime('%m/%d/%Y'), 'closing_balance': _money(closing, '$')},
    }


# ---------------------------------------------------------------- credit history and letters of explanation

LOE_TOPICS = ['credit_inquiry', 'large_deposit', 'employment_gap', 'late_payment', 'address_change']


def loe_topics(case):
    g = _r(case['seed'], 'loe-topics')
    pool = list(LOE_TOPICS)
    if case['kind'] != 'loan':
        return pool[:3]
    hired = ISO(case['borrower']['jobs'][0]['hired'])
    if (ISO(case['applied']) - hired).days > 3 * 365 and g.random() < 0.7:
        pool.remove('employment_gap')
    g.shuffle(pool)
    return pool[:3]


def _large_deposit(case):
    if case['kind'] != 'loan' or 'large_deposit' not in loe_topics(case):
        return None
    g = _r(case['seed'], 'large-dep')
    ai = next(i for i, a in enumerate(case['accounts']) if a['kind'] == 'Checking') if any(a['kind'] == 'Checking' for a in case['accounts']) else 0
    k = g.randint(0, 1)
    start, end = _month_bounds(case, k)
    d = start + timedelta(days=g.randrange(3, (end - start).days - 2))
    src = g.choice(['tax', 'vehicle', 'bonus', 'reimb', 'furniture'])
    amt = {'tax': g.uniform(2400, 6800), 'vehicle': g.choice([4500, 5200, 6800, 7900, 9400]), 'bonus': g.uniform(3000, 9000),
           'reimb': g.uniform(2200, 5400), 'furniture': g.choice([2600, 3150, 4200])}[src]
    desc, det = {'tax': ('WM DEPT REVENUE TAX REFUND', 'PPD ID: 9746000412'), 'vehicle': ('BRANCH DEPOSIT', 'TELLER 04'),
                 'bonus': ('MOBILE DEPOSIT', f'REF #{g.randrange(10 ** 8, 10 ** 9)}'), 'reimb': ('MOBILE DEPOSIT', f'REF #{g.randrange(10 ** 8, 10 ** 9)}'),
                 'furniture': ('ZAPPAY FROM ' + f'{g.choice(FIRST).upper()} {g.choice(SURNAMES).upper()}', f'CONF# {g.randrange(10 ** 7, 10 ** 8)}')}[src]
    buyer = f'{g.choice(FIRST + MORE_FIRST)} {g.choice(SURNAMES)}'
    return {'account': ai, 'month': k, 'date': d.isoformat(), 'amount': _m(amt), 'desc': desc, 'det': det, 'source': src, 'buyer': buyer,
            'vehicle': f"{g.randrange(2008, 2018)} {g.choice(['pickup truck', 'sedan', 'motorcycle', 'utility trailer', 'fishing boat'])}"}


CREDITOR_FORMS = {
    'revolving': ['{s} BANK CARD SVCS', '{T} SAVINGS VISA', '{s} FINANCIAL CARD', 'NORTHSTAR CARD SERVICES', 'HARBORLINE BANK CARD', '{s} RETAIL CARD/HOMEWORKS'],
    'auto': ['{T} AUTO FINANCE', '{s} MOTOR CREDIT', '{T} FEDERAL CREDIT UNION'],
    'student': ['{s} EDUCATION LOAN SVCG', 'STUDENT LN SVC/{s}', 'DEPT OF ED/{s} SERVICING'],
    'installment': ['{s} CONSUMER FINANCE', '{T} FURNITURE CREDIT', '{s} PERSONAL LOANS'],
    'mortgage': ['{T} HOME LOAN SERVICING', '{s} MORTGAGE SVCG'],
}


def credit_history(case):
    """Tradelines, inquiries and score factors for the borrowers, seeded by the case."""
    g = _r(case['seed'], 'credit')
    applied = ISO(case['applied'])
    report_date = applied - timedelta(days=g.randrange(0, 4))
    topics = loe_topics(case)
    co = case['co_borrower']
    trades = []
    n = g.randint(8, 30)
    kinds = ['revolving'] * 6 + ['auto'] * 2 + ['student'] * 3 + ['installment', 'mortgage']
    late_done = False
    for i in range(n):
        kind = g.choice(kinds)
        if kind == 'mortgage':
            if late_done is None or any(t['kind'] == 'mortgage' for t in trades) or g.random() < 0.6:
                kind = 'revolving'
        cred = g.choice(CREDITOR_FORMS[kind]).format(s=g.choice(SURNAMES).upper(), T=g.choice(TOWNS).upper())
        opened = report_date - timedelta(days=g.randrange(120, 4500))
        closed = g.random() < 0.3
        ecoa = 'I'
        if co:
            ecoa = g.choice(['I', 'I', 'J', 'C'])
        whose = 'borrower' if ecoa in ('I', 'J') else 'co_borrower'
        if kind == 'revolving':
            limit = g.choice([500, 1000, 1500, 2500, 3000, 5000, 7500, 10000, 15000, 22000])
            bal = 0 if closed or g.random() < 0.3 else int(limit * g.uniform(0.02, 0.6))
            pmt = 0 if not bal else max(25, int(bal * 0.025))
            high = int(limit * g.uniform(0.1, 0.9)) if g.random() < 0.8 else limit
            terms, typ = 'REV', 'REVOLVING'
        else:
            high = {'auto': g.randrange(12000, 42000), 'student': g.randrange(3500, 28000), 'installment': g.randrange(1500, 9000),
                    'mortgage': g.randrange(90000, 260000)}[kind]
            months = {'auto': g.choice([48, 60, 72]), 'student': 120, 'installment': g.choice([12, 24, 36]), 'mortgage': 360}[kind]
            elapsed = (report_date - opened).days // 30
            if elapsed >= months:
                closed = True
            frac = max(0.0, 1 - elapsed / months)
            bal = 0 if closed else int(high * frac * g.uniform(0.85, 1.0))
            pmt = 0 if closed else int(high / months * (1.25 if kind != 'student' else 1.1))
            limit = None
            terms, typ = f'{months}M', {'auto': 'AUTO LOAN', 'student': 'EDUCATIONAL', 'installment': 'INSTALLMENT', 'mortgage': 'CONVENTIONAL RE'}[kind]
            if kind == 'mortgage':
                closed = True
                bal = 0
                pmt = 0
        high = max(high, bal)
        months_rep = min(24, max(1, (report_date - opened).days // 30))
        hist = ['C'] * months_rep + [' '] * (24 - months_rep)
        lates = [0, 0, 0]
        late_month = None
        if not late_done and 'late_payment' in topics and kind in ('revolving', 'auto', 'student') and months_rep >= 14 and not closed and whose == 'borrower':
            pos = g.randrange(5, min(months_rep, 22))
            hist[pos] = '1'
            lates[0] = 1
            late_done = True
            m = report_date.replace(day=1)
            for _ in range(pos + 1):
                m = (m - timedelta(days=1)).replace(day=1)
            late_month = m.isoformat()
        repos = [g.random() < 0.92 for _ in range(3)]
        if not any(repos):
            repos[0] = True
        if closed:
            span = max(31, (report_date - opened).days - 31)
            reported = opened + timedelta(days=min(span, g.randrange(30, max(31, span))))
        else:
            reported = report_date.replace(day=1) - timedelta(days=g.randrange(1, 40))
        trades.append({'creditor': cred, 'kind': kind, 'type': typ, 'terms': terms, 'ecoa': ecoa, 'whose': whose,
                       'acct': 'XXXX' + f'{g.randrange(1000, 9999)}', 'opened': opened.isoformat(), 'reported': reported.isoformat(),
                       'last_active': (reported - timedelta(days=g.randrange(0, 40))).isoformat(),
                       'high': high, 'limit': limit, 'balance': bal, 'payment': pmt, 'past_due': 0, 'closed': closed,
                       'status': 'PAID/CLOSED' if closed else ('CUR WAS 30' if lates[0] else 'CURRENT'),
                       'hist': ''.join(hist), 'lates': lates, 'late_month': late_month, 'repos': repos})
    if 'late_payment' in topics and not late_done:  # make sure a late exists for the letter
        t = next((t for t in trades if not t['closed']), trades[0])
        pos = 8
        h = list(t['hist'].replace(' ', 'C'))
        h[pos] = '1'
        t.update(hist=''.join(h), lates=[1, 0, 0], status='CUR WAS 30', closed=False, whose='borrower', ecoa='I' if t['ecoa'] == 'C' else t['ecoa'])
        m = report_date.replace(day=1)
        for _ in range(pos + 1):
            m = (m - timedelta(days=1)).replace(day=1)
        t['late_month'] = m.isoformat()
    trades.sort(key=lambda t: (t['closed'], t['kind'] != 'mortgage', t['creditor']))
    inquiries = [{'date': report_date.isoformat(), 'name': case['lender']['name'].upper(), 'type': 'MORTGAGE', 'repos': 'XP/TU/EQ' and [True, True, True], 'own': True}]
    n_inq = g.randint(2, 4) if 'credit_inquiry' in topics else g.randint(0, 3)
    inq_kinds = [('AUTO', '{T} AUTO FINANCE'), ('CREDIT CARD', '{s} BANK CARD SVCS'), ('MORTGAGE', '{s} HOME LENDING'),
                 ('UTILITY', '{T} POWER & LIGHT'), ('RETAIL', '{s} FURNITURE CREDIT'), ('CELLULAR', 'TOWERLINK MOBILE')]
    for _ in range(n_inq):
        typ, f = g.choice(inq_kinds)
        inquiries.append({'date': (report_date - timedelta(days=g.randrange(12, 115))).isoformat(),
                          'name': f.format(s=g.choice(SURNAMES).upper(), T=g.choice(TOWNS).upper()), 'type': typ,
                          'repos': [g.random() < 0.6, g.random() < 0.6, True], 'own': False,
                          'outcome': g.choice(['opened', 'shopping', 'declined', 'unknown'])})
    inquiries.sort(key=lambda x: x['date'], reverse=True)
    late = next((t for t in trades if t['late_month']), None)
    return {'report_date': report_date.isoformat(), 'trades': trades, 'inquiries': inquiries, 'late': late,
            'report_no': f"{g.randrange(10, 99)}{g.randrange(1000000, 9999999)}", 'order_no': f'{g.randrange(100000, 999999)}'}


SCORE_FACTORS = [
    ('010', 'Proportion of balances to credit limits on bank/national revolving or other revolving accounts is too high'),
    ('014', 'Length of time accounts have been established'),
    ('008', 'Too many inquiries last 12 months'),
    ('005', 'Too many accounts with balances'),
    ('018', 'Number of accounts with delinquency'),
    ('013', 'Time since delinquency is too recent or unknown'),
    ('032', 'Lack of recent installment loan information'),
    ('004', 'Lack of recent bank/national revolving information'),
    ('012', 'Length of time revolving accounts have been established'),
    ('003', 'Proportion of loan balances to loan amounts is too high'),
    ('030', 'Time since most recent account opening is too short'),
]

REPOS = [('XR', 'XPEDIA CONSUMER REPOSITORY', 'Classic Risk Model 2'), ('TN', 'TRANSNATIONAL CREDIT DATA', 'Classic Risk Model 4'),
         ('EQ', 'EQUILINE INFORMATION SVCS', 'Classic Risk Model 5')]


def credit_report(case, rng, spec):
    h = credit_history(case)
    co = case['co_borrower']
    people = [('borrower', case['borrower'])] + ([('co_borrower', co)] if co else [])
    trades = h['trades']
    open_t = [t for t in trades if not t['closed']]
    summary = {
        'count': len(trades), 'open': len(open_t), 'closed': len(trades) - len(open_t),
        'rev_bal': sum(t['balance'] for t in open_t if t['kind'] == 'revolving'),
        'rev_limit': sum(t['limit'] or 0 for t in open_t if t['kind'] == 'revolving'),
        'inst_bal': sum(t['balance'] for t in open_t if t['kind'] != 'revolving'),
        'payments': sum(t['payment'] for t in open_t), 'past_due': 0,
        'lates': [sum(t['lates'][i] for t in trades) for i in range(3)],
        'oldest': min(t['opened'] for t in trades), 'derog': 0,
    }
    summary['util'] = round(100 * summary['rev_bal'] / summary['rev_limit']) if summary['rev_limit'] else 0
    factors = {}
    for who, _p in people:
        g = _r(case['seed'], 'factors', who)
        pool = list(SCORE_FACTORS)
        if not h['late'] or h['late']['whose'] != who:
            pool = [f for f in pool if f[0] not in ('018', '013')]
        factors[who] = [g.sample(pool, 4) for _ in range(3)]
    prev = []
    for who, p in people:
        g = _r(case['seed'], 'prev-addr', who)
        prev.append(address(g))
    name = f"{case['borrower']['last'].upper()}, {case['borrower']['first'].upper()} {case['borrower']['middle']}"
    b = case['borrower']
    return {
        'title': None, 'people': people, 'h': h, 'trades': trades, 'inquiries': h['inquiries'], 'summary': summary, 'factors': factors,
        'repos': REPOS, 'prev_addr': prev, 'report_date': h['report_date'], 'report_no': h['report_no'],
        'order_no': h['order_no'], 'requested_by': case['lender']['processor'],
        'price': _m(rng.choice([42.5, 58.0, 64.75, 71.9, 89.0]) * len(people)),
        'key': {'borrower_name': f"{b['first'].upper()} {b['middle']} {b['last'].upper()}", 'report_number': h['report_no'],
                'report_date': ISO(h['report_date']).strftime('%m/%d/%Y'), 'bureau': case['bureau']['name'],
                'loan_number': case['loan']['number']},
    }


# ---------------------------------------------------------------- gift letter

def gift_letter(case, rng, spec):
    gft = case['gift']
    if gft is None:
        raise ValueError('gift_letter needs a loan case with a gift (case.gift is None)')
    d = gft['donor']
    ap = ISO(case['applied'])
    transfer = ap + timedelta(days=rng.randrange(4, 22))
    already = rng.random() < 0.4
    signed = transfer + timedelta(days=rng.randrange(0, 4)) if already else transfer - timedelta(days=rng.randrange(1, 8))
    g = _r(case['seed'], 'gift-bank')
    donor_bank = f"{g.choice(TOWNS)} {g.choice(['Savings Bank', 'Federal Credit Union', 'National Bank', 'Trust Company'])}"
    borrowers = [case['borrower']['name']] + ([case['co_borrower']['name']] if case['co_borrower'] else [])
    return {
        'title': None, 'donor': d, 'donor_name': d['name'], 'relationship': gft['relationship'], 'amount': gft['amount'],
        'donor_address': gft['donor_address'], 'borrowers': borrowers, 'transfer': transfer.isoformat(), 'signed': signed.isoformat(),
        'donor_bank': donor_bank, 'donor_acct': f'{g.randrange(1000, 9999)}', 'method': rng.choice(['Wire transfer to title company', 'Cashier\'s check', 'Transfer to borrower\'s account']),
        'already': already,
        'key': {'donor_name': d['name'], 'borrower_name': case['borrower']['name'], 'gift_amount': _money(gft['amount'], '$'),
                'relationship': gft['relationship'], 'loan_number': case['loan']['number']},
    }


# ---------------------------------------------------------------- letter of explanation

def letter_of_explanation(case, rng, spec):
    k = spec.get('topic', 0)
    topic = loe_topics(case)[k]
    b = case['borrower']
    co = case['co_borrower']
    ap = ISO(case['applied'])
    g = _r(case['seed'], 'loe', k)
    when = ap + timedelta(days=g.randrange(3, 18) + 2 * k)
    chk = next((a for a in case['accounts'] if a['kind'] == 'Checking'), case['accounts'][0])
    hist = credit_history(case)
    paras = []
    subject = {'credit_inquiry': 'Letter of explanation for credit inquiries', 'large_deposit': 'Letter of explanation for large deposit',
               'employment_gap': 'Letter of explanation for gap in employment', 'late_payment': 'Letter of explanation for late payment',
               'address_change': 'Letter of explanation for address history'}[topic]
    if topic == 'credit_inquiry':
        inqs = [i for i in hist['inquiries'] if not i['own']]
        if not inqs:
            inqs = [{'date': (ap - timedelta(days=40)).isoformat(), 'name': 'TOWERLINK MOBILE', 'type': 'CELLULAR', 'outcome': 'opened'}]
        paras.append(f"I am writing to explain the recent credit inquiries that appear on my credit report dated {ISO(hist['report_date']).strftime('%m/%d/%Y')}.")
        lines = []
        for i in inqs:
            why = {'AUTO': 'I was shopping for a replacement vehicle and the dealership ran my credit. I decided not to buy and no loan was opened.',
                   'CREDIT CARD': 'I applied for a credit card to earn rewards on travel. ' + ('The card was opened with a small limit and it currently has no balance.' if i.get('outcome') == 'opened' else 'The application was not approved and no account was opened.'),
                   'MORTGAGE': 'I spoke with another lender to compare rates before choosing your company. No loan was taken with them.',
                   'UTILITY': 'This was the electric company checking my credit when I set up service.',
                   'RETAIL': 'I was offered store financing when buying furniture but I paid with my debit card instead. No account was opened.',
                   'CELLULAR': 'This was my phone carrier when I upgraded my phone and added a line. It is not a loan.'}[i['type']]
            lines.append((ISO(i['date']).strftime('%m/%d/%Y'), i['name'].title(), why))
        paras.append('LIST')
        paras.append('I have not taken on any new debt other than what is shown on my credit report, and I do not plan to open any new credit before closing.')
        extra = {'items': lines}
    elif topic == 'large_deposit':
        ld = _large_deposit(case) or {'date': (ap - timedelta(days=20)).isoformat(), 'amount': 3200.0, 'source': 'tax', 'buyer': '', 'vehicle': ''}
        amt = _money(ld['amount'], '$')
        d = ISO(ld['date']).strftime('%m/%d/%Y')
        src = {'tax': f"was my state income tax refund for last year. It was deposited directly by the WM Department of Revenue. A copy of my return is enclosed.",
               'vehicle': f"came from the sale of my {ld['vehicle']} to {ld['buyer']}. They paid me with a cashier's check, which I deposited at the branch. A copy of the bill of sale and the title transfer are enclosed.",
               'bonus': f"was an annual performance bonus from my employer, {b['jobs'][0]['employer']}. It was paid as a separate check, which I deposited with my phone. The bonus is shown on the attached pay stub.",
               'reimb': f"was a reimbursement from my employer, {b['jobs'][0]['employer']}, for work travel expenses I had paid on my own card. A copy of the expense report is enclosed.",
               'furniture': f"was payment from {ld['buyer']} for a dining set and other furniture I sold before the move. They sent it through a payment app."}[ld['source']]
        paras.append(f"You asked me to explain the deposit of {amt} on {d} into my checking account ending in {chk['number'][-4:]} at {chk['bank']}.")
        paras.append(f"This deposit {src}")
        paras.append('These funds are not a loan and I do not have to pay them back. No one with an interest in the sale of the property provided them.')
        extra = {'amount': amt}
    elif topic == 'employment_gap':
        j = b['jobs'][0]
        hired = ISO(j['hired'])
        gap_start = hired - timedelta(days=g.randrange(45, 200))
        prev_emp = f"{g.choice(SURNAMES)} {g.choice(['Distribution', 'Manufacturing Co.', 'Services LLC', 'Health Partners', 'Logistics'])}"
        reason = g.choice([f'my position at {prev_emp} was eliminated when the company closed its {g.choice(TOWNS)} location',
                           f'I left {prev_emp} to care for a family member who was recovering from surgery',
                           f'I completed my contract at {prev_emp} and took time to finish a certification course',
                           f'my family relocated and I resigned from {prev_emp} before the move'])
        paras.append(f"I am writing to explain the gap in my employment history between {gap_start.strftime('%B %Y')} and {hired.strftime('%B %Y')}.")
        paras.append(f"During that time {reason}. I looked for work in my field the whole time and received unemployment benefits for part of the period.")
        paras.append(f"On {hired.strftime('%m/%d/%Y')} I started as {j['title']} with {j['employer']}, where I am still employed full time. I do not expect any interruption in my employment.")
        extra = {}
    elif topic == 'late_payment':
        t = hist['late'] or hist['trades'][0]
        lm = ISO(t['late_month']) if t.get('late_month') else ap - timedelta(days=200)
        why = g.choice(['I changed banks and the automatic payment did not move over to the new account. I did not notice until the next statement arrived',
                        'I was traveling for a family emergency and missed the due date by a few days',
                        'the creditor changed its payment address and my mailed payment arrived late',
                        'I was in the hospital for a short stay and the payment was not made on time'])
        paras.append(f"My credit report shows one 30-day late payment on my {t['creditor'].title()} account ending in {t['acct'][-4:]} in {lm.strftime('%B %Y')}.")
        paras.append(f"This happened because {why}. As soon as I found out, I paid the past-due amount in full and set up automatic payments.")
        paras.append('This was an isolated event. Every payment on this account and my other accounts since then has been on time, as the credit report shows.')
        extra = {}
    else:
        pg = _r(case['seed'], 'prev-addr', 'borrower')
        prev = address(pg)
        moved = ap - timedelta(days=g.randrange(90, 600))
        paras.append(f"My credit report shows a previous address at {prev['street']}, {prev['town']}, {prev['state']} {prev['zip']}.")
        paras.append(f"I lived at that address until {moved.strftime('%B %Y')}, when I moved to {b['address']['street']}, {b['address']['town']}, {b['address']['state']} {b['address']['zip']}. "
                     f"I rent my current home{' with ' + co['first'] if co else ''} and pay rent on time each month.")
        paras.append('Any mail or accounts that still show the old address are mine. I have updated my address with my bank, my employer and my creditors.')
        extra = {}
    signers = [b] + ([co] if co and g.random() < 0.6 else [])
    return {'title': None, 'topic': topic, 'subject': subject, 'paras': paras, 'extra': extra, 'date': when.isoformat(), 'signers': signers,
            'lender': case['lender'], 'loan_number': case['loan']['number'],
            'key': {'subject': f'Re: {subject}', 'borrower_name': b['name'], 'loan_number': case['loan']['number'], 'date': when.strftime('%B %-d, %Y')}}


RECORDS = {'pay_stub': pay_stub, 'bank_statement': bank_statement, 'credit_report': credit_report, 'gift_letter': gift_letter,
           'letter_of_explanation': letter_of_explanation}
