"""Insurance area: auto total-loss valuation reports and certificates of liability insurance.
GENERATORS = {type: fn(rng, n) -> (truth, extra)}; n is drawn from the template's META "lines" range
(comparable vehicles for a valuation, policies for a certificate)."""
from datetime import date, timedelta
from decimal import Decimal

from records import FIRST, SURNAMES, TOWNS, company, day, lookalike_id, money, person, street

# ---- VINs (ISO 3779 / 49 CFR 565): 17 chars, no I/O/Q, check digit at position 9
VIN_VALUES = {**{str(d): d for d in range(10)}, 'A': 1, 'B': 2, 'C': 3, 'D': 4, 'E': 5, 'F': 6, 'G': 7, 'H': 8, 'J': 1, 'K': 2,
              'L': 3, 'M': 4, 'N': 5, 'P': 7, 'R': 9, 'S': 2, 'T': 3, 'U': 4, 'V': 5, 'W': 6, 'X': 7, 'Y': 8, 'Z': 9}
VIN_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
YEAR_CODES = 'ABCDEFGHJKLMNPRSTVWXY'  # 2010 = A ... (2001-2009 are digits 1-9)


def vin_check_digit(v):
    r = sum(VIN_VALUES[c] * w for c, w in zip(v, VIN_WEIGHTS)) % 11
    return 'X' if r == 10 else str(r)


def vin(rng, wmi, vds, year, plants='ABCDEFGHJKLMNPRSTUVWXYZ0123456789'):
    yc = str(year - 2000) if year < 2010 else YEAR_CODES[year - 2010]
    body = wmi + vds + '0' + yc + rng.choice(plants) + ''.join(rng.choice('0123456789') for _ in range(6))
    return body[:8] + vin_check_digit(body) + body[9:]


# make, model, trims, body, engine, WMI, VDS (5 chars, fixed per model so comparable VINs share the first 8), years, new price
VEHICLES = [
    ('Chevrolet', 'Sonic', ['LT', 'LS', 'Premier'], '4 Door Sedan', '1.8L 4 Cyl Gas', '1G1', 'JC5SH', (2013, 2020), 19000),
    ('Nissan', 'Sentra', ['S', 'SV', 'SR'], '4 Door Sedan', '1.8L 4 Cyl Gas A FWD', '3N1', 'AB7AP', (2013, 2019), 20500),
    ('Toyota', 'RAV4', ['LE', 'XLE', 'Adventure'], '4 Door Utility AWD', '2.5L 4 Cyl Gas', '2T3', 'BFREV', (2014, 2021), 29000),
    ('Honda', 'Civic', ['EX', 'LX', 'Sport'], '4 Door Sedan', '2.0L 4 Cyl Gas CVT', '19X', 'FC2F7', (2016, 2021), 23500),
    ('Ford', 'F-150', ['XLT', 'Lariat', 'XL'], 'SuperCrew 4WD 5-1/2 ft', '3.5L V6 Gas Turbo', '1FT', 'EW1EP', (2015, 2020), 43000),
    ('Volkswagen', 'Passat', ['SE', 'S', 'Wolfsburg'], '4 Door Sedan', '1.8L 4 Cyl Gas Turbocharged A FWD', '1VW', 'BA7A3', (2014, 2019), 26000),
    ('Hyundai', 'Elantra', ['SEL', 'SE', 'Value Edition'], '4 Door Sedan', '2.0L 4 Cyl Gas', '5NP', 'D84LF', (2017, 2022), 21000),
    ('Jeep', 'Grand Cherokee', ['Laredo', 'Limited', 'Altitude'], '4 Door Utility 4WD', '3.6L V6 Gas', '1C4', 'RJFAG', (2014, 2021), 38000),
    ('Subaru', 'Outback', ['Premium', 'Limited', '2.5i'], '4 Door Wagon AWD', '2.5L 4 Cyl Gas', '4S4', 'BSAFC', (2015, 2019), 30000),
    ('Toyota', 'Camry', ['SE', 'LE', 'XSE'], '4 Door Sedan', '2.5L 4 Cyl Gas', '4T1', 'B11HK', (2015, 2022), 27000),
    ('Dodge', 'Grand Caravan', ['SXT', 'SE', 'GT'], 'Passenger Van', '3.6L V6 Gas', '2C4', 'RDGCG', (2014, 2020), 30000),
    ('Kia', 'Soul', ['Plus', 'Base', 'Exclaim'], '4 Door Hatchback', '2.0L 4 Cyl Gas', 'KND', 'JP3A5', (2014, 2021), 20500),
]
INSURER_FORMS = ['{town} Mutual Insurance Co.', '{s} Casualty Insurance Company', '{town} Farmers Mutual Ins. Co.',
                 'Great {town} Indemnity Co.', '{s} General Insurance Co.', '{town} Fire & Casualty Co.',
                 '{s} & {s2} Insurance Exchange', 'First {town} Property & Casualty']
