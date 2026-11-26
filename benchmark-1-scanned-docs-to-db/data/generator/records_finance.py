"""Finance area: Form W-2 and brokerage account statements. GENERATORS = {type: fn(rng, n) -> (truth, extra)}.
Values are internally consistent (W-2 boxes follow the payroll rules, statement values sum), so the look-alike
numbers printed beside each real one differ for real-world reasons, not at random."""
from datetime import date, timedelta
from decimal import Decimal

from records import FIRST, SURNAMES, TOWNS, company, day, lookalike_id, money, person, street

# ---------------------------------------------------------------- W-2
SS_WAGE_BASE = {2023: 160200, 2024: 168600, 2025: 176100}
EIN_PREFIXES = ['01', '04', '06', '13', '16', '20', '22', '26', '31', '35', '38', '41', '46', '52', '58', '61', '65', '72',
                '75', '81', '84', '87', '91', '95', '98']
WORK_STATES = ['WM', 'WM', 'WM', 'WM', 'OH', 'PA', 'NY', 'GA', 'MN', 'OR', 'VA', 'WI']
EMPLOYER_KINDS = ['Utility District', 'School District', 'Regional Medical Center', 'Manufacturing Co.', 'Credit Union',
                  'Logistics Inc.', 'Dental Group PC', 'Family Restaurants LLC', 'Grill & Taproom', 'Public Library',
                  'Engineering Associates', 'Tool & Die Inc.']
TIPPED = ('Family Restaurants LLC', 'Grill & Taproom')
LOCALITIES = ['CITY OF {t}', '{t} SCH DIST', '{t} TWP', 'RITA {t}']


def ssn(rng):
    """Fictional SSN: area 9xx or 000 is never issued as an SSN."""
    area = f'9{rng.randrange(0, 100):02d}' if rng.random() < 0.8 else '000'
    return f'{area}-{rng.randrange(1, 100):02d}-{rng.randrange(1, 10000):04d}'


