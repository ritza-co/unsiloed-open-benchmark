"""The case behind one packet. Every document in a packet is about the same people, accounts, property or claim, so a
packet reads like one file: the pay stubs belong to the borrower on the application, the medical bills to the
claimant in the crash report. Records for each document (records_*.py) are drawn from the case.

All people, companies, places and numbers are fictional. Addresses use the fictional state WM, as Benchmark 1 does.
SSNs start with 9 or 000 (never issued); phone numbers use 555."""
import random
import sys
from datetime import date, timedelta
from decimal import Decimal

from paths import B1_GENERATOR

sys.path.insert(0, str(B1_GENERATOR))
import records as b1  # noqa: E402  Benchmark 1's helpers: names, towns, look-alike IDs
import records_finance as b1f  # noqa: E402
import records_insurance as b1i  # noqa: E402

FIRST, SURNAMES, TOWNS, STREET_WORDS, STREET_TYPES = b1.FIRST, b1.SURNAMES, b1.TOWNS, b1.STREET_WORDS, b1.STREET_TYPES
MORE_FIRST = ['Colette', 'Ramon', 'Ingrid', 'Desmond', 'Farida', 'Elliott', 'Saoirse', 'Mateo', 'Junie', 'Abel', 'Noor', 'Wendell',
              'Tamsin', 'Kofi', 'Rosalind', 'Augustin', 'Lorna', 'Benedikt', 'Odalys', 'Fintan', 'Halima', 'Silas', 'Marguerite', 'Teodor']
BANK_FORMS = ['{t} Savings Bank', 'First National Bank of {t}', '{s} State Bank', '{t} Community Credit Union', '{t} Federal Savings',
              'Bank of {t}', '{s} Trust & Savings', '{t} Valley Bank', 'Citizens Bank of {t}', '{s} Farmers Bank']
LENDER_FORMS = ['{t} Home Lending', '{s} Mortgage Company', '{s} & {s2} Home Loans', 'Keystone Mortgage of {t}', '{t} Residential Funding',
                'Hearthline Mortgage Corp.', '{s} Lending Group']
TITLE_FORMS = ['{t} Title & Escrow', '{s} Title Company', '{t} Land Title Agency', '{s} & {s2} Title Services', 'Abstract & Title Co. of {t}']
REALTY_FORMS = ['{s} Realty', '{t} Homes Real Estate', '{s} & {s2} Real Estate Group', '{t} Property Brokers', '{s} Realty Partners']
APPRAISAL_FORMS = ['{s} Appraisal Services', '{t} Valuation Group', '{s} & Associates Appraisers', '{t} Real Estate Appraisals LLC']
BUREAU_FORMS = ['{s} Credit Services', '{t} Credit Bureau', 'Meridian Merged Credit', '{s} Mortgage Credit Reporting']
JOB_TITLES = ['Shift Supervisor', 'Registered Nurse', 'Accounts Payable Specialist', 'Maintenance Technician', 'Senior Analyst',
              'Dispatcher', 'Lab Technician II', 'Warehouse Lead', 'Teacher', 'Project Engineer', 'Customer Service Rep', 'Electrician',
              'Pharmacy Technician', 'Operations Manager', 'Software Developer', 'Payroll Coordinator', 'Line Cook', 'Bus Operator']
LAW_FORMS = ['{s} & {s2}, P.C.', 'Law Offices of {f} {s}', '{s} {s2} Injury Lawyers', '{s} Law Group, PLLC', '{s}, {s2} & Associates']
HOSPITAL_FORMS = ['{t} Regional Medical Center', '{t} General Hospital', "St. {f}'s Hospital", '{t} Memorial Hospital', '{s} Health Medical Center']
CLINIC_FORMS = ['{t} Physical Therapy', '{s} Chiropractic', '{t} Orthopedic Associates', '{s} Spine & Rehab', '{t} Urgent Care',
                '{s} Family Medicine', '{t} Imaging Center']
