"""Seeded record generator. Each record is the ground truth for one document: the business-schema values
(`truth`) plus extra printed values that templates show as distractors (`extra`). Values are deliberately
hard: look-alike characters in IDs, long tables, credits, wrapped descriptions, nearby similar numbers."""
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

LOOK = '08B5S17Z2G6'  # distinct on a clean page, easy to confuse once damaged (no O/0 or I/1: identical in many fonts)
VENDORS = ['Harrowgate Supply Co.', 'Pellmore Industrial LLC', 'Ostrander & Byle Inc.', 'Quillbeck Office Systems',
           'Brisco Valley Steel Corp.', 'Tamsin Environmental Labs', 'Northfold Technologies Inc.', 'Kestrel Fleet Services',
           'Oakmere Janitorial Supply', 'Vantreese Safety Products', 'Dunmore Analytical, Inc.', 'Gilsby Electric Wholesale']
BUYERS = ['Facilities Management', 'Public Works Dept.', 'County Sheriff - Fleet', 'Parks & Recreation', 'Purchasing Office',
          'Information Technology Services', 'Water Reclamation Division']
PEOPLE = ['Dana Whitlock', 'R. Okonkwo', 'Marisol Ibarra', 'T. J. Vasquez', 'Corinne Abernathy', 'Hollis Grange']
UTILITIES = [('Ridgeline Power & Light', 'kWh'), ('Cobalt Bay Gas Co.', 'therms'), ('Fernhill Municipal Water', 'gallons'),
             ('Lakemont Electric Cooperative', 'kWh')]
STREETS = ['Oakhurst Rd', 'Quarry Ln', 'Sable Ct', 'Bristlecone Ave', 'Ironwood Pkwy', 'Delancey St', 'Marlowe Blvd', 'Sixth St']
MERCHANTS = {'food': ['Bluestem Diner', 'Quickfare Burgers', 'Copperline Coffee Roasters', 'Saddleback Grill & Buffet', 'Pinecrest Buffet & Grill'],
             'hardware': ['Hartwell Hardware', 'Ridgeway Home Center', 'Bolt & Beam Supply', 'Fenwick Building Supply']}
# ---- names built from real-world parts, so they don't repeat or read like AI filler
SURNAMES = ['Szymanski', 'Okafor', 'Delgado', 'Nguyen', 'Haugen', 'Ferreira', 'Kowalczyk', 'Patel', 'Lindqvist', 'Mbeki', 'Castellano',
            'Brennan', 'Yamamoto', 'Oyelaran', 'Duchesne', 'Halvorsen', 'Esposito', 'Abramowitz', 'Tran', 'Gutierrez', 'Kaminski',
            'Ruggiero', 'Whitcomb', 'Achebe', 'Sorensen', 'Fitzgerald', 'Novak', 'Petrosyan', 'Mahoney', 'Iqbal', 'Varga', 'Lockhart',
            'Tafoya', 'Bjornstad', 'Quintero', 'Hollister', 'Zielinski', 'Adeyemi', 'Marchetti', 'Strickland']
TOWNS = ['Wapakoneta', 'Tonawanda', 'Yreka', 'Muncie', 'Kissimmee', 'Bemidji', 'Tullahoma', 'Owatonna', 'Chillicothe', 'Paducah',
         'Ypsilanti', 'Natchitoches', 'Kankakee', 'Altoona', 'Lompoc', 'Wenatchee', 'Sheboygan', 'Opelousas', 'Escanaba', 'Hutchinson',
         'Tupelo', 'Coeur d\'Alene', 'Massillon', 'Pocatello', 'Bastrop', 'Keokuk', 'Lewiston', 'Shamokin']
TRADES = {'office': ['Office Supply', 'Business Products', 'Stationers', 'Office Interiors'],
          'industrial': ['Fastener Co.', 'Steel & Supply', 'Industrial Supply', 'Welding Supply', 'Safety Products'],
          'software': ['Software Inc.', 'Data Systems', 'Technology Group', 'Computer Services', 'Systems LLC'],
          'lab': ['Analytical Laboratories', 'Testing Labs', 'Environmental Services', 'Water Testing'],
          'fleet': ['Auto & Fleet', 'Tire & Service', 'Truck Repair', 'Fleet Maintenance']}