COLOURS = ['Super Black', 'Fresh Powder', 'Magnetic Gray Metallic', 'Brilliant Silver', 'Cayenne Red', 'Midnight Blue Pearl',
           'Summit White', 'Celestial Silver', 'Lunar Rock', 'Deep Crystal Blue']
COND_CATS = [('Interior', 'SEATS'), ('Interior', 'CARPET'), ('Interior', 'DASH/CONSOLE'), ('Interior', 'HEADLINER'),
             ('Interior', 'DOORS/INTERIOR PANELS'), ('Interior', 'GLASS'), ('Exterior', 'BODY'), ('Exterior', 'PAINT'),
             ('Exterior', 'TRIM'), ('Mechanical', 'ENGINE'), ('Mechanical', 'TRANSMISSION'), ('Mechanical', 'TIRES')]
COND_NOTES = {'SEATS': ['Multiple permanent soils/stains', 'Driver seat bolster torn'], 'CARPET': ['Significant wear', 'Staining driver area'],
              'DASH/CONSOLE': ['Console door damaged', 'Cracked dash pad'], 'HEADLINER': ['Spots toward right rear', 'Sagging at rear'],
              'DOORS/INTERIOR PANELS': ['1 to 4 minor trim damaged'], 'GLASS': ['Few small chips', 'Light surface pitting'],
              'BODY': ['Large dent/crease', 'Several door dings'], 'PAINT': ['Significant stone chipping', 'Clear coat failure on roof'],
              'TRIM': ['1 to 4 minor trim damaged'], 'ENGINE': ['Oil seepage at valve cover', ''], 'TRANSMISSION': ['Slipping reported', ''],
              'TIRES': ['RF 6 LF 4 RR 9 LR 9', 'Tread 4/32 all']}


def insurer(rng):
    s, s2 = rng.sample(SURNAMES, 2)
    return rng.choice(INSURER_FORMS).format(town=rng.choice(TOWNS), s=s, s2=s2)


def phone(rng):
    return f'({rng.randrange(200, 990)}) 555-{rng.randrange(100, 9999):04d}'