SHOP_FORMS = ['{s} Collision Center', '{t} Auto Body', '{s} & Sons Body Shop', '{t} Paint & Collision', '{s} Auto Repair']
TOW_FORMS = ['{s} Towing & Recovery', '{t} Wrecker Service', '{s} Roadside & Tow']
RENTAL_FORMS = ['{t} Car Rental', '{s} Rent-A-Car', 'Budgetline Rentals of {t}']
INSURER_FORMS = b1i.INSURER_FORMS
ROADS = ['County Road {n}', 'State Route {n}', 'US Highway {n}']


def _fmt(rng, forms):
    s, s2 = rng.sample(SURNAMES, 2)
    return rng.choice(forms).format(s=s, s2=s2, t=rng.choice(TOWNS), f=rng.choice(FIRST + MORE_FIRST))


def phone(rng):
    return f'({rng.randrange(201, 989)}) 555-{rng.randrange(100, 9999):04d}'


def address(rng, state='WM'):
    return {'street': b1.street(rng), 'town': rng.choice(TOWNS), 'state': state, 'zip': f'{rng.randrange(60000, 79999)}'}


def one_line(a):
    return f"{a['street']}, {a['town']}, {a['state']} {a['zip']}"


def human(rng, surname=None, dob_range=(1958, 2000)):
    first = rng.choice(FIRST + MORE_FIRST)
    last = surname or rng.choice(SURNAMES)
    middle = rng.choice('ABCDEFGHJKLMNPRSTW')
    dob = date(rng.randrange(*dob_range), rng.randrange(1, 13), rng.randrange(1, 29))
    return {'first': first, 'middle': middle, 'last': last, 'name': f'{first} {middle}. {last}', 'short': f'{first} {last}',
            'dob': dob.isoformat(), 'ssn': b1f.ssn(rng), 'phone': phone(rng),
            'email': f'{first[0].lower()}{last.lower()}{rng.randrange(10, 99)}@examplemail.com'}


def job(rng, start_before):
    salary = Decimal(rng.choice([rng.uniform(38000, 64000), rng.uniform(64000, 105000), rng.uniform(105000, 168000)])).quantize(Decimal('1'))
    hourly = rng.random() < 0.4 and salary < 90000
    kind = rng.choice(b1f.EMPLOYER_KINDS)
    name = rng.choice([f'{rng.choice(TOWNS)} {kind}', f'{rng.choice(SURNAMES)} {kind}', b1.company(rng, rng.choice(['industrial', 'software', 'lab', 'fleet']))])
    hired = start_before - timedelta(days=rng.randrange(400, 4800))
    return {'employer': name, 'address': address(rng), 'phone': phone(rng), 'ein': f'{rng.choice(b1f.EIN_PREFIXES)}-{rng.randrange(1000000, 9999999)}',
            'title': rng.choice(JOB_TITLES), 'hired': hired.isoformat(), 'annual': float(salary),
            'pay_basis': 'hourly' if hourly else 'salary', 'hourly_rate': float((salary / 2080).quantize(Decimal('0.01'))) if hourly else None,
            'frequency': rng.choice(['biweekly', 'biweekly', 'weekly', 'semimonthly']) if hourly else rng.choice(['biweekly', 'semimonthly', 'monthly']),
            'hr_contact': f'{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}', 'hr_title': rng.choice(['HR Generalist', 'Payroll Manager', 'Human Resources Director', 'HR Coordinator'])}