def w2(rng, n=None):
    year = rng.choice([2023, 2024, 2025])
    kind = rng.choice(EMPLOYER_KINDS)
    if rng.random() < 0.3:
        employer, kind = company(rng, rng.choice(['industrial', 'software', 'lab', 'fleet'])), None
    else:
        employer = rng.choice([f'{rng.choice(TOWNS)} {kind}', f'{rng.choice(SURNAMES)} {kind}'])
    tipped = kind in TIPPED
    gross = money(rng.choice([rng.uniform(24000, 62000), rng.uniform(52000, 118000), rng.uniform(150000, 196000)]))
    s125 = money(rng.uniform(600, 5200)) if rng.random() < 0.7 else money(0)      # pre-tax health: out of boxes 1, 3, 5
    pct = rng.choice([0, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10]) if rng.random() < 0.9 else 0
    k401 = min(money(gross * Decimal(str(pct))), Decimal(23000)) if pct else money(0)  # out of box 1 only
    if not k401:
        k401 = money(rng.uniform(800, 4000))  # always some deferral, so box 1 never equals box 5
    tips = money(rng.uniform(3000, 16000)) if tipped else money(0)
    base = gross - s125
    medicare_wages = base + tips
    ss_wages = min(base, Decimal(SS_WAGE_BASE[year]) - tips)
    wages = base + tips - k401
    ss_tax = money((ss_wages + tips) * Decimal('0.062'))
    medicare_tax = money(medicare_wages * Decimal('0.0145'))
    fed = money(wages * Decimal(str(rng.uniform(0.055, 0.17))))
    state = rng.choice(WORK_STATES)
    state_wages = wages if rng.random() < 0.8 else wages + money(rng.uniform(120, 1400))  # e.g. state taxes the HSA
    state_tax = money(state_wages * Decimal(str(rng.uniform(0.022, 0.058))))
    first, last, mid = rng.choice(FIRST), rng.choice(SURNAMES), rng.choice('ABCDEFGHJKLMNPRSTW')
    ein = f'{rng.choice(EIN_PREFIXES)}-{rng.randrange(1000000, 9999999)}'
    truth = {'tax_year': year, 'employer_name': employer, 'employer_ein': ein, 'employee_name': f'{first} {mid} {last}',
             'employee_ssn': ssn(rng), 'wages_tips_compensation': float(wages), 'federal_income_tax_withheld': float(fed),
             'social_security_wages': float(ss_wages), 'social_security_tax_withheld': float(ss_tax),
             'medicare_wages': float(medicare_wages), 'medicare_tax_withheld': float(medicare_tax), 'state': state,
             'state_wages': float(state_wages), 'state_income_tax': float(state_tax)}
    box12 = [('D', float(k401))]
    if s125 or rng.random() < 0.5:
        box12.append(('DD', float(money(rng.uniform(4200, 21500)))))
    if rng.random() < 0.45:
        box12.append(('C', float(money(rng.uniform(18, 420)))))
    if rng.random() < 0.3:
        box12.append(('W', float(money(rng.uniform(500, 4150)))))
    box12 = box12[:4]
    rng.shuffle(box12)
    box12.sort(key=lambda c: len(c[0]))  # payroll systems print single-letter codes first
    box14 = rng.choice([[('SDI', float(money(medicare_wages * Decimal('0.011'))))], [('S125', float(s125))] if s125 else [],
                        [('UNION DUES', float(money(rng.uniform(240, 1100))))], [('NJFLI', float(money(rng.uniform(40, 120)))),
                                                                                 ('SDI', float(money(rng.uniform(120, 600))))]])
    town = rng.choice(TOWNS)
    local = None
    if rng.random() < 0.45:
        lw = wages if rng.random() < 0.5 else medicare_wages
        local = {'wages': float(lw), 'tax': float(money(lw * Decimal(str(rng.uniform(0.01, 0.025))))),
                 'name': rng.choice(LOCALITIES).format(t=town.upper())[:16]}
    second_state = None
    if state != 'WM' and rng.random() < 0.5:  # lives in WM, works in another state: a second, smaller state line
        sw = money(Decimal(str(wages)) * Decimal(str(rng.uniform(0.04, 0.3))))
        second_state = {'state': 'WM', 'id': lookalike_id(rng, '999-99999-9'), 'wages': float(sw),
                        'tax': float(money(sw * Decimal('0.031')))}
    digits = ein.replace('-', '')
    extra = {'employer_street': street(rng).upper(), 'employer_town': rng.choice(TOWNS).upper(), 'employer_zip': f'{rng.randrange(10000, 99999)}',
             'employee_street': street(rng).upper(), 'employee_town': town.upper(), 'employee_zip': f'{rng.randrange(10000, 99999)}',
             'first': f'{first} {mid}', 'last': last,
             'control_number': lookalike_id(rng, rng.choice(['9999-99#9#9#', '99#9#9 ELECTR', 'A#9#9#9'])),
             'state_id': rng.choice([digits[:-1] + '900', digits[1:] + '0', lookalike_id(rng, '999-99999-9')]),
             'box12': box12, 'box14': box14, 'tips': float(tips), 'local': local, 'second_state': second_state,
             'retirement_plan': True, 'gross': float(gross), 'k401': float(k401),
             'dept': lookalike_id(rng, '99#9'), 'file_no': lookalike_id(rng, '9#9#9#')}
    return truth, extra


# ---------------------------------------------------------------- account statement
FIRM_FORMS = ['{s} Securities', '{s} & {s2} Brokerage', '{t} Savings Bank', '{s} Investment Services', '{t} Trust Company',
              '{s} Capital Markets', 'First {t} Brokerage', '{s}-{s2} Wealth Management']
INDUSTRY = ['Industries', 'Holdings', 'Pharmaceuticals', 'Semiconductor', 'Railway', 'Foods', 'Energy', 'Bancorp',
            'Software', 'Materials', 'Aerospace', 'Water Works', 'Retail Group', 'Communications']
FUND_KINDS = ['Total Mkt Idx Adm', 'Intl Growth Fd Cl I', 'Short-Term Bond Fd Inv', 'Dividend Income Fd A', 'Mid Cap Value Fd I',
              'Balanced Fd Investor', 'Inflation Prot Sec Fd', 'Small Cap Index Instl']
ETF_KINDS = ['S&P 500 ETF', 'Aggregate Bond ETF', 'Emerging Mkts ETF', 'Real Estate ETF', 'Dividend Growth ETF', 'Treasury 1-3 Yr ETF']
GROUPS = {'equity': 'Equities', 'etf': 'Exchange-Traded Funds', 'fund': 'Mutual Funds', 'bond': 'Fixed Income'}


def cusip(rng):
    """9-character CUSIP with a valid check digit (issuer 6, issue 2, check 1)."""
    body = lookalike_id(rng, rng.choice(['9#9##9', '99#9#9', '9#99#9'])) + rng.choice(['10', '20', '30', '40', '88', 'AB', 'GA', '5L'])
    total = 0
    for i, c in enumerate(body):
        v = int(c) if c.isdigit() else ord(c) - 55
        if i % 2:
            v *= 2
        total += v // 10 + v % 10
    return body + str((10 - total % 10) % 10)