FORMS = ['{s} {trade}', '{s} & {s2} {trade}', '{town} {trade}', '{s} Brothers {trade}', '{s}-{s2} {trade}', 'Greater {town} {trade}']
FIRST = ['Dana', 'Rafael', 'Mei', 'Tomasz', 'Aisha', 'Gunnar', 'Lucia', 'Kwame', 'Bernadette', 'Hiroshi', 'Priya', 'Declan', 'Ines',
         'Obinna', 'Margit', 'Esteban', 'Thuy', 'Casimir', 'Yolanda', 'Anders']
STREET_WORDS = ['Old Mill', 'Railroad', 'Cottonwood', 'County Line', 'Fairground', 'Tannery', 'Depot', 'Schoolhouse', 'Canal', 'Grain Elevator',
                'Pumphouse', 'Orchard', 'Quarry', 'Courthouse', 'Ferry', 'Brickyard']
STREET_TYPES = ['Rd', 'St', 'Ave', 'Ln', 'Dr', 'Pike', 'Hwy', 'Way']


def company(rng, domain):
    s, s2 = rng.sample(SURNAMES, 2)
    return rng.choice(FORMS).format(s=s, s2=s2, town=rng.choice(TOWNS), trade=rng.choice(TRADES.get(domain, TRADES['office'])))


def person(rng):
    return f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}' if rng.random() < 0.7 else f'{rng.choice(FIRST)[0]}. {rng.choice(SURNAMES)}'


def street(rng):
    return f'{rng.randrange(10, 9999)} {rng.choice(STREET_WORDS)} {rng.choice(STREET_TYPES)}'

CATALOG = {
    'office': ['Copy paper, letter, 10 ream case', 'Toner cartridge HP 58X black', 'Binder clips, medium, 12 pk', 'Desk organizer mesh',
               'Ballpoint pens blue 0.7mm 60 ct', 'Sticky notes 3x3 canary 24 pk', 'Shredder bags 13 gal', 'Hanging folders letter 25 ct',
               'Label tape 1/2" black on white', 'Chair mat for carpet 46x60'],
    'industrial': ['Hex bolt 1/2-13 x 2" grade 8 (box 50)', 'Nitrile gloves XL 100 ct', 'Hi-vis vest class 2 ANSI', 'Steel plate A36 1/4" x 48 x 96',
                   'Square tube 2x2x11ga 24\'', 'Safety glasses clear anti-fog', 'Cut-off wheel 4-1/2" (25 pk)', 'Ratchet strap 2" x 27\'',
                   'LED work light 5000 lm', 'Absorbent pads 15x19 (100 ct)'],
    'software': ['Mobile Service Orders Subscription', 'Hosted Reporting Services', 'ERP Financials Annual Fees', 'Content Manager Annual Fees',
                 'Utility Billing Module Maintenance', 'Cloud Backup 2 TB Annual', 'Help Desk Seat Licence', 'Data Migration Services (hours)'],
    'lab': ['Total Coliform / E. coli (P/A)', 'Nitrate as N, EPA 353.2', 'Lead & Copper, EPA 200.8', 'Total Organic Carbon',
            'Haloacetic Acids (HAA5)', 'pH, field', 'Sample disposal fee', 'Sampling kit & shipping'],
    'fleet': ['Oil change synthetic 5W-30', 'Brake pads front (pair)', 'Tire 265/70R17 all-terrain', 'Wiper blades 22"', 'Battery Group 65 850CCA',
              'Diagnostic labour (hrs)', 'Cabin air filter', 'Alignment, 4-wheel'],
    'food': ['Cheeseburger', 'Fries lg', 'Iced tea', 'Buffet adult', 'Coffee', 'Garden salad', 'Chicken tenders 5pc', 'Dessert bar', 'Soft drink'],
    'hardware': ['Gorilla wall repair kit', '2-in nylon brush', 'Drywall screws 1-5/8" 1lb', 'Painters tape 1.88" x 60yd',
                 'Extension cord 25ft 14/3', 'Caulk white 10.1 oz', 'Utility knife retractable', 'Shop towels 200 ct'],
}
CENTS = Decimal('0.01')


def money(x):
    return Decimal(x).quantize(CENTS, ROUND_HALF_UP)


