"""Logistics area: CBP Form 7501 entry summaries and straight bills of lading (short form).
GENERATORS = {type: fn(rng, n) -> (truth, extra)}; see TEMPLATE_GUIDE.md."""
from datetime import timedelta
from decimal import Decimal

from records import FIRST, SURNAMES, TOWNS, day, lookalike_id, money, person, street

# ---- customs entry (CBP 7501)
# (HTSUS number, description as broker software abbreviates it, general duty rate %, HTSUS unit)
HTS = [('8471.30.0100', 'PORTABLE ADP MACHINES <10KG', '0', 'NO'), ('6109.10.0012', "MEN'S T-SHIRTS,COTTON,KNIT", '16.5', 'DOZ'),
       ('6110.20.2079', 'SWEATERS,PULLOVERS,COTTON,KNT', '16.5', 'DOZ'), ('6403.99.6075', 'FOOTWEAR,LEATHER UPPERS,OTHER', '8.5', 'PRS'),
       ('6402.99.4060', 'FOOTWEAR,RUBBER/PLASTIC,OTHER', '6', 'PRS'), ('7326.90.8688', 'ARTICLES OF IRON/STEEL,NESOI', '2.9', 'KG'),
       ('9403.60.8081', 'WOODEN FURNITURE,NESOI', '0', 'NO'), ('3924.10.4000', 'TABLEWARE/KITCHENWARE,PLASTIC', '3.4', 'X'),
       ('4202.92.3131', 'TRAVEL BAGS,OUTER SURF TEXTILE', '17.6', 'NO'), ('6912.00.4810', 'CERAMIC TABLEWARE,OTHER', '9.8', 'DOZ'),
       ('8302.42.3065', 'BASE METAL MOUNTINGS,FURNITURE', '3.9', 'X'), ('8414.51.3000', 'TABLE/FLOOR/WALL FANS,<125W', '4.7', 'NO'),
       ('8504.40.9580', 'STATIC CONVERTERS,OTHER', '1.5', 'NO'), ('8544.42.9090', 'INSULATED CONDUCTORS W/CONNECTR', '2.6', 'KG'),
       ('9503.00.0073', 'TOYS,OTHER,AGE 3 & OVER', '0', 'X'), ('3304.99.5000', 'BEAUTY OR MAKE-UP PREPS,OTHER', '0', 'X'),
       ('6302.60.0020', 'TOWELS,TERRY,COTTON', '9.1', 'KG'), ('7615.10.7130', 'ALUMINUM COOKING WARE,CAST', '3.1', 'NO'),
       ('8467.21.0030', 'DRILLS,ELECTROMECHANICAL,ROTARY', '1.7', 'NO'), ('8205.59.8000', 'HAND TOOLS,BASE METAL,NESOI', '5.3', 'X'),
       ('9506.91.0030', 'EXERCISE EQUIPMENT,OTHER', '4.6', 'X'), ('6204.62.4011', "WOMEN'S TROUSERS,COTTON,NT KNT", '16.6', 'DOZ'),
       ('8708.30.5090', 'BRAKES & PARTS,MOTOR VEHICLES', '2.5', 'X'), ('9401.61.6011', 'UPHOLSTERED SEATS,WOOD FRAME', '0', 'NO'),
       ('9405.11.6010', 'LED CEILING LUMINAIRES,BASE MTL', '3.9', 'NO'), ('8516.71.0020', 'COFFEE MAKERS,ELECTROTHERMIC', '2.7', 'NO')]
COUNTRIES = {'CN': ('SHANGHAI', '57035'), 'VN': ('HAI PHONG', '55201'), 'KR': ('PUSAN', '58023'), 'TW': ('KAOHSIUNG', '58309'),
             'IN': ('NHAVA SHEVA', '53313'), 'TH': ('LAEM CHABANG', '54900'), 'MY': ('PORT KELANG', '55700'),
             'IT': ('GENOA', '47527'), 'DE': ('HAMBURG', '42879'), 'MX': ('MANZANILLO', '20195'), 'TR': ('MERSIN', '48931')}
PORTS = ['2704', '4601', '5301', '1001', '3002', '1703', '2709', '5201', '1601', '2809', '3901', '1401']
CARRIERS_SEA = ['EVER LUCENT', 'YM WELLNESS', 'CMA CGM RIGOLETTO', 'OOCL BRUSSELS', 'MSC ARIANE', 'HYUNDAI PRIDE', 'MAERSK KOLKATA',
                'ONE HARMONY', 'COSCO GLORY']