def ticker(rng, n):
    return ''.join(rng.choice('ABCDEFGHJKMNPRSTUVWXYZ') for _ in range(n))


def holding(rng, kind):
    s = rng.choice(SURNAMES)
    mat = None
    if kind == 'equity':
        q = Decimal(rng.choice([rng.randrange(5, 120), rng.randrange(100, 2500, 5)]))
        p = money(rng.choice([rng.uniform(4, 60), rng.uniform(60, 420)]))
        desc, sym = f'{s} {rng.choice(INDUSTRY)} Inc Com', ticker(rng, rng.choice([3, 4]))
        mv = money(q * p)
    elif kind == 'etf':
        q = Decimal(rng.randrange(10, 900))
        p = money(rng.uniform(22, 480))
        desc, sym = f'{rng.choice(SURNAMES)} {rng.choice(ETF_KINDS)}', ticker(rng, rng.choice([3, 4]))
        mv = money(q * p)
    elif kind == 'fund':
        q = Decimal(str(round(rng.uniform(40, 2600), 3)))
        p = money(rng.uniform(9, 140))
        desc, sym = f'{s} {rng.choice(FUND_KINDS)}', ticker(rng, 4) + 'X'
        mv = money(q * p)
    else:  # bond: quantity is face value, price is % of par
        q = Decimal(rng.choice([5000, 10000, 15000, 25000, 50000, 100000]))
        p = Decimal(str(round(rng.uniform(91, 104.5), 3)))
        mat = date(rng.randrange(2026, 2041), rng.randrange(1, 13), rng.choice([1, 15]))
        cpn = rng.choice(['2.250', '3.000', '3.375', '4.000', '4.125', '4.750', '5.000'])
        issuer = rng.choice([f'{rng.choice(TOWNS)} WM GO BDS', f'{s} CORP NT', f'{rng.choice(TOWNS)} WTR & SWR REV', 'US TREAS NT'])
        desc, sym = f'{issuer} {cpn}% {mat:%m/%d/%y}', None
        mv = money(q * p / 100)
    cost = money(mv * Decimal(str(rng.uniform(0.72, 1.18))))
    prior = money(mv * Decimal(str(rng.uniform(0.93, 1.06))))
    yld = Decimal(str(rng.uniform(0.004, 0.048)))
    return {'description': desc, 'symbol': sym, 'cusip': cusip(rng), 'quantity': float(q), 'price': float(p), 'market_value': float(mv),
            '_kind': kind, '_cost': float(cost), '_prior': float(prior), '_income': float(money(mv * yld)),
            '_detail': rng.choice([None, None, f'Acquired {day(rng, date(2014, 1, 2), 3600):%m/%d/%y}', 'Reinvest: Yes', 'Dividend option: Cash',
                                   f'Lot {lookalike_id(rng, "9#9#")}'])
            if kind != 'bond' else f"Moody's {rng.choice(['Aa2', 'A1', 'Aaa', 'A3'])}  S&P {rng.choice(['AA', 'A+', 'AA+', 'A-'])}" + (f"  Callable {date(rng.randrange(2026, mat.year - 2), rng.randrange(1, 13), 1):%m/%d/%y}" if mat.year > 2030 and not desc.startswith('US TREAS') else '  Non-callable')}