def lookalike_id(rng, pattern):
    """Fill a pattern: 'A' = letter, '9' = digit, '#' = a deliberately confusable character, anything else literal."""
    out = []
    for c in pattern:
        if c == 'A':
            out.append(rng.choice('ABCDEFGHJKMNPRSTUVWXYZ'))  # no I, L, O
        elif c == '9':
            out.append(rng.choice('0123456789'))
        elif c == '#':
            out.append(rng.choice(LOOK))
        else:
            out.append(c)
    return ''.join(out)


def day(rng, start=date(2025, 1, 6), span=420):
    return start + timedelta(days=rng.randrange(span))


def lines(rng, domain, n, credit_chance=0.12):
    out = []
    for i in range(n):
        q = rng.choice([1, 1, 2, 3, 4, 5, 6, 8, 10, 12, 24, 36]) if domain != 'software' else rng.choice([1, 1, 1, 12])
        if domain in ('fleet', 'software') and rng.random() < 0.3:
            q = Decimal(rng.choice(['0.5', '1.5', '2.25', '3.75']))
        price = money(rng.choice([rng.uniform(0.4, 9), rng.uniform(9, 90), rng.uniform(90, 2400)]))
        amt = money(Decimal(q) * price)
        desc = rng.choice(CATALOG[domain])
        detail = None
        if rng.random() < 0.35:  # wrapped detail line under the description (not part of the description value)
            detail = rng.choice([f'Cycle: {day(rng):%m/%d/%Y} - {day(rng):%m/%d/%Y}', f'Item # {lookalike_id(rng, "99#9#99")}',
                                 f'Ship date {day(rng):%m/%d/%y}  Lot {lookalike_id(rng, "A#9#9")}', 'Backordered qty shipped separately'])
        if rng.random() < credit_chance and i > 0:  # a credit / discount line
            desc, q, price = rng.choice(['Credit - returned item', 'Discount 10%', 'Promotional credit']), 1, -money(rng.uniform(5, 150))
            amt = price
        out.append({'description': desc, 'quantity': float(q), 'unit_price': float(price), 'amount': float(amt), '_detail': detail})
    return out


def invoice(rng, domain, n_lines, currency='USD', tax=True, due=True, po=True):
    items = lines(rng, domain, n_lines)
    sub = money(sum(Decimal(str(x['amount'])) for x in items))
    taxv = money(sub * Decimal(rng.choice(['0.0625', '0.07', '0.0825', '0.0925']))) if tax else None
    ship = money(rng.uniform(8, 95)) if rng.random() < 0.4 else None
    total = sub + (taxv or 0) + (ship or 0)
    d = day(rng)
    truth = {'vendor_name': company(rng, domain), 'invoice_number': lookalike_id(rng, rng.choice(['9##9#9', 'INV-9##9#9', 'A9-#9#9#'])),
             'invoice_date': d.isoformat(), 'due_date': (d + timedelta(days=rng.choice([10, 15, 30, 45]))).isoformat() if due else None,
             'purchase_order_number': lookalike_id(rng, rng.choice(['PO-9#9#9', '99##9', 'P#9#9#9'])) if po else None,
             'currency': currency, 'subtotal': float(sub), 'tax_total': float(taxv) if taxv is not None else None,
             'total_amount': float(money(total)), 'line_items': [{k: v for k, v in x.items() if not k.startswith('_')} for x in items]}
    extra = {'details': [x['_detail'] for x in items], 'shipping': float(ship) if ship else None,
             'order_number': lookalike_id(rng, '9##9#9#'), 'customer_number': lookalike_id(rng, '#9#9#9#'),
             'ship_date': (d - timedelta(days=rng.randrange(1, 9))).isoformat(), 'previous_balance': float(money(rng.uniform(0, 4000))),
             'bill_to': f'{rng.choice(TOWNS)} {rng.choice(BUYERS)}', 'contact': person(rng), 'street': street(rng)}
    return truth, extra