IMPORT_FORMS = ['{s} Imports LLC', '{s} & {s2} Trading Co.', '{town} Home Goods Inc.', '{s} Distribution Group', '{s} Brands USA Inc.',
                '{s}-{s2} Global Sourcing', '{town} Outfitters Inc.', '{s} Housewares Corp.']


def entry_check_digit(filer, serial):
    """Entry number check digit: filer-code letters map A-I/J-R to 1-9 and S-Z to 2-9, then a Luhn mod-10 over the
    filer code and 7-digit serial (as CBP's entry number check digit is computed)."""
    def val(c):
        if c.isdigit():
            return int(c)
        k = ord(c) - 65
        return k % 9 + 1 if k < 18 else k - 16
    digits = [val(c) for c in filer + serial]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            d = d - 9 if d > 9 else d
        total += d
    return str((10 - total % 10) % 10)


def importer_name(rng):
    s, s2 = rng.sample(SURNAMES, 2)
    return rng.choice(IMPORT_FORMS).format(s=s, s2=s2, town=rng.choice(TOWNS))


def ein_importer(rng):
    return f'{rng.randrange(10, 99)}-{lookalike_id(rng, "9999999")}{rng.choice(["00", "00", "00", "01", "02"])}'


def customs_entry(rng, n):
    filer = lookalike_id(rng, rng.choice(['#A#', 'AA#', '9A#', '#9#', 'AAA']))
    serial = lookalike_id(rng, '00' + '#' * 5).replace('B', '8').replace('S', '5').replace('Z', '2').replace('G', '6')
    entry_number = f'{filer}-{serial}-{entry_check_digit(filer, serial)}'
    origin = rng.choice(list(COUNTRIES))
    export_country = origin if rng.random() < 0.7 else rng.choice([c for c in COUNTRIES if c != origin])
    mode = rng.choice(['11', '11', '11', '40'])  # vessel (pays HMF) or air
    export_date = day(rng)
    import_date = export_date + timedelta(days=rng.randrange(12, 38) if mode == '11' else rng.randrange(1, 4))
    entry_date = import_date + timedelta(days=rng.choice([-3, -2, -1, 0, 0, 1, 2, 4]))
    summary_date = entry_date + timedelta(days=rng.randrange(1, 10))
    lines = []
    pool = rng.sample(HTS, min(n, len(HTS)))
    for i in range(n):
        code, desc, rate, unit = pool[i % len(pool)]
        value = rng.choice([rng.randrange(90, 1400), rng.randrange(1400, 18000), rng.randrange(18000, 64000)])
        duty = money(Decimal(value) * Decimal(rate) / 100)
        gw = max(2, int(value / rng.uniform(3, 30)))
        net = {'KG': gw - rng.randrange(0, max(1, gw // 10)), 'DOZ': max(1, value // rng.randrange(20, 90)),
               'PRS': max(1, value // rng.randrange(6, 40)), 'NO': max(1, value // rng.randrange(8, 300)), 'X': None}[unit]
        lines.append({'htsus_number': code, 'description': desc, 'entered_value': float(value), 'duty_rate': float(Decimal(rate)),
                      'duty_amount': float(duty), '_gw': gw, '_net': net, '_unit': unit,
                      '_chgs': int(value * rng.uniform(0.02, 0.09)) + 1})
    total_value = sum(int(x['entered_value']) for x in lines)
    mpf = min(max(money(Decimal(total_value) * Decimal('0.003464')), Decimal('32.71')), Decimal('634.62'))
    hmf = money(Decimal(total_value) * Decimal('0.00125')) if mode == '11' else Decimal('0')
    duty_total = money(sum(Decimal(str(x['duty_amount'])) for x in lines))
    for x in lines:  # per-line prorated fees, printed under each line as distractors
        x['_mpf'] = float(money(mpf * Decimal(int(x['entered_value'])) / total_value))
        x['_hmf'] = float(money(Decimal(int(x['entered_value'])) * Decimal('0.00125'))) if mode == '11' else None
    fees = mpf + hmf
    s, s2 = rng.sample(SURNAMES, 2)
    port = rng.choice(PORTS)
    truth = {'entry_number': entry_number, 'entry_date': entry_date.isoformat(), 'port_code': port,
             'importer_of_record_name': importer_name(rng), 'importer_number': ein_importer(rng),
             'country_of_origin': origin, 'total_entered_value': float(total_value), 'total_duty': float(duty_total),
             'total_other_fees': float(fees), 'total_amount': float(duty_total + fees),
             'line_items': [{k: v for k, v in x.items() if not k.startswith('_')} for x in lines]}
    mid_word = lambda: rng.choice(['SHE', 'NIN', 'GUA', 'HAN', 'TAI', 'DON', 'KIM', 'BIN', 'FOS', 'LUC', 'MAR', 'SUN'])
    extra = {
        'lines': lines, 'filer': filer, 'serial': serial, 'mode': mode, 'export_country': export_country,
        'summary_date': summary_date.isoformat(), 'import_date': import_date.isoformat(), 'export_date': export_date.isoformat(),
        'entry_type': rng.choice(['01', '01', '01', '11', '03']), 'surety': lookalike_id(rng, '9#9'), 'bond_type': rng.choice(['8', '8', '9']),
        'carrier': rng.choice(CARRIERS_SEA) if mode == '11' else rng.choice(['KOREAN AIR CARGO', 'CATHAY CARGO', 'LUFTHANSA CARGO', 'EVA AIR CARGO']),
        'bl': lookalike_id(rng, rng.choice(['AAAA#9#9#9#9#9', 'AAAA#9#9#9#9']) if mode == '11' else '9#9-9#9#9#9#'),
        'house_bl': lookalike_id(rng, 'AAAAA#9#9#9#9'),
        'mid': f'{origin}{mid_word()}{mid_word()}{rng.randrange(1, 9999)}{mid_word()}',
        'it_number': lookalike_id(rng, '9#9#9#9#9') if rng.random() < 0.5 else None,
        'lading': COUNTRIES[export_country][1], 'lading_name': COUNTRIES[export_country][0],
        'unlading': port if rng.random() < 0.6 else rng.choice(PORTS),
        'goods_location': lookalike_id(rng, rng.choice(['A#9#', 'A9#9'])),
        'consignee_number': 'SAME' if rng.random() < 0.45 else ein_importer(rng),
        'reference': lookalike_id(rng, 'AA#9#9#9') if rng.random() < 0.5 else '',
        'consignee': importer_name(rng) if rng.random() < 0.6 else None,
        'importer_street': street(rng).upper(), 'importer_town': rng.choice(TOWNS).upper(), 'importer_zip': f'{rng.randrange(10000, 99999)}',
        'consignee_street': street(rng).upper(), 'consignee_town': rng.choice(TOWNS).upper(), 'consignee_zip': f'{rng.randrange(10000, 99999)}',
        'invoice': f'{lookalike_id(rng, "9#9")}/{lookalike_id(rng, "AA9#9#9#")}',
        'cartons': rng.randrange(12, 1400), 'gross_kg': sum(x['_gw'] for x in lines),
        'mpf': float(mpf), 'hmf': float(hmf),
        'declarant': f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}', 'declarant_title': rng.choice(['ATTY-IN-FACT', 'LICENSED BROKER', 'BROKER']),
        'broker': f'{s} {rng.choice(["Customs Brokerage Inc.", "Customs Brokers", "Global Logistics Inc.", "Trade Services LLC"])}',
        'broker_street': street(rng).upper(), 'broker_town': rng.choice(TOWNS).upper(),
        'broker_phone': f'555{rng.randrange(1000000, 9999999)}',
        # broker file no. repeats the entry serial, the way broker software numbers its files
        'file_no': f'{lookalike_id(rng, "9#9#9")} / {serial}',
        'alternates': {f'line_items[{i}].duty_rate': ['FREE', 'Free'] for i, x in enumerate(lines) if x['duty_rate'] == 0},
    }
    return truth, extra


# ---- bill of lading
CARRIER_FORMS = ['{s} Freight Lines', '{s} Motor Express', '{town} Transfer & Storage', '{s} Transport Inc.', '{s} & {s2} Trucking',
                 'Great {town} Express', '{s} Freightways', '{town} Carriers LLC']
SHIPPER_FORMS = ['{s} Manufacturing Co.', '{town} Paper Products', '{s} Industries Inc.', '{s} & {s2} Foods', '{town} Plastics LLC',
                 '{s} Packaging Corp.', '{s} Home Furnishings', '{town} Chemical Supply']
CONSIGNEE_FORMS = ['{s} Distribution Center', '{town} Wholesale Grocers', '{s} Building Supply', '{s} Retail DC #{n}',
                   '{town} Hardware Cooperative', '{s} & {s2} Warehouse', '{town} Restaurant Supply']
# (description, NMFC item-sub or None, class, handling unit type, typical package type, lb per HU range, hazmat)
COMMODITIES = [('PAPER TOWELS, ROLLS IN CARTONS', '153310-02', '70', 'PLT', 'CTN', (380, 900), False),
               ('PLASTIC ARTICLES, NOI, IN BOXES', '156600-03', '85', 'PLT', 'BOX', (300, 1100), False),
               ('CANNED GOODS, FOODSTUFFS', '68955', '55', 'PLT', 'CS', (1200, 2200), False),
               ('FURNITURE, KD, IN CARTONS', '79300-05', '125', 'PLT', 'CTN', (180, 650), False),
               ('HARDWARE, NOI, BOLTS & NUTS', '109810', '55', 'SKD', 'BOX', (900, 2000), False),
               ('PAINT, LIQUID, IN CANS, UN1263, 3, PG III', '149980-04', '55', 'PLT', 'CS', (800, 1600), True),
               ('CLEANING COMPOUND, UN1760, 8, PG III', '48580-02', '60', 'PLT', 'DRM', (900, 1800), True),
               ('PAPER CUPS & LIDS', '150650', '92.5', 'PLT', 'CTN', (150, 420), False),
               ('AUTO PARTS, NOI', '7030', '85', 'CRT', 'PCS', (120, 700), False),
               ('LAWN & GARDEN TOOLS', '86020-02', '77.5', 'PLT', 'CTN', (250, 800), False),
               ('ELECTRIC FANS, BOXED', '68340-03', '100', 'PLT', 'CTN', (160, 520), False),
               ('BOTTLED WATER, PLASTIC BOTTLES', '41160', '65', 'PLT', 'CS', (1800, 2400), False),
               ('STEEL SHELVING, KD', '79750', '70', 'SKD', 'BDL', (600, 1500), False),
               ('PET FOOD, DRY, IN BAGS', '68510', '50', 'PLT', 'BAG', (1500, 2200), False),
               ('LIGHTING FIXTURES, ELECTRIC', None, '150', 'PLT', 'CTN', (120, 380), False),
               ('ROOFING ASPHALT, UN1999, 3, PG III', '149600', '55', 'PLT', 'PAIL', (1400, 2100), True)]


def scac(rng, name):
    letters = [w[0] for w in name.replace('&', '').split() if w[0].isalpha()]
    base = ''.join(letters)[:3].upper()
    while len(base) < 4:
        base += rng.choice('ABCDEFGHJKLMNPRSTUVWXYZ')
    return base


def gs1_bol(rng):
    """17-digit VICS BOL number: GS1 company prefix + serial + GS1 mod-10 check digit."""
    body = '0' + ''.join(rng.choice('0123456789') for _ in range(6)) + ''.join(rng.choice('0815726349') for _ in range(9))
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return body + str((10 - total % 10) % 10)


def bill_of_lading(rng, n):
    def name(forms):
        s, s2 = rng.sample(SURNAMES, 2)
        return rng.choice(forms).format(s=s, s2=s2, town=rng.choice(TOWNS), n=rng.randrange(2, 99))
    carrier = name(CARRIER_FORMS)
    terms = rng.choices(['Prepaid', 'Collect', 'Third Party'], [5, 2, 3])[0]
    ship = day(rng)
    items, hazmat = [], False
    pool = rng.sample(COMMODITIES, min(n, len(COMMODITIES)))
    for i in range(n):
        desc, nmfc, cls, hu, pkg, (lo, hi), hz = pool[i % len(pool)]
        q = rng.choice([1, 1, 2, 2, 3, 4, 6, 8, 12]) if hu != 'CRT' else rng.choice([1, 2])
        per_hu = rng.choice([12, 20, 24, 36, 40, 48, 60, 80])
        w = int(q * rng.randrange(lo, hi))
        hazmat = hazmat or hz
        items.append({'handling_units': float(q), 'package_type': hu, 'description': desc, 'nmfc_number': nmfc,
                      'freight_class': cls, 'weight': float(w), '_pkg_qty': q * per_hu if pkg != 'PCS' else q, '_pkg_type': pkg, '_hz': hz})
    items.sort(key=lambda x: not x['_hz'])  # hazardous materials are listed first, as 49 CFR 172.201 asks
    total_hu = sum(int(x['handling_units']) for x in items)
    total_w = sum(int(x['weight']) for x in items)
    pro = lookalike_id(rng, rng.choice(['9#9#9#9#9#', '#9#9#9#9#', '9#9-#9#9#9#']))
    bol = gs1_bol(rng) if rng.random() < 0.6 else lookalike_id(rng, rng.choice(['BL9#9#9#9', '9#9#9#9#', 'A#9#9#9-9']))
    truth = {'bol_number': bol, 'ship_date': ship.isoformat(), 'shipper_name': name(SHIPPER_FORMS), 'consignee_name': name(CONSIGNEE_FORMS),
             'carrier_name': carrier, 'scac': scac(rng, carrier), 'pro_number': pro, 'total_handling_units': float(total_hu),
             'total_weight': float(total_w), 'freight_terms': terms,
             'line_items': [{k: v for k, v in x.items() if not k.startswith('_')} for x in items]}
    # customer order info (VICS): order numbers with cartons and net weight (no pallet weight), a near-miss of the totals
    n_orders = rng.randint(1, min(4, max(1, n)))
    pk = sum(x['_pkg_qty'] for x in items)
    cuts = sorted(rng.sample(range(1, pk), n_orders - 1)) if pk > n_orders else []
    order_pk = [b - a for a, b in zip([0] + cuts, cuts + [pk])] or [pk]
    net = total_w - 42 * total_hu
    orders = []
    for k, p in enumerate(order_pk):
        orders.append({'number': lookalike_id(rng, rng.choice(['9#9#9#9#', 'PO-9#9#9#', '#9#9#9#9#9'])), 'packages': p,
                       'weight': int(net * p / pk), 'pallet': rng.random() < 0.6, 'info': rng.choice(['', 'DEPT 0' + str(rng.randrange(10, 99)), 'STORE ' + str(rng.randrange(100, 999)), 'MARK FOR DC ' + str(rng.randrange(1, 60))])})
    if orders:
        orders[-1]['weight'] = net - sum(o['weight'] for o in orders[:-1])
    extra = {
        'lines': items, 'orders': orders, 'order_pkgs': pk, 'order_weight': net, 'hazmat': hazmat,
        'shipper_street': street(rng).upper(), 'shipper_town': rng.choice(TOWNS), 'shipper_zip': f'{rng.randrange(10000, 99999)}',
        'consignee_street': street(rng).upper(), 'consignee_town': rng.choice(TOWNS), 'consignee_zip': f'{rng.randrange(10000, 99999)}',
        'sid': lookalike_id(rng, '#9#9#9#'), 'cid': lookalike_id(rng, '9#9#9#') if rng.random() < 0.7 else '',
        'trailer': lookalike_id(rng, rng.choice(['9#9#9#', 'A9#9#9'])), 'seal': lookalike_id(rng, rng.choice(['9#9#9#9', 'A9#9#9#9'])),
        'third_party': name(SHIPPER_FORMS) if terms == 'Third Party' else None,
        'tp_street': street(rng).upper(), 'tp_town': rng.choice(TOWNS), 'tp_zip': f'{rng.randrange(10000, 99999)}',
        'emergency': f'(800) 555-{rng.randrange(1000, 9999)}', 'emergency_contract': lookalike_id(rng, 'ERC-9#9#9'),
        'shipper_no': lookalike_id(rng, '9#9#9#'), 'appointment': (ship + timedelta(days=rng.randrange(1, 6))).isoformat(),
        'instructions': rng.choice(['LIFTGATE REQUIRED AT DELIVERY', 'CALL 24 HRS BEFORE DELIVERY - APPT REQUIRED', 'DO NOT DOUBLE STACK',
                                    'INSIDE DELIVERY', 'DELIVER BY APPT ONLY - DOCK HRS 7A-2P', 'KEEP FROM FREEZING']),
        'driver': person(rng), 'shipper_signer': person(rng), 'cod': float(money(rng.uniform(150, 2500))) if rng.random() < 0.15 else None,
        'declared': rng.choice(['', '', '2.50 / LB', '$5,000 / SHIPMENT']),
        'pickup_time': f'{rng.randrange(7, 17):02d}:{rng.choice(["00", "15", "30", "45"])}',
        'alternates': {'freight_terms': {'Third Party': ['3rd Party', 'Third Party'], 'Prepaid': ['Prepaid'], 'Collect': ['Collect']}[terms]},
    }
    return truth, extra


GENERATORS = {'customs_entry': customs_entry, 'bill_of_lading': bill_of_lading}