def account_statement(rng, n):
    s, s2 = rng.sample(SURNAMES, 2)
    firm = rng.choice(FIRM_FORMS).format(s=s, s2=s2, t=rng.choice(TOWNS))
    kinds = rng.choices(['equity', 'etf', 'fund', 'bond'], [5, 2, 3, 2], k=n)
    order = list(GROUPS)
    held, seen = [], set()
    for k in kinds:
        h = holding(rng, k)
        while h['description'] in seen:  # one position per security, as statements print them
            h = holding(rng, k)
        seen.add(h['description'])
        held.append(h)
    held.sort(key=lambda h: order.index(h['_kind']))
    end_d = date(rng.choice([2024, 2025]), rng.randrange(1, 13), 1)
    quarterly = rng.random() < 0.35
    start = (end_d.replace(month=end_d.month - 2) if end_d.month > 2 else end_d.replace(month=end_d.month + 10, year=end_d.year - 1)) if quarterly else end_d
    nxt = date(end_d.year + (end_d.month == 12), end_d.month % 12 + 1, 1)
    end = nxt - timedelta(days=1)
    cash = money(rng.uniform(150, 24000))
    total_holdings = money(sum(Decimal(str(h['market_value'])) for h in held))
    ending = total_holdings + cash
    deposits = money(rng.choice([0, 0, rng.uniform(200, 9000)]))
    withdrawals = money(rng.choice([0, 0, rng.uniform(100, 6000)]))
    income = money(sum(Decimal(str(h['_income'])) for h in held) / (4 if quarterly else 12))
    change = money(ending * Decimal(str(rng.uniform(-0.05, 0.06))))
    beginning = ending - deposits + withdrawals - income - change
    ytd_begin = money(beginning * Decimal(str(rng.uniform(0.85, 1.05))))
    holder = f'{rng.choice(FIRST)} {rng.choice("ABCDEFGHJKLMNPRSTW")} {rng.choice(SURNAMES)}' if rng.random() < 0.5 else person(rng)
    acct_pattern = rng.choice(['9#9#-#9#9', '#9#-9#9#9#', '9##-9#9#9#'])
    truth = {'institution_name': firm, 'account_holder_name': holder, 'account_number': lookalike_id(rng, acct_pattern),
             'statement_period_start': start.isoformat(), 'statement_period_end': end.isoformat(),
             'beginning_value': float(beginning), 'ending_value': float(ending),
             'holdings': [{k: v for k, v in h.items() if not k.startswith('_')} for h in held]}
    # rows as printed: group headings, holdings (by truth index), group subtotals
    rows = []
    for k in order:
        idx = [i for i, h in enumerate(held) if h['_kind'] == k]
        if idx:
            rows.append({'kind': 'group', 'label': GROUPS[k]})
            rows += [{'kind': 'h', 'i': i} for i in idx]
            rows.append({'kind': 'sub', 'label': f'Total {GROUPS[k]}',
                         'value': float(money(sum(Decimal(str(held[i]['market_value'])) for i in idx))),
                         'cost': float(money(sum(Decimal(str(held[i]['_cost'])) for i in idx))),
                         'income': float(money(sum(Decimal(str(held[i]['_income'])) for i in idx)))})
    alloc = {GROUPS[k]: float(money(sum(Decimal(str(h['market_value'])) for h in held if h['_kind'] == k) / ending * 100))
             for k in order if any(h['_kind'] == k for h in held)}
    alloc['Cash & Sweep'] = float(money(cash / ending * 100))
    alloc_value = {GROUPS[k]: float(money(sum(Decimal(str(h['market_value'])) for h in held if h['_kind'] == k)))
                   for k in order if any(h['_kind'] == k for h in held)}
    alloc_value['Cash & Sweep'] = float(cash)
    linked_end = money(rng.uniform(800, 60000))
    extra = {'holdings': held, 'rows': rows, 'cash': float(cash), 'total_holdings': float(total_holdings),
             'deposits': float(deposits), 'withdrawals': float(withdrawals), 'income': float(income), 'change': float(change),
             'ytd_begin': float(ytd_begin), 'ytd_income': float(money(income * Decimal(str(rng.uniform(1.6, 9))))),
             'ytd_deposits': float(money(deposits + Decimal(str(rng.uniform(0, 12000))))),
             'ytd_withdrawals': float(money(withdrawals + Decimal(str(rng.uniform(0, 9000))))),
             'ytd_change': float(money(ending - ytd_begin)),
             'prior_year_end': float(money(ytd_begin * Decimal(str(rng.uniform(0.97, 1.03))))),
             'total_cost': float(money(sum(Decimal(str(h['_cost'])) for h in held))),
             'total_income': float(money(sum(Decimal(str(h['_income'])) for h in held))),
             'alloc': alloc, 'alloc_value': alloc_value, 'quarterly': quarterly,
             'linked': {'title': rng.choice(['Roth IRA', 'Traditional IRA', 'Joint WROS', 'Custodial (UTMA)', 'Rollover IRA']),
                        'number': lookalike_id(rng, acct_pattern), 'begin': float(money(linked_end * Decimal(str(rng.uniform(0.92, 1.06))))),
                        'end': float(linked_end)},
             'advisor': f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}'.upper(), 'advisor_phone': f'(555) {rng.randrange(200, 999)}-{rng.randrange(1000, 9999)}',
             'advisor_id': lookalike_id(rng, 'A9#'), 'street': street(rng).upper(), 'town': rng.choice(TOWNS).upper(),
             'zip': f'{rng.randrange(10000, 99999)}-{rng.randrange(1000, 9999)}',
             'clearing': f'{rng.choice(SURNAMES)} Clearing Corp.', 'sweep': f'{rng.choice(SURNAMES)} Govt Money Fund',
             'tin_last4': f'{rng.randrange(10000):04d}', 'prepared': (end + timedelta(days=rng.randrange(3, 12))).isoformat()}
    return truth, extra


GENERATORS = {'w2': w2, 'account_statement': account_statement}