def purchase_order(rng, domain, n_lines):
    items = lines(rng, domain, n_lines, credit_chance=0)
    total = money(sum(Decimal(str(x['amount'])) for x in items))
    truth = {'po_number': lookalike_id(rng, rng.choice(['9##9#9#', 'PO#9#9#9', '99-9##9'])), 'po_date': day(rng).isoformat(),
             'vendor_name': company(rng, domain), 'buyer_name': f'{rng.choice(TOWNS)} {rng.choice(BUYERS)}', 'total_amount': float(total),
             'line_items': [{k: v for k, v in x.items() if not k.startswith('_')} for x in items]}
    extra = {'details': [x['_detail'] for x in items], 'requisition_number': lookalike_id(rng, '9##9#9#'),
             'contact': person(rng), 'vendor_number': lookalike_id(rng, '#9#9#9'), 'street': street(rng)}
    return truth, extra


def utility_bill(rng):
    unit = rng.choice(['kWh', 'kWh', 'therms', 'gallons'])
    prov = f"{rng.choice(TOWNS)} {dict(kWh=rng.choice(['Electric Cooperative', 'Power & Light', 'Public Utility District', 'Municipal Electric']), therms=rng.choice(['Gas Company', 'Natural Gas Utility']), gallons=rng.choice(['Water & Sewer', 'Municipal Water Authority']))[unit]}"
    start = day(rng)
    end = start + timedelta(days=rng.choice([28, 29, 30, 31, 32]))
    usage = rng.randrange(180, 2400) if unit != 'gallons' else rng.randrange(1200, 18000)
    charges = money(usage * Decimal(str(rng.uniform(0.06, 0.21))))
    prev = money(rng.uniform(0, 400))
    paid = prev if rng.random() < 0.7 else money(rng.uniform(0, float(prev)))
    due_amt = charges + prev - paid
    truth = {'provider_name': prov, 'account_number': lookalike_id(rng, rng.choice(['9#9#9#9#9#', '99-##9#9-9#', '#9#9 #9#9 9#9'])),
             'service_address': street(rng), 'bill_date': (end + timedelta(days=3)).isoformat(),
             'billing_period_start': start.isoformat(), 'billing_period_end': end.isoformat(),
             'due_date': (end + timedelta(days=24)).isoformat(), 'amount_due': float(money(due_amt)), 'usage_quantity': float(usage), 'usage_unit': unit}
    extra = {'current_charges': float(charges), 'previous_balance': float(prev), 'payment_received': float(paid),
             'meter_number': lookalike_id(rng, '#9#9#9#9'), 'prior_usage': rng.randrange(150, 2600), 'customer': person(rng),
             'history': [rng.randrange(150, 2600) for _ in range(13)]}
    return truth, extra


def receipt(rng, domain, n_lines):
    items = [{'description': rng.choice(CATALOG[domain]), 'amount': float(money(rng.uniform(1.5, 24 if domain == 'food' else 60)))} for _ in range(n_lines)]
    sub = money(sum(Decimal(str(x['amount'])) for x in items))
    tax = money(sub * Decimal('0.0825'))
    total = sub + tax
    truth = {'merchant_name': (f"{rng.choice(SURNAMES)}'s {rng.choice(['Diner', 'Grill', 'Family Restaurant', 'Buffet', 'Coffee House', 'Burger Stop'])}" if domain == 'food' else f"{rng.choice(TOWNS)} {rng.choice(['Hardware', 'Home Center', 'Lumber & Hardware', 'Building Supply'])}"), 'transaction_date': day(rng).isoformat(), 'subtotal': float(sub), 'tax_total': float(tax),
             'total_amount': float(total), 'payment_method': rng.choice(['VISA', 'MASTERCARD', 'AMEX', 'CASH', 'DEBIT']), 'line_items': items}
    tender = money(float(total) + rng.choice([0, 0.37, 4.21, 20 - float(total) % 20]))
    extra = {'time': f'{rng.randrange(6, 22):02d}:{rng.randrange(60):02d}', 'transaction_id': lookalike_id(rng, '9#9#9#9#9'),
             'store_number': lookalike_id(rng, '#9#9'), 'tendered': float(tender), 'change': float(money(tender - total)),
             'card_last4': lookalike_id(rng, '9999'), 'tip_line': rng.random() < 0.5, 'cashier': person(rng).upper()}
    return truth, extra