def loan_case(seed):
    """A purchase mortgage: one or two borrowers, their jobs and accounts, the property, and every party to the deal."""
    rng = random.Random(seed)
    applied = b1.day(rng, date(2025, 3, 3), 480)
    borrower = human(rng)
    co = None
    if rng.random() < 0.55:
        co = human(rng, surname=borrower['last'] if rng.random() < 0.7 else None)
    home = address(rng)
    for p in (borrower, co):
        if p:
            p['jobs'] = [job(rng, applied)]
            if rng.random() < 0.25:  # a second, part-time job
                j = job(rng, applied)
                j['annual'] = float(round(j['annual'] * 0.3))
                p['jobs'].append(j)
            p['address'] = home
    price = round(rng.uniform(185000, 690000), -3)
    down = rng.choice([0.035, 0.05, 0.1, 0.15, 0.2])
    amount = round(price * (1 - down), -2)
    rate = rng.choice([5.875, 6.125, 6.25, 6.375, 6.5, 6.625, 6.75, 6.99, 7.125])
    prop = address(rng)
    built = rng.randrange(1924, 2021)
    accounts = []
    bank = _fmt(rng, BANK_FORMS)
    accounts.append({'bank': bank, 'kind': 'Checking', 'number': b1.lookalike_id(rng, '99#9#9#9#9'), 'holder': 'joint' if co else 'borrower',
                     'balance': round(rng.uniform(2500, 18000), 2), 'bank_address': address(rng), 'routing': f'{rng.randrange(10000000, 99999999)}{rng.randrange(10)}'})
    if rng.random() < 0.7:
        accounts.append({'bank': bank if rng.random() < 0.6 else _fmt(rng, BANK_FORMS), 'kind': 'Savings', 'number': b1.lookalike_id(rng, '99#9#9#9#9'),
                         'holder': 'joint' if co else 'borrower', 'balance': round(price * down * rng.uniform(0.8, 1.4), 2),
                         'bank_address': address(rng), 'routing': f'{rng.randrange(10000000, 99999999)}{rng.randrange(10)}'})
    lo = human(rng)
    seller = [human(rng)]
    if rng.random() < 0.5:
        seller.append(human(rng, surname=seller[0]['last']))
    gift = None
    if rng.random() < 0.4:
        donor = human(rng, surname=borrower['last'], dob_range=(1945, 1970))
        gift = {'donor': donor, 'relationship': rng.choice(['Mother', 'Father', 'Parents', 'Grandmother', 'Uncle', 'Aunt']),
                'amount': float(rng.choice([5000, 10000, 12500, 15000, 20000, 25000, 30000])), 'donor_address': address(rng)}
    case = {
        'kind': 'loan', 'seed': seed, 'applied': applied.isoformat(),
        'borrower': borrower, 'co_borrower': co,
        'lender': {'name': _fmt(rng, LENDER_FORMS), 'nmls': str(rng.randrange(100000, 2999999)), 'address': address(rng), 'phone': phone(rng),
                   'officer': lo['short'], 'officer_nmls': str(rng.randrange(100000, 2999999)), 'officer_email': lo['email'].replace('examplemail', 'examplelender'),
                   'processor': f'{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}', 'fax': phone(rng)},
        'loan': {'number': b1.lookalike_id(rng, rng.choice(['99#9#9#9#9', '1#9#9#9#9#9', 'A#9#9#9#9'])), 'amount': amount, 'rate': rate,
                 'term_years': rng.choice([30, 30, 30, 15, 20]), 'product': rng.choice(['Conventional', 'Conventional', 'FHA', 'VA']),
                 'purpose': 'Purchase', 'occupancy': 'Primary Residence', 'down_payment': round(price * down, 2),
                 'closing': (applied + timedelta(days=rng.randrange(30, 55))).isoformat()},
        'property': {**prop, 'price': price, 'built': built, 'type': rng.choice(['Detached', 'Detached', 'Detached', 'Townhouse', 'Condominium']),
                     'sqft': rng.randrange(980, 3400), 'beds': rng.randint(2, 5), 'baths': rng.choice([1, 1.5, 2, 2, 2.5, 3]),
                     'parcel': b1.lookalike_id(rng, '99-9#9-9#9-999'), 'county': f'{rng.choice(TOWNS)} County',
                     'legal': f'Lot {rng.randrange(1, 80)}, Block {rng.randrange(1, 20)}, {rng.choice(SURNAMES)} Addition',
                     'appraised': round(price * rng.uniform(1.0, 1.06), -3)},
        'sellers': seller,
        'agents': {'listing': {'name': f'{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}', 'firm': _fmt(rng, REALTY_FORMS), 'license': b1.lookalike_id(rng, 'A9#9#9#')},
                   'buyer': {'name': f'{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}', 'firm': _fmt(rng, REALTY_FORMS), 'license': b1.lookalike_id(rng, 'A9#9#9#')}},
        'accounts': accounts,
        'brokerage': _fmt(rng, ['{s} Securities', '{s} & {s2} Brokerage', '{s} Investment Services', '{t} Trust Company']) if rng.random() < 0.6 else None,
        'title': {'company': _fmt(rng, TITLE_FORMS), 'officer': f'{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}', 'address': address(rng),
                  'file': b1.lookalike_id(rng, rng.choice(['99-9#9#9', 'T9#9#9#9', '9#9#9-AA'])), 'phone': phone(rng),
                  'underwriter': rng.choice(['Keelson National Title Insurance Co.', 'Harrowmere Land Title Guaranty Co.', 'Bramblecote Title Insurance Company'])},
        'hazard': {'insurer': b1i.insurer(rng), 'policy': b1.lookalike_id(rng, rng.choice(['HO-9#9#9#9', '9#9-9#9#-99', 'A9#9#9#9'])),
                   'agent': f'{rng.choice(SURNAMES)} Insurance Agency', 'agent_phone': phone(rng),
                   'premium': round(rng.uniform(900, 3200), 2), 'dwelling': round(price * rng.uniform(0.75, 1.1), -3)},
        'appraiser': {'name': f'{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}', 'firm': _fmt(rng, APPRAISAL_FORMS),
                      'license': b1.lookalike_id(rng, 'CR9#9#9#'), 'address': address(rng), 'fee': float(rng.choice([525, 575, 650, 700, 795]))},
        'bureau': {'name': _fmt(rng, BUREAU_FORMS), 'address': address(rng), 'phone': phone(rng)},
        'scores': {who: [rng.randrange(640, 812) for _ in range(3)] for who in (['borrower', 'co_borrower'] if co else ['borrower'])},
        'gift': gift,
    }
    return case