def round_price(rng, x):
    """Dealer list prices end in 95, 99, 88 or 00."""
    return float(int(x) // 100 * 100 + rng.choice([95, 99, 88, 0, 0, 500]))


def vehicle_valuation(rng, n_comps):
    make, model, trims, body, engine, wmi, vds, (y0, y1), msrp = rng.choice(VEHICLES)
    year = rng.randint(y0, y1)
    loss = day(rng, date(2025, 1, 6), 330)
    age = loss.year - year + 0.5
    miles = int(age * rng.uniform(8500, 16500))
    value = msrp * 0.86 ** age * rng.uniform(0.88, 1.1)
    trim = rng.choice(trims)
    comps = []
    for k in range(n_comps):
        cm = max(2000, int(miles * rng.uniform(0.62, 1.38)))
        price = round_price(rng, value * rng.uniform(0.98, 1.22) + (miles - cm) * 0.04)
        adj = money(value * rng.uniform(0.9, 1.1))
        ctrim = trim if rng.random() < 0.75 else rng.choice(trims)
        ctown = rng.choice(TOWNS)
        comps.append({'description': f'{year} {make} {model} {ctrim}', 'mileage': float(cm), 'price': price, 'adjusted_value': float(adj),
                      '_vin': vin(rng, wmi, vds, year), '_dealer': f'{rng.choice(SURNAMES)} {rng.choice([make, make, "Auto Sales", "Motors", "Auto Group"])}',
                      '_town': ctown, '_phone': phone(rng), '_distance': rng.randrange(4, 96), '_zip': f'{rng.randrange(70000, 79999)}',
                      '_stock': lookalike_id(rng, rng.choice(['A#9#9#', '9#9#9A', 'P#9#9'])),
                      '_updated': (loss - timedelta(days=rng.randrange(3, 40))).isoformat(), '_kind': rng.choice(['List', 'List', 'List', 'Sold']),
                      '_trim': ctrim, '_mileage_adj': float(money((miles - cm) * rng.uniform(0.02, 0.05)))})
    base = money(sum(Decimal(str(c['adjusted_value'])) for c in comps) / len(comps))
    # condition: a few categories marked down, summing to the condition adjustment
    cond_items = []
    for grp, cat in COND_CATS:
        amt = -money(base * Decimal(str(rng.uniform(0.004, 0.035)))) if rng.random() < 0.4 else money(0)
        cond_items.append({'group': grp, 'category': cat, 'rating': '2 Fair' if amt < 0 else rng.choice(['3 Good', '3 Good', 'Typical']),
                           'amount': float(amt), 'note': rng.choice(COND_NOTES[cat]) if amt < 0 else ''})
    cond = sum(Decimal(str(c['amount'])) for c in cond_items)
    prior = -money(rng.uniform(150, 900)) if rng.random() < 0.15 else money(0)
    after = money(rng.choice([20, 40, 60, 145, 260, 800])) if rng.random() < 0.3 else money(0)
    refurb = money(rng.uniform(90, 600)) if rng.random() < 0.15 else money(0)
    adjusted = money(base + cond + prior + after + refurb)
    rate = rng.choice([None, Decimal('0.055'), Decimal('0.0625'), Decimal('0.07'), Decimal('0.0725'), Decimal('0.0711')])
    tax = money(adjusted * rate) if rate else None
    fees = money(rng.choice([28.5, 33, 45.75, 51])) if rng.random() < 0.35 else None
    deductible = money(rng.choice([250, 500, 500, 500, 1000, 1000, 0]))
    settlement = money(adjusted + (tax or 0) + (fees or 0) - deductible)
    first, last = rng.choice(FIRST), rng.choice(SURNAMES)
    reported = loss + timedelta(days=rng.randrange(1, 15))
    truth = {
        'insurer_name': insurer(rng),
        'claim_number': lookalike_id(rng, rng.choice(['99-9#9#9#9#9-01', '9#9#9#9#9#9-1', 'AAA-9#9#9#9-0#', '9#-9#9#9#9#-9'])),
        'policy_number': lookalike_id(rng, rng.choice(['A#9#9#9#9', '99 #9#9#9-9', 'PA9#9#9#9#'])) if rng.random() < 0.75 else None,
        'loss_date': loss.isoformat(), 'owner_name': f'{first} {last}',
        'vin': vin(rng, wmi, vds, year), 'year': year, 'make': make, 'model': model, 'mileage': float(miles),
        'base_value': float(base), 'adjusted_value': float(adjusted), 'settlement_value': float(settlement),
        'comparables': [{k: v for k, v in c.items() if not k.startswith('_')} for c in comps]}
    typical = int(round(age * 12000, -2))
    extra = {'comps': comps, 'trim': trim, 'body': body, 'engine': engine, 'colour': rng.choice(COLOURS),
             'owner_first': first, 'owner_last': last, 'street': street(rng), 'town': rng.choice(TOWNS),
             'zip': f'{rng.randrange(70000, 79999)}', 'owner_phone': phone(rng), 'insurer_phone': f'(800) 555-{rng.randrange(1000, 9999)}',
             'reported': reported.isoformat(), 'report_date': (reported + timedelta(days=rng.randrange(1, 14))).isoformat(),
             'report_id': lookalike_id(rng, '1#9#9#9#9#'), 'version': rng.randint(1, 3), 'adjuster': f'{rng.choice(SURNAMES)}, {rng.choice(FIRST)}',
             'typical_miles': typical, 'loss_type': rng.choice(['COLLISION', 'COLLISION', 'COMPREHENSIVE', 'FLOOD']),
             'plate': lookalike_id(rng, 'AAA#9#9'), 'cond_items': cond_items, 'condition': float(cond), 'prior': float(prior),
             'aftermarket': float(after), 'refurb': float(refurb), 'tax_rate': float(rate * 100) if rate else None,
             'tax': float(tax) if tax is not None else None, 'fees': float(fees) if fees is not None else None,
             'deductible': float(deductible), 'before_deductible': float(money(adjusted + (tax or 0) + (fees or 0))),
             'overall_condition': f'{rng.uniform(2.2, 3.1):.2f}', 'radius': rng.choice([50, 75, 100, 150]),
             'curb_weight': rng.randrange(2600, 5100), 'alternates': {'owner_name': [f'{last}, {first}']}}
    return truth, extra


# ---- certificates of liability insurance
CONTRACTOR_TRADES = ['Construction LLC', 'Paving & Excavating Inc.', 'Electric Inc.', 'Roofing Co.', 'Mechanical Contractors',
                     'Landscape Services LLC', 'Plumbing & Heating', 'Concrete Works Inc.', 'Painting Co.', 'Demolition & Hauling',
                     'Fire Protection Inc.', 'Janitorial Services LLC', 'Fence & Gate Co.']
AGENCY_FORMS = ['{s} Insurance Agency, Inc.', '{s} & {s2} Insurance Services', '{town} Insurance Brokers LLC',
                '{s}-{s2} Risk Advisors', '{town} Agency Group', '{s} Insurance Associates']
HOLDER_FORMS = ['City of {town}', '{town} County Facilities Dept.', '{town} Unified School District', '{town} Housing Authority',
                '{town} Regional Medical Center', '{s} Property Management LLC', '{town} Public Works Department']
COVERAGES = [  # type, occurrence-limit label, choices, other limits [(label, choices)]
    ('Commercial General Liability', 'Each Occurrence', [1000000, 1000000, 2000000],
     [('General Aggregate', [2000000, 3000000, 4000000]), ('Products-Completed Operations Aggregate', [2000000, 3000000]),
      ('Personal & Advertising Injury', [1000000]), ('Damage to Premises Rented', [100000, 300000]), ('Medical Expense (any one person)', [5000, 10000])]),
    ('Automobile Liability', 'Combined Single Limit (each accident)', [1000000, 500000, 1000000],
     [('Bodily Injury (per person)', [0]), ('Property Damage (per accident)', [0]), ('Uninsured Motorist', [100000, 250000])]),
    ('Umbrella Liability', 'Each Occurrence', [2000000, 5000000, 10000000],
     [('Aggregate', [2000000, 5000000, 10000000]), ('Retention', [10000, 25000])]),
    ('Workers Compensation and Employers Liability', 'E.L. Each Accident', [500000, 1000000],
     [('E.L. Disease - Each Employee', [500000, 1000000]), ('E.L. Disease - Policy Limit', [500000, 1000000])]),
    ('Professional Liability', 'Each Claim', [1000000, 2000000], [('Aggregate', [2000000, 3000000]), ('Deductible', [5000, 10000, 25000])]),
    ('Contractors Pollution Liability', 'Each Pollution Condition', [1000000, 2000000], [('Aggregate', [2000000, 4000000]), ('Deductible', [10000, 25000])]),
    ('Excess Liability', 'Each Occurrence', [1000000, 2000000, 3000000], [('Aggregate', [1000000, 2000000, 3000000]), ('Retention', [0, 10000])]),
    ('Liquor Liability', 'Each Common Cause', [1000000], [('Aggregate', [1000000, 2000000])]),
]


def insurance_certificate(rng, n_policies):
    issued = day(rng, date(2025, 1, 6), 330)
    insurers = [insurer(rng) for _ in range(rng.randint(1, 3))]
    naic = {i: f'{rng.randrange(10000, 43999)}' for i in insurers}
    types = [COVERAGES[0]] + rng.sample(COVERAGES[1:], n_policies - 1)
    renew = issued - timedelta(days=rng.randrange(20, 300))
    policies, details = [], []
    for k, (ctype, occ_label, occ_choices, others) in enumerate(types):
        ins = insurers[0] if k == 0 else rng.choice(insurers)
        eff = renew if rng.random() < 0.7 else issued - timedelta(days=rng.randrange(5, 340))
        exp = date(eff.year + 1, eff.month, eff.day if (eff.month, eff.day) != (2, 29) else 28)
        occ = rng.choice(occ_choices)
        lims, ded = [], rng.choice([0, 500, 1000, 2500])
        for label, ch in others:
            if label == 'Deductible':
                ded = rng.choice(ch)
                continue
            v = rng.choice(ch)
            if label in ('General Aggregate', 'Aggregate'):
                v = max(v, occ)
            lims.append((label, v))
        prefix = ''.join(w[0] for w in ins.split()[:2]).upper()
        policies.append({'coverage_type': ctype, 'insurer_name': ins,
                         'policy_number': lookalike_id(rng, rng.choice([f'{prefix}#9#9#9#9', 'A#9-9#9#9#9', '9#A9#9#9#-0#', f'{prefix[:1]}A 9#9#9#9'])),
                         'effective_date': eff.isoformat(), 'expiration_date': exp.isoformat(), 'each_occurrence_limit': float(occ)})
        claims_made = ctype in ('Professional Liability', 'Contractors Pollution Liability') or (k == 0 and rng.random() < 0.2)
        details.append({'occ_label': occ_label, 'limits': lims, 'naic': naic[ins], 'claims_made': claims_made,
                        'retro': (eff - timedelta(days=rng.randrange(400, 2400))).isoformat() if claims_made else None,
                        'addl_insd': rng.random() < 0.6, 'subr_waived': rng.random() < 0.5, 'per_project': rng.random() < 0.5,
                        'updated': (eff - timedelta(days=rng.randrange(1, 25))).isoformat(), 'deductible': ded})
    s, s2 = rng.sample(SURNAMES, 2)
    town = rng.choice(TOWNS)
    insured = rng.choice([f'{s} {rng.choice(CONTRACTOR_TRADES)}', f'{town} {rng.choice(CONTRACTOR_TRADES)}', f'{s} & {s2} {rng.choice(CONTRACTOR_TRADES)}'])
    a, a2 = rng.sample(SURNAMES, 2)
    producer = rng.choice(AGENCY_FORMS).format(s=a, s2=a2, town=rng.choice(TOWNS))
    holder = rng.choice(HOLDER_FORMS).format(town=rng.choice(TOWNS), s=rng.choice(SURNAMES)) if rng.random() < 0.8 else company(rng, 'office')
    truth = {'certificate_date': issued.isoformat(), 'producer_name': producer, 'insured_name': insured, 'certificate_holder': holder,
             'policies': policies}
    extra = {'details': details, 'certificate_number': lookalike_id(rng, rng.choice(['9#9#9#9#', 'C#9#9#9-9', '99#9#9#9#9'])),
             'data_date': (issued - timedelta(days=rng.randrange(1, 30))).isoformat(), 'revision': rng.randint(0, 4),
             'insured_street': street(rng), 'insured_town': town, 'insured_zip': f'{rng.randrange(70000, 79999)}',
             'dba': f'DBA {s2} Site Services' if rng.random() < 0.25 else None,
             'producer_street': street(rng), 'producer_town': rng.choice(TOWNS), 'producer_zip': f'{rng.randrange(70000, 79999)}',
             'producer_phone': phone(rng), 'producer_fax': phone(rng), 'contact': person(rng),
             'producer_email': f'certs@{a.lower()}ins.example', 'agent': f'{rng.choice(FIRST)} {a}',
             'holder_street': street(rng), 'holder_town': rng.choice(TOWNS), 'holder_zip': f'{rng.randrange(70000, 79999)}',
             'holder_attn': f'Attn: {rng.choice(["Risk Management", "Contracts Administration", "Vendor Compliance", "Purchasing"])}',
             'project': f'{rng.choice(["Re-roofing", "Parking lot resurfacing", "HVAC replacement", "Site work", "Interior renovation", "Annual maintenance"])} - '
                        f'{rng.choice(["Bldg", "Project", "Contract"])} No. {lookalike_id(rng, "9#9#-9#")}',
             'insured_phone': phone(rng), 'insured_email': f'office@{s.lower()}co.example',
             'cancel_days': rng.choice([10, 30, 30, 45]), 'received': (issued + timedelta(days=rng.randrange(2, 21))).isoformat(),
             'signer': f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}', 'printed_time': f'{rng.randrange(1, 13)}:{rng.randrange(60):02d} {rng.choice(["AM", "PM"])}'}
    return truth, extra


GENERATORS = {'vehicle_valuation': vehicle_valuation, 'insurance_certificate': insurance_certificate}