# ---- medical
ICD10 = ['E11.9', 'I10', 'J06.9', 'M54.50', 'Z00.00', 'E78.5', 'K21.9', 'R51.9', 'F41.1', 'J45.909', 'N39.0', 'M25.561', 'Z23',
         'R05.9', 'L03.115', 'E66.9', 'G43.909', 'M17.11', 'H52.13', 'R10.13', 'S93.401A', 'Z79.4', 'E03.9', 'B34.9']
CPT = [('99213', 95, 160, None), ('99214', 140, 230, None), ('99203', 120, 190, None), ('99204', 190, 290, None), ('36415', 8, 25, None),
       ('85025', 18, 45, None), ('80053', 28, 65, None), ('81002', 6, 15, None), ('93000', 35, 85, None), ('90686', 22, 45, None),
       ('90471', 18, 35, None), ('71046', 60, 140, '26'), ('97110', 38, 80, 'GP'), ('20610', 90, 180, 'RT'), ('J1100', 4, 12, None),
       ('99214', 140, 230, '25'), ('73610', 55, 120, 'LT'), ('G0439', 150, 210, None)]
PLANS = ['Health Plan', 'Community Health Plan', 'Medical Assistance', 'Medicaid Program', 'Health Cooperative', 'Care Network']
PRACTICES = ['Family Medicine', 'Internal Medicine Associates', 'Orthopedic Clinic', 'Pediatrics', 'Urgent Care', 'Physical Therapy',
             'Medical Group', 'Primary Care']


def npi(rng):
    """10-digit NPI with a valid Luhn check digit (prefix 80840, as the NPI standard specifies)."""
    body = [rng.choice('12')] + [str(rng.randrange(10)) for _ in range(8)]
    digits = [int(c) for c in '80840' + ''.join(body)]
    total = sum(d if i % 2 else (d * 2 - 9 if d * 2 > 9 else d * 2) for i, d in enumerate(reversed(digits)))
    return ''.join(body) + str((10 - total % 10) % 10)


def practice(rng):
    return rng.choice([f'{rng.choice(TOWNS)} {rng.choice(PRACTICES)}', f'{rng.choice(SURNAMES)} {rng.choice(PRACTICES)}',
                       f'{rng.choice(SURNAMES)} & {rng.choice(SURNAMES)} {rng.choice(PRACTICES)}'])


def medical_claim(rng, n_lines):
    first, last = rng.choice(FIRST), rng.choice(SURNAMES)
    mid = rng.choice('ABCDEFGHJKLMNPRSTW')
    dob = date(rng.randrange(1938, 2016), rng.randrange(1, 13), rng.randrange(1, 29))
    dx = rng.sample(ICD10, rng.randint(1, 5))
    svc = day(rng)
    lines = []
    for i in range(n_lines):
        code, lo, hi, mod = rng.choice(CPT)
        units = rng.choice([1, 1, 1, 1, 2, 3, 4]) if code in ('97110', 'J1100', '36415') else 1
        each = money(rng.uniform(lo, hi))
        lines.append({'service_date': (svc + timedelta(days=rng.choice([0, 0, 0, 7, 14]) if i else 0)).isoformat(),
                      'procedure_code': code, 'modifier': mod, 'units': float(units), 'charges': float(money(each * units))})
    total = money(sum(Decimal(str(x['charges'])) for x in lines))
    paid = money(total * Decimal(rng.choice(['0.2', '0.1']))) if rng.random() < 0.25 else None
    truth = {'patient_name': f'{last}, {first} {mid}', 'patient_birth_date': dob.isoformat(),
             'insured_id': lookalike_id(rng, rng.choice(['A#9A#99#9#', '9##9#9#9A', 'W#9#9#9#9#'])),
             'patient_account_number': lookalike_id(rng, rng.choice(['99#9#9', 'A9#9#9#', '9#9-9#9#'])),
             'diagnosis_codes': dx, 'service_lines': lines, 'federal_tax_id': f'{rng.randrange(10, 99)}-{rng.randrange(1000000, 9999999)}',
             'billing_provider_name': practice(rng), 'billing_provider_npi': npi(rng), 'total_charge': float(total),
             'amount_paid': float(paid) if paid is not None else None}
    extra = {'sex': rng.choice('MF'), 'street': street(rng).upper(), 'town': rng.choice(TOWNS).upper(), 'zip': f'{rng.randrange(10000, 99999)}',
             'phone': f'555 {rng.randrange(100, 999)}-{rng.randrange(1000, 9999)}', 'insured_name': f'{last}, {rng.choice(FIRST)}' if rng.random() < 0.3 else None,
             'payer': f'{rng.choice(TOWNS)} {rng.choice(PLANS)}', 'group_number': lookalike_id(rng, '9#9#9'),
             'referring': f'{rng.choice(FIRST)} {rng.choice(SURNAMES)} MD', 'referring_npi': npi(rng), 'facility_npi': npi(rng),
             'rendering_npi': npi(rng), 'pos': rng.choice(['11', '11', '22', '02']), 'pointers': ['ABCD'[:rng.randint(1, min(4, len(dx)))] for _ in lines],
             'prior_auth': lookalike_id(rng, 'A9#9#9#9') if rng.random() < 0.4 else None, 'onset': (svc - timedelta(days=rng.randrange(2, 60))).isoformat(),
             'signed': (svc + timedelta(days=rng.randrange(1, 12))).isoformat(), 'provider_street': street(rng).upper(),
             'provider_town': rng.choice(TOWNS).upper(), 'signer': f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}',
             # the form prints ICD-10 codes without the decimal point; either way of writing the code is the same code
             'alternates': {f'diagnosis_codes[{i}]': [c.replace('.', '')] for i, c in enumerate(dx)}}
    return truth, extra