def claim_case(seed):
    """An auto claim file: the insured's policy and car, the other driver who was hurt and is claiming injury and lost
    wages, the crash, the repair or total loss, the medical care and the claimant's lawyer."""
    rng = random.Random(seed)
    # the insured's car and the loss date come from a Benchmark 1 valuation record, so the valuation report in the
    # file can be rendered from the same seed and agree with the rest of the packet
    vseed = rng.randrange(1, 10 ** 6)
    vt, ve = b1i.vehicle_valuation(random.Random(vseed), 8)
    loss = date.fromisoformat(vt['loss_date'])
    insured = human(rng)
    insured['address'] = address(rng)
    claimant = human(rng, dob_range=(1960, 2003))
    claimant['address'] = address(rng)
    claimant['jobs'] = [job(rng, loss)]
    make, model, trims, body, engine, wmi, vds, (y0, y1), msrp = rng.choice(b1i.VEHICLES)
    cyear = rng.randint(max(y0, 2012), y1)
    total_loss = rng.random() < 0.5
    ins = {'name': vt['insurer_name'], 'address': address(rng), 'phone': ve['insurer_phone'], 'fax': phone(rng),
           'adjuster': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}", 'adjuster_phone': phone(rng),
           'bi_adjuster': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}"}
    hospital = {'name': _fmt(rng, HOSPITAL_FORMS), 'address': address(rng), 'npi': b1.npi(rng), 'phone': phone(rng),
                'ein': f'{rng.randrange(10, 99)}-{rng.randrange(1000000, 9999999)}', 'physician': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}, MD"}
    clinics = []
    for _ in range(rng.randint(1, 2)):
        clinics.append({'name': _fmt(rng, CLINIC_FORMS), 'address': address(rng), 'npi': b1.npi(rng), 'phone': phone(rng),
                        'ein': f'{rng.randrange(10, 99)}-{rng.randrange(1000000, 9999999)}',
                        'provider': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}, {rng.choice(['DC', 'PT, DPT', 'MD', 'DO', 'PA-C'])}"})
    attorney = None
    if rng.random() < 0.8:
        firm = _fmt(rng, LAW_FORMS)
        attorney = {'firm': firm, 'name': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}", 'address': address(rng), 'phone': phone(rng),
                    'fax': phone(rng), 'bar': b1.lookalike_id(rng, '9#9#9#9')}
    road_a = rng.choice(ROADS).format(n=rng.randrange(2, 99))
    case = {
        'kind': 'claim', 'seed': seed, 'valuation_seed': vseed, 'loss_date': loss.isoformat(),
        'loss_time': f'{rng.randrange(6, 22):02d}:{rng.randrange(0, 60):02d}',
        'reported': ve['reported'],
        'claim_number': vt['claim_number'], 'policy_number': vt['policy_number'] or b1.lookalike_id(rng, 'PA9#9#9#9#'),
        'policy_term': [(loss - timedelta(days=rng.randrange(20, 170))).isoformat()],
        'insurer': ins,
        'insured': {**insured, 'first': ve['owner_first'], 'last': ve['owner_last'], 'name': f"{ve['owner_first']} {insured['middle']}. {ve['owner_last']}",
                    'short': vt['owner_name'],
                    'email': f"{ve['owner_first'][0].lower()}{ve['owner_last'].lower()}{rng.randrange(10, 99)}@examplemail.com"},
        'insured_vehicle': {'year': vt['year'], 'make': vt['make'], 'model': vt['model'], 'trim': ve['trim'], 'vin': vt['vin'], 'plate': ve['plate'],
                            'colour': ve['colour'], 'mileage': vt['mileage'], 'body': ve['body'], 'total_loss': total_loss},
        'claimant': claimant,
        'claimant_vehicle': {'year': cyear, 'make': make, 'model': model, 'trim': rng.choice(trims), 'vin': b1i.vin(rng, wmi, vds, cyear),
                             'plate': b1.lookalike_id(rng, 'AAA#9#9'), 'colour': rng.choice(b1i.COLOURS)},
        'claimant_insurer': b1i.insurer(rng),
        'location': {'road': road_a, 'cross': f'{rng.choice(STREET_WORDS)} {rng.choice(STREET_TYPES)}', 'town': rng.choice(TOWNS), 'state': 'WM',
                     'county': f'{rng.choice(TOWNS)} County'},
        'collision': rng.choice(['rear-end', 'left-turn', 'intersection', 'sideswipe']),
        'police': {'agency': rng.choice([f'{rng.choice(TOWNS)} Police Department', f'{rng.choice(TOWNS)} County Sheriff\'s Office', 'WM State Patrol']),
                   'officer': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}", 'badge': str(rng.randrange(100, 9999)),
                   'report': b1.lookalike_id(rng, rng.choice(['99-9#9#9#', '9#9#9#9#9', 'AA9#9#9#9']))},
        'witness': human(rng) if rng.random() < 0.6 else None,
        'hospital': hospital, 'clinics': clinics, 'attorney': attorney,
        'shop': {'name': _fmt(rng, SHOP_FORMS), 'address': address(rng), 'phone': phone(rng), 'estimator': f"{rng.choice(FIRST + MORE_FIRST)} {rng.choice(SURNAMES)}"},
        'tow': {'name': _fmt(rng, TOW_FORMS), 'address': address(rng), 'phone': phone(rng)},
        'rental': {'name': _fmt(rng, RENTAL_FORMS), 'address': address(rng), 'phone': phone(rng)},
        'injuries': rng.sample(['neck strain', 'lower back strain', 'left shoulder contusion', 'concussion without loss of consciousness',
                                'right wrist sprain', 'chest wall contusion from seat belt', 'right knee contusion'], rng.randint(1, 3)),
        'weeks_off_work': rng.randint(1, 9),
    }
    return case