def remittance(rng, n_claims):
    paid_date = day(rng, date(2025, 2, 3), 380)
    claims = []
    surnames = rng.sample(SURNAMES, n_claims)  # one patient per claim, as on most remittances
    for k in range(n_claims):
        billed = money(rng.choice([rng.uniform(40, 260), rng.uniform(260, 1800)]))
        status = rng.choices(['PAID', 'DENIED', 'SUSPENDED'], [7, 2, 1])[0]
        allowed = money(billed * Decimal(str(rng.uniform(0.45, 0.92))))
        deduct = money(rng.choice([0, 0, 0, rng.uniform(10, 120)]))
        coins = money(allowed * Decimal('0.2')) if rng.random() < 0.4 else money(0)
        paid = max(money(allowed - deduct - coins), money(0)) if status == 'PAID' else money(0)
        svc = paid_date - timedelta(days=rng.randrange(14, 120))
        claims.append({'patient_name': f'{surnames[k].upper()} {rng.choice(FIRST).upper()}',
                       'claim_number': lookalike_id(rng, rng.choice(['99#9#9#9#9#99', '9#9#9#99#9#9'])), 'service_date': svc.isoformat(),
                       'billed_amount': float(billed), 'paid_amount': float(paid), 'status': status,
                       '_allowed': float(allowed), '_deduct': float(deduct), '_coins': float(coins), '_member_id': lookalike_id(rng, '9#9#9#9#9#A#'),
                       '_account': lookalike_id(rng, '9#9#9#'), '_code': rng.choice(['0469', '0036', '0602', '0011', '0590', '0193']),
                       '_proc': rng.choice(CPT)[0], '_to': (svc + timedelta(days=rng.choice([0, 0, 1, 3]))).isoformat()})
    order = {'PAID': 0, 'DENIED': 1, 'SUSPENDED': 2}
    claims.sort(key=lambda c: order[c['status']])
    total = money(sum(Decimal(str(c['paid_amount'])) for c in claims))
    truth = {'payer_name': f'{rng.choice(TOWNS)} {rng.choice(PLANS)}', 'provider_name': practice(rng),
             'provider_number': lookalike_id(rng, '#9#9#9#9#'), 'payment_number': lookalike_id(rng, '9#9#9#9#'),
             'payment_date': paid_date.isoformat(), 'total_paid': float(total),
             'claims': [{k: v for k, v in c.items() if not k.startswith('_')} for c in claims]}
    extra = {'claims': claims, 'seq_number': lookalike_id(rng, '9#9#9#9#'), 'npi': npi(rng), 'street': street(rng).upper(),
             'town': rng.choice(TOWNS).upper(), 'billed_total': float(money(sum(Decimal(str(c['billed_amount'])) for c in claims))),
             'withheld': float(money(rng.uniform(0, 40))) if rng.random() < 0.3 else 0.0}
    return truth, extra
