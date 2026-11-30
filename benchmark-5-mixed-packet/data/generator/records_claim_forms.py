"""Records for the claim file's own forms: the first notice of loss, the auto policy declarations, the state crash
report, the UB-04 hospital bill, the HIPAA release and the employer's lost wage verification. Every value is drawn
from the claim case or, where the case is silent, made up here from the case and the document's rng."""
import random
from datetime import date, datetime, timedelta

import case as cases
from b1_reuse import INJURY_ICD

b1, b1i = cases.b1, cases.b1i
FIRST, SURNAMES, TOWNS = cases.FIRST + cases.MORE_FIRST, cases.SURNAMES, cases.TOWNS


FEMALE = {'Dana', 'Mei', 'Aisha', 'Lucia', 'Bernadette', 'Priya', 'Ines', 'Margit', 'Thuy', 'Yolanda', 'Colette', 'Ingrid', 'Farida', 'Saoirse',
          'Junie', 'Noor', 'Tamsin', 'Rosalind', 'Lorna', 'Odalys', 'Halima', 'Marguerite'}


def _sex(name):
    return 'F' if name.split()[0] in FEMALE else 'M'


def _d(iso):
    return date.fromisoformat(iso)


def _us(d):
    return d.strftime('%m/%d/%Y')


def _name(rng):
    return f'{rng.choice(FIRST)} {rng.choice(SURNAMES)}'


def _veh(v):
    return f"{v['year']} {v['make']} {v['model']}"


def _dl(rng):
    return b1.lookalike_id(rng, rng.choice(['A999-999-99-999-9', 'WM99999999', 'A9999999']))


# Who did what, by kind of collision. The insured (unit 1) is at fault; the claimant (unit 2) was hurt.
COLLISION = {
    'rear-end': {'manner': (1, 'Front to Rear'), 'u1_man': (1, 'Straight Ahead'), 'u2_man': (4, 'Slowing/Stopped in Traffic'),
                 'u1_factor': (12, 'Followed Too Closely'), 'u1_dmg': (12, 'Front'), 'u2_dmg': (6, 'Rear'), 'fhe': (24, 'Motor Vehicle in Transport'),
                 'cite': ('WMRS 46.816', 'Following too closely'), 'loss_desc': 'IV rear-ended CV which was stopped for traffic'},
    'left-turn': {'manner': (3, 'Angle'), 'u1_man': (5, 'Turning Left'), 'u2_man': (1, 'Straight Ahead'),
                  'u1_factor': (8, 'Failed to Yield Right of Way - Turning Left'), 'u1_dmg': (1, 'Right Front'), 'u2_dmg': (11, 'Left Front'),
                  'fhe': (24, 'Motor Vehicle in Transport'), 'cite': ('WMRS 46.825(B)', 'Failure to yield right of way, left turn'),
                  'loss_desc': 'IV turned left in front of oncoming CV at intersection'},
    'intersection': {'manner': (3, 'Angle'), 'u1_man': (1, 'Straight Ahead'), 'u2_man': (1, 'Straight Ahead'),
                     'u1_factor': (19, 'Disregarded Traffic Signal'), 'u1_dmg': (12, 'Front'), 'u2_dmg': (3, 'Right Side'),
                     'fhe': (24, 'Motor Vehicle in Transport'), 'cite': ('WMRS 46.833(A)', 'Failure to obey traffic signal (red)'),
                     'loss_desc': 'IV entered intersection against red signal and struck CV broadside'},
    'sideswipe': {'manner': (5, 'Sideswipe - Same Direction'), 'u1_man': (7, 'Changing Lanes'), 'u2_man': (1, 'Straight Ahead'),
                  'u1_factor': (25, 'Improper Lane Change'), 'u1_dmg': (3, 'Right Side'), 'u2_dmg': (9, 'Left Side'),
                  'fhe': (24, 'Motor Vehicle in Transport'), 'cite': ('WMRS 46.804', 'Unsafe lane change'),
                  'loss_desc': 'IV changed lanes into CV traveling in adjacent lane'},
}
OPP = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}
WORD = {'N': 'northbound', 'S': 'southbound', 'E': 'eastbound', 'W': 'westbound'}
RIGHT_OF = {'N': 'E', 'E': 'S', 'S': 'W', 'W': 'N'}  # a car crossing from the driver's left travels toward the driver's right


def _light(t):
    h = int(t[:2])
    if 7 <= h < 18:
        return (1, 'Daylight')
    if h == 6:
        return (2, 'Dawn')
    if h == 18:
        return (3, 'Dusk')
    return (4, 'Dark - Lighted Roadway')


def _scene(c, rng=None):
    """The crash as both the loss notice and the crash report tell it: directions, weather, light. Seeded by the case,
    so every document in the file agrees."""
    rng = random.Random(f"scene-{c['seed']}")
    col = COLLISION[c['collision']]
    d1 = rng.choice('NSEW')
    if c['collision'] in ('rear-end', 'sideswipe'):
        d2 = d1
    elif c['collision'] == 'left-turn':
        d2 = OPP[d1]
    else:
        d2 = RIGHT_OF[d1]
    weather = rng.choice([(1, 'Clear')] * 4 + [(2, 'Cloudy')] * 2 + [(3, 'Rain'), (10, 'Fog, Smog, Smoke')])
    surface = (2, 'Wet') if weather[0] == 3 else (1, 'Dry')
    return {**col, 'd1': d1, 'd2': d2, 'weather': weather, 'surface': surface, 'light': _light(c['loss_time']),
            'speed_limit': rng.choice([25, 30, 35, 40, 45, 55]),
            'control': (1, 'Traffic Signal') if c['collision'] in ('intersection', 'left-turn') else rng.choice([(1, 'Traffic Signal'), (6, 'No Controls')])}


def _time12(t):
    return datetime.strptime(t, '%H:%M').strftime('%I:%M %p').lstrip('0')


def _description(c, sc, who='insured'):
    """The accident in the reporting party's words, as a call-center rep types it."""
    ins, cl = c['insured']['first'], c['claimant']['last']
    loc = c['location']
    road, cross = loc['road'], loc['cross']
    d1 = WORD[sc['d1']]
    return {
        'rear-end': f"IN states IN was {d1} on {road} near {cross} in {loc['town']}. Traffic ahead stopped suddenly and IV was unable to stop in time, "
                    f"striking the rear of CV driven by {c['claimant']['short']}. IN states roads were {sc['surface'][1].lower()}. CV driver said neck hurt, EMS called.",
        'left-turn': f"IN was {d1} on {road} and turning left onto {cross} on a green light (no arrow). IN states did not see oncoming CV until too late. "
                     f"Front of CV struck right front of IV in the intersection. Other driver ({cl}) taken to hospital by ambulance per IN.",
        'intersection': f"IN was {d1} on {road} at {cross}. IN states the light was yellow when entering intersection; police told IN the light was red. "
                        f"IV struck the side of CV crossing from IN's left. CV driver ({cl}) complained of pain at scene, transported.",
        'sideswipe': f"IN was {d1} on {road} near {cross} and moved into the right lane. IN states did not see CV in blind spot. "
                     f"Right side of IV made contact with left side of CV. Both vehicles pulled over. Other driver ({cl}) said they were hurt and went to the ER.",
    }[c['collision']]


def loss_notice(c, rng, spec):
    sc = _scene(c, rng)
    rep = _d(c['reported'])
    loss = _d(c['loss_date'])
    method = rng.choice(['Phone', 'Phone', 'Internet', 'Agent'])
    reporter = 'Insured' if method != 'Agent' or rng.random() < 0.3 else 'Agent'
    rtime = f'{rng.randrange(8, 19):02d}:{rng.randrange(0, 60):02d}:{rng.randrange(0, 60):02d}'
    n_notes = rng.randint(2, 9)
    csr = _name(rng)
    notes, when = [], datetime.combine(rep, datetime.strptime(rtime, '%H:%M:%S').time())
    pool = [
        ('FNOL', csr, f'Loss reported by {reporter.lower()} via {method.lower()}. Coverage verified, policy in force on DOL. Claim set up and assigned.'),
        ('COVG', 'SYSTEM', f'Auto coverage check passed. Listed vehicle {c["insured_vehicle"]["vin"][-6:]} on policy. No lapse.'),
        ('ASSN', 'SYSTEM', f'PD exposure assigned to {c["insurer"]["adjuster"]}. BI exposure assigned to {c["insurer"]["bi_adjuster"]}.'),
        ('CONT', c['insurer']['adjuster'], 'Contacted insured. Reviewed loss facts, confirmed recorded statement to be scheduled. Explained claim process.'),
        ('CONT', c['insurer']['bi_adjuster'], f'Left VM for claimant {c["claimant"]["short"]} at {c["claimant"]["phone"]}. Sent contact letter.'),
        ('POL', c['insurer']['adjuster'], f'Police report {c["police"]["report"]} requested from {c["police"]["agency"]}.'),
        ('VEH', c['insurer']['adjuster'], f'IV located at {c["tow"]["name"] if c["insured_vehicle"]["total_loss"] else "insured residence"}. Appraisal assignment sent.'),
        ('LIAB', c['insurer']['bi_adjuster'], 'Initial liability review: IV appears primarily at fault based on loss facts. Pending police report.'),
        ('RENT', c['insurer']['adjuster'], f'Rental set up with {c["rental"]["name"]} for insured per policy rental coverage.'),
        ('CONT', c['insurer']['bi_adjuster'], 'Claimant returned call. Advised treating at ER and will follow up with own doctor. Medical authorization mailed.'),
    ]
    for i, (code, who, txt) in enumerate(pool[:n_notes + 1]):
        if i < 3:
            when += timedelta(minutes=rng.randrange(3, 50))
        else:
            prev = when
            when = datetime.combine(when.date() + timedelta(days=rng.choice([0, 1, 1, 2])), datetime.min.time()) + timedelta(minutes=rng.randrange(8 * 60, 17 * 60))
            if when <= prev:
                when += timedelta(days=1)
            if when.weekday() >= 5:
                when += timedelta(days=7 - when.weekday())
        notes.append({'when': when.strftime('%m/%d/%Y %H:%M'), 'code': code, 'by': who, 'text': txt})
    pages = 3 if n_notes > 4 else 2
    pol = policy_declarations(c, None, {})
    title = rng.choice(['FIRST NOTICE OF LOSS - AUTO', 'AUTOMOBILE LOSS REPORT', 'Auto Loss Notice'])
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    driveable = not iv['total_loss'] and rng.random() < 0.6
    return {
        'title': title, 'scene': sc, 'reported': _us(rep), 'report_time': rtime, 'method': method, 'reporter': reporter, 'agency': pol['agent']['name'],
        'agency_code': pol['agent']['code'], 'csr': csr, 'csr_id': f'{csr.split()[0][0]}{csr.split()[1][:5].upper()}{rng.randrange(1, 9)}',
        'description': _description(c, sc), 'notes': notes, 'pages': pages, 'loss_dow': loss.strftime('%A'),
        'loss_time12': _time12(c['loss_time']), 'iv_damage': {'rear-end': 'Front bumper, hood, grille, radiator', 'left-turn': 'Right front fender, bumper, headlamp, wheel',
                                                             'intersection': 'Front end - bumper, hood, both headlamps, airbags deployed',
                                                             'sideswipe': 'Right side doors and quarter panel, mirror'}[c['collision']],
        'cv_damage': {'rear-end': 'Rear bumper, trunk lid, tail lamps', 'left-turn': 'Front end, left front fender', 'intersection': 'Right side doors, B-pillar',
                      'sideswipe': 'Left side doors, mirror, front fender'}[c['collision']],
        'driveable': driveable, 'iv_location': (c['tow']['name'] + ', ' + cases.one_line(c['tow']['address'])) if not driveable else 'Insured residence',
        'cv_policy': b1.lookalike_id(rng, rng.choice(['A99-9#9#9#9', '9#9#9#9#9', 'WM-9#9#9#9'])),
        'airbags': c['collision'] == 'intersection' or rng.random() < 0.2,
        'ems': f"{c['location']['town']} Fire Rescue", 'line': rng.choice(['Personal Auto', 'Personal Auto - Standard', 'Personal Auto - Preferred']),
        'severity': rng.choice(['Moderate', 'Moderate', 'Severe']) if iv['total_loss'] else rng.choice(['Minor', 'Moderate']),
        'cat': rng.choice(['', '', '', 'N']), 'office': f'{c["insurer"]["address"]["town"]} Claims Office', 'unit': f'PA{rng.randrange(10, 60)}',
        'pol': {k: pol[k] for k in ('start', 'end', 'bi', 'pd', 'med', 'comp_ded', 'coll_ded', 'rent_limit', 'tow_limit', 'agent', 'rows')},
        'reserves': {'coll': round(rng.uniform(2500, 9000), -2), 'pd': round(rng.uniform(3000, 9000), -2), 'bi': round(rng.uniform(5000, 25000), -3)},
        'printed': _us(rep + timedelta(days=rng.randrange(0, 30))), 'printed_by': _name(rng),
        'key': {'claim_number': c['claim_number'], 'policy_number': c['policy_number'], 'insured_name': c['insured']['name'],
                'loss_date': _us(loss), 'claimant_name': c['claimant']['name']},
    }


LIMITS = [('25,000/50,000', '25,000', 1.0), ('50,000/100,000', '50,000', 1.2), ('100,000/300,000', '100,000', 1.45), ('250,000/500,000', '100,000', 1.75)]
DISCOUNTS = ['Multi-Policy', 'Paperless', 'Paid in Full', 'Safe Driver', 'Anti-Theft Device', 'Multi-Car', 'Homeowner', 'Good Student',
             'Electronic Funds Transfer', 'Defensive Driver Course', 'Claim-Free 5 Years', 'Anti-Lock Brakes']


def policy_declarations(c, rng, spec):
    rng = random.Random(f"policy-{c['seed']}")  # the policy is one fact of the case: the loss notice reads its limits too
    start = _d(c['policy_term'][0])
    months = rng.choice([6, 6, 12])
    y, m = divmod(start.month - 1 + months, 12)
    end = start.replace(year=start.year + y, month=m + 1)
    ins = c['insured']
    loss = _d(c['loss_date'])
    drivers = [{'name': ins['name'], 'dob': ins['dob'], 'rel': 'Named Insured', 'dl': _dl(rng), 'status': 'Rated', 'points': 0,
                'licensed': str(_d(ins['dob']).year + 16 + rng.randrange(0, 3))}]
    if rng.random() < 0.55:
        sp = cases.human(rng, surname=ins['last'], dob_range=(_d(ins['dob']).year - 5, _d(ins['dob']).year + 5))
        while sp['first'] == ins['first']:
            sp = cases.human(rng, surname=ins['last'], dob_range=(_d(ins['dob']).year - 5, _d(ins['dob']).year + 5))
        drivers.append({'name': sp['name'], 'dob': sp['dob'], 'rel': 'Spouse', 'dl': _dl(rng), 'status': 'Rated', 'points': rng.choice([0, 0, 2]),
                        'licensed': str(_d(sp['dob']).year + 16 + rng.randrange(0, 4))})
    if rng.random() < 0.3 and _d(ins['dob']).year < 1985:
        k = cases.human(rng, surname=ins['last'], dob_range=(2006, 2009))
        while any(k['first'] == d['name'].split()[0] for d in drivers):
            k = cases.human(rng, surname=ins['last'], dob_range=(2006, 2009))
        drivers.append({'name': k['name'], 'dob': k['dob'], 'rel': 'Child', 'dl': _dl(rng), 'status': 'Rated', 'points': 0,
                        'licensed': str(_d(k['dob']).year + 16)})
    if rng.random() < 0.2:
        x = cases.human(rng)
        drivers.append({'name': x['name'], 'dob': x['dob'], 'rel': 'Other', 'dl': _dl(rng), 'status': 'Excluded', 'points': 0, 'licensed': ''})
    iv = c['insured_vehicle']
    vehicles = [{'year': iv['year'], 'make': iv['make'], 'model': f"{iv['model']} {iv['trim']}", 'vin': iv['vin'], 'body': iv['body'],
                 'use': rng.choice(['Commute', 'Pleasure', 'Commute']), 'miles': rng.choice([7500, 10000, 12000, 15000]), 'garage': ins['address']['zip'],
                 'symbol': f'{rng.randrange(10, 30)}/{rng.randrange(10, 30)}'}]
    if len(drivers) > 1 and rng.random() < 0.65:
        make, model, trims, body, engine, wmi, vds, (y0, y1), msrp = rng.choice(b1i.VEHICLES)
        yr = rng.randint(max(y0, 2012), y1)
        vehicles.append({'year': yr, 'make': make, 'model': f'{model} {rng.choice(trims)}', 'vin': b1i.vin(rng, wmi, vds, yr), 'body': body,
                         'use': rng.choice(['Pleasure', 'Commute']), 'miles': rng.choice([5000, 7500, 10000]), 'garage': ins['address']['zip'],
                         'symbol': f'{rng.randrange(10, 30)}/{rng.randrange(10, 30)}'})
    bi, pd, fac = rng.choice(LIMITS)
    med = rng.choice(['1,000', '2,500', '5,000'])
    comp_ded = rng.choice([100, 250, 500, 500, 1000])
    coll_ded = rng.choice([250, 500, 500, 1000])
    scale = months / 6
    rows = []
    for v in vehicles:
        age = max(0, loss.year - v['year'])
        p = {'bi': round(rng.uniform(140, 230) * fac * scale, 2), 'pd': round(rng.uniform(90, 160) * fac * scale, 2),
             'um': round(rng.uniform(25, 60) * fac * scale, 2), 'uimpd': round(rng.uniform(8, 18) * scale, 2), 'med': round(rng.uniform(10, 28) * scale, 2),
             'comp': round(rng.uniform(40, 120) * scale * max(0.45, 1 - age * 0.05), 2), 'coll': round(rng.uniform(140, 300) * scale * max(0.45, 1 - age * 0.05), 2),
             'rent': round(rng.uniform(12, 24) * scale, 2) if rng.random() < 0.7 else None, 'tow': round(rng.uniform(4, 9) * scale, 2) if rng.random() < 0.6 else None}
        rows.append(p)
    disc = rng.sample([d for d in DISCOUNTS if d != 'Good Student' or any(x['rel'] == 'Child' for x in drivers)], rng.randint(3, 7))
    lien = None
    if rng.random() < 0.6:
        bank = cases._fmt(rng, cases.BANK_FORMS)
        lien = {'name': bank, 'address': cases.address(rng), 'loan': b1.lookalike_id(rng, '99#9#9#9#9')}
    pfx = ''.join(w[0] for w in c['insurer']['name'].split()[:2]).upper()
    edition = f"{rng.randrange(1, 12):02d} {rng.randrange(18, 25)}"
    forms = [(f'{pfx} 00 01', edition, 'Personal Auto Policy'), (f'{pfx} 01 {rng.randrange(10, 60)}', edition, 'Amendment of Policy Provisions - WM'),
             (f'{pfx} 04 {rng.randrange(10, 40)}', edition, 'Uninsured/Underinsured Motorists Coverage - WM'),
             (f'{pfx} 03 {rng.randrange(10, 30)}', edition, 'Coverage for Damage to Your Auto (Rental Reimbursement)'),
             (f'{pfx} 05 {rng.randrange(10, 30)}', edition, 'Towing and Labor Costs Coverage'), (f'{pfx} 10 {rng.randrange(10, 30)}', edition, 'Loss Payable Clause')]
    if any(d['status'] == 'Excluded' for d in drivers):
        forms.append((f'{pfx} 03 {rng.randrange(30, 60)}', edition, 'Named Driver Exclusion'))
    if not lien:
        forms = [f for f in forms if 'Loss Payable' not in f[2]]
    sub = round(sum(sum(v for v in p.values() if v) for p in rows), 2)
    disc_amt = round(-sub * rng.uniform(0.06, 0.18), 2)
    fees = round(rng.choice([0, 0, 3.0, 5.0]) * scale, 2)
    total = round(sub + disc_amt + fees, 2)
    pay_plan = rng.choice(['Paid in Full', 'Monthly EFT', 'Two Pay', 'Monthly EFT'])
    pages = 3 if (len(vehicles) > 1 or pay_plan == 'Monthly EFT') else 2
    agent = {'name': f'{rng.choice(SURNAMES)} Insurance Agency', 'address': cases.address(rng), 'phone': cases.phone(rng), 'code': f'{rng.randrange(100, 999)}-{rng.randrange(10000, 99999)}'}
    installments = []
    if pay_plan == 'Monthly EFT':
        n = months
        first = round(total / n + rng.choice([0, 0, 15]), 2)
        rest = round((total - first) / (n - 1), 2)
        for i in range(n):
            yy, mm = divmod(start.month - 1 + i, 12)
            due = start.replace(year=start.year + yy, month=mm + 1, day=min(start.day, 28))
            installments.append((_us(due), first if i == 0 else rest, 0 if i == 0 else 2.0))
    issued = start - timedelta(days=rng.randrange(14, 40))
    title = rng.choice(['AUTO POLICY DECLARATIONS', 'PERSONAL AUTO POLICY DECLARATIONS', 'Automobile Policy Declarations'])
    return {
        'title': title, 'start': _us(start), 'end': _us(end), 'months': months, 'issued': _us(issued),
        'drivers': drivers, 'vehicles': vehicles, 'bi': bi, 'pd': pd, 'med': med, 'comp_ded': comp_ded, 'coll_ded': coll_ded,
        'rows': rows, 'discounts': disc, 'lien': lien, 'forms': forms, 'subtotal': sub, 'disc_amt': disc_amt, 'fees': fees, 'total': total,
        'pay_plan': pay_plan, 'installments': installments, 'pages': pages, 'agent': agent, 'reason': rng.choice(['Renewal', 'Renewal', 'New Business', 'Policy Change']),
        'rent_limit': rng.choice(['30/900', '40/1,200', '50/1,500']), 'tow_limit': rng.choice(['75', '100']),
        'prior': c['policy_number'][:-2] + f'{rng.randrange(10, 99)}', 'company_code': f'{rng.randrange(10000, 99999)}', 'logo': rng.randrange(3), 'president': _name(rng), 'secretary': _name(rng),
        'key': {'policy_number': c['policy_number'], 'insured_name': ins['name'], 'policy_start': _us(start), 'vin': iv['vin'],
                'total_premium': f'${total:,.2f}'},
    }


def _body(body):
    b = body.lower()
    if 'cab' in b or 'crew' in b or 'pickup' in b:
        return (5, 'Pickup')
    if 'van' in b or 'caravan' in b or 'passenger' in b:
        return (7, 'Van/Minivan')
    if 'utility' in b or 'wagon' in b or 'awd' in b or '4wd' in b:
        return (6, 'Sport Utility Vehicle')
    return (4, 'Passenger Car')


def _diagram(kind, d1):
    """The crash diagram, drawn as if unit 1 heads north in a 360 px square, then turned to unit 1's real heading. Shapes
    are boxes (x, y, w, h) and arrows (x1, y1, x2, y2)."""
    if kind in ('rear-end', 'sideswipe'):
        road = {'kind': 'straight', 'width': 120 if kind == 'rear-end' else 200}
        if kind == 'rear-end':
            veh = [(1, 198, 222, 24, 44), (2, 198, 96, 24, 44)]
            arrows = [(210, 222, 210, 150), (210, 96, 210, 52)]
            poi = (232, 142)
        else:
            veh = [(1, 193, 190, 24, 44), (2, 243, 140, 24, 44)]
            arrows = [(205, 190, 236, 150), (255, 140, 255, 95)]
            poi = (232, 170)
    else:
        road = {'kind': 'cross', 'width': 120}
        if kind == 'left-turn':
            veh = [(1, 198, 268, 24, 44), (2, 138, 30, 24, 44)]
            arrows = [(210, 268, 210, 196), (210, 196, 140, 196), (150, 74, 150, 170)]
            poi = (176, 188)
        else:
            veh = [(1, 198, 268, 24, 44), (2, 14, 198, 44, 24)]
            arrows = [(210, 268, 210, 222), (58, 210, 190, 210)]
            poi = (204, 210)
    return {**road, 'veh': [dict(zip(('n', 'x', 'y', 'w', 'h'), v)) for v in veh],
            'arrows': [_arrow(*a) for a in arrows], 'poi': poi, 'rot': {'N': 0, 'E': 90, 'S': 180, 'W': 270}[d1]}


def _arrow(x1, y1, x2, y2):
    import math
    return {'x': x1, 'y': y1, 'len': round(math.hypot(x2 - x1, y2 - y1)), 'ang': round(math.degrees(math.atan2(y2 - y1, x2 - x1)), 1)}


SEATS = {1: 'Front Left', 3: 'Front Right', 4: 'Second Row Left', 6: 'Second Row Right'}


def crash_report(c, rng, spec):
    sc = _scene(c, rng)
    loss = _d(c['loss_date'])
    t = c['loss_time']
    arrived = (datetime.strptime(t, '%H:%M') + timedelta(minutes=rng.randrange(5, 22))).strftime('%H:%M')
    notified = (datetime.strptime(t, '%H:%M') + timedelta(minutes=rng.randrange(1, 4))).strftime('%H:%M')
    cleared = (datetime.strptime(arrived, '%H:%M') + timedelta(minutes=rng.randrange(35, 90))).strftime('%H:%M')
    ins, cl = c['insured'], c['claimant']
    occ1 = [{'name': ins['name'], 'seat': 1, 'dob': ins['dob'], 'sex': _sex(ins['first']), 'inj': 'O', 'restraint': 3, 'airbag': 1 if c['collision'] == 'intersection' else 3,
             'eject': 1, 'trans': 1, 'address': cases.one_line(ins['address']), 'phone': ins['phone'], 'driver': True}]
    occ2 = [{'name': cl['name'], 'seat': 1, 'dob': cl['dob'], 'sex': _sex(cl['first']), 'inj': rng.choice(['C', 'C', 'B']), 'restraint': 3,
             'airbag': 1 if c['collision'] in ('intersection', 'left-turn') else 3, 'eject': 1, 'trans': 3, 'address': cases.one_line(cl['address']), 'phone': cl['phone'], 'driver': True}]
    for occ, sur in ((occ1, ins['last']), (occ2, cl['last'])):
        for seat in rng.sample([3, 4, 6], rng.choice([0, 0, 0, 1, 1, 2])):
            p = cases.human(rng, surname=sur if rng.random() < 0.6 else None, dob_range=(1960, 2018))
            occ.append({'name': p['name'], 'seat': seat, 'dob': p['dob'], 'sex': _sex(p['first']), 'inj': rng.choice(['O', 'O', 'C']), 'restraint': 3 if seat == 3 else rng.choice([3, 7]),
                        'airbag': 3, 'eject': 1, 'trans': 1, 'address': '', 'phone': '', 'driver': False})
    occupants = len(occ1) + len(occ2)
    ems = f"{c['location']['town']} Fire Rescue Medic {rng.randrange(1, 30)}"
    tow2 = cases._fmt(rng, cases.TOW_FORMS)
    u1_towed = c['insured_vehicle']['total_loss'] or c['collision'] == 'intersection' or rng.random() < 0.4
    u2_towed = c['collision'] != 'sideswipe' and rng.random() < 0.7
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    d1, d2 = WORD[sc['d1']], WORD[sc['d2']]
    road, cross = c['location']['road'], c['location']['cross']
    stmt1 = {'rear-end': rng.choice(['D1 stated "I looked down for a second and when I looked up the car in front of me was stopped."',
                                     'D1 stated traffic stopped suddenly and D1 could not stop in time.']),
             'left-turn': rng.choice(['D1 stated D1 had a green light and did not see V2 coming.', 'D1 stated the sun was in D1\'s eyes and D1 thought V2 was further away.']),
             'intersection': rng.choice(['D1 stated the light was yellow when D1 entered the intersection.', 'D1 stated D1 did not see the light change.']),
             'sideswipe': rng.choice(['D1 stated D1 checked the mirror and did not see V2 in the lane.', 'D1 stated V2 must have been in D1\'s blind spot.'])}[c['collision']]
    story = {'rear-end': f'V1 was traveling {d1} on {road} approaching {cross}. V2 was {d2} on {road} ahead of V1 and was slowing for stopped traffic. '
                         f'V1 failed to stop and the front of V1 struck the rear of V2. Both vehicles came to rest in the {d1} lane.',
             'left-turn': f'V1 was traveling {d1} on {road} and attempted a left turn onto {cross}. V2 was traveling {d2} on {road} through the intersection '
                          f'on a green signal. V1 turned into the path of V2 and the front of V2 struck the right front of V1 in the intersection.',
             'intersection': f'V1 was traveling {d1} on {road}. V2 was traveling {d2} on {cross}. V1 entered the intersection against a steady red signal '
                             f'and the front of V1 struck the right side of V2. V2 came to rest on the far side of the intersection.',
             'sideswipe': f'V1 and V2 were both traveling {d1} on {road} near {cross}, V1 in the left lane and V2 in the right lane. V1 changed lanes to the right '
                          f'and the right side of V1 struck the left side of V2. Both vehicles pulled to the right shoulder.'}[c['collision']]
    stmt2 = rng.choice([f'D2 stated D2 could not avoid V1.', 'D2 stated D2 did not have time to react.', f'D2 stated V1 "came out of nowhere."'])
    wit = ''
    if c['witness']:
        wit = f" W1 ({c['witness']['short']}) was {rng.choice(['behind V2', 'stopped at the intersection', 'on the sidewalk at the corner'])} and stated the same."
    inj = (f"D2 complained of {', '.join(c['injuries'][:2])} and was transported by {ems} to {c['hospital']['name']}. "
           f"D1 refused medical treatment.")
    tow = (f" V1 was towed by {c['tow']['name']}." if u1_towed else ' V1 was driven from the scene.') + \
          (f" V2 was towed by {tow2}." if u2_towed else ' V2 was driven from the scene.')
    signal_note = ' Signal was observed functioning normally on arrival.' if sc['control'][0] == 1 else ''
    narrative = [story, stmt1 + ' ' + stmt2 + wit, inj + tow + signal_note,
                 f"D1 was cited for {sc['cite'][1].lower()}. {'Roadway was wet from rain.' if sc['surface'][0] == 2 else 'Roadway was dry.'} No impairment suspected for either driver."]
    citations = [{'no': b1.lookalike_id(rng, 'WM9999999'), 'unit': 1, 'name': ins['name'], 'statute': sc['cite'][0], 'desc': sc['cite'][1]}]
    if rng.random() < 0.25:
        citations.append({'no': b1.lookalike_id(rng, 'WM9999999'), 'unit': 1, 'name': ins['name'], 'statute': 'WMRS 46.707', 'desc': 'Failure to provide proof of insurance (dismissible)'})
    layout = rng.choice(['A', 'B', 'B', 'C', 'C'])
    if c['witness'] or occupants > 3:
        layout = 'B' if layout == 'C' else layout
    n = {'A': 5, 'B': 4, 'C': 3}[layout]
    reported_on = loss + timedelta(days=rng.randrange(0, 4))
    county_code = f'{rng.randrange(1, 99):02d}'
    return {
        'scene': sc, 'arrived': arrived, 'notified': notified, 'cleared': cleared, 'units': [
            {'n': 1, 'v': iv, 'model': f"{iv['model']} {iv['trim']}", 'dir': sc['d1'], 'man': sc['u1_man'], 'dmg': sc['u1_dmg'], 'occ': occ1, 'owner': ins['name'],
             'owner_addr': cases.one_line(ins['address']), 'insurer': c['insurer']['name'], 'policy': c['policy_number'], 'towed': u1_towed,
             'tow_by': c['tow']['name'] if u1_towed else 'Driven', 'factor': sc['u1_factor'], 'dl': _dl(rng), 'speed': sc['speed_limit'] + rng.choice([0, 5, 8, 10]),
             'severity': rng.choice([4, 5, 6]) if u1_towed else rng.choice([2, 3]), 'cited': True, 'body': _body(iv['body'])},
            {'n': 2, 'v': cv, 'model': f"{cv['model']} {cv['trim']}", 'dir': sc['d2'], 'man': sc['u2_man'], 'dmg': sc['u2_dmg'], 'occ': occ2, 'owner': cl['name'],
             'owner_addr': cases.one_line(cl['address']), 'insurer': c['claimant_insurer'], 'policy': b1.lookalike_id(rng, 'A99-9#9#9#9'), 'towed': u2_towed,
             'tow_by': tow2 if u2_towed else 'Driven', 'factor': (0, 'None'), 'dl': _dl(rng), 'speed': max(0, sc['speed_limit'] - rng.choice([0, 5, 10, 25])) if sc['u2_man'][0] != 4 else rng.randrange(0, 8),
             'severity': rng.choice([3, 4, 5]) if u2_towed else rng.choice([2, 3]), 'cited': False, 'body': _body(next((v[3] for v in b1i.VEHICLES if v[0] == cv['make'] and v[1] == cv['model']), 'Sedan'))}],
        'ems': ems, 'narrative': narrative, 'diagram': _diagram(c['collision'], sc['d1']), 'citations': citations, 'layout': layout, 'n_pages': n,
        'reported_on': _us(reported_on), 'county_code': county_code, 'city_code': f'{rng.randrange(100, 999)}', 'agency_ori': f'WM{rng.randrange(1000000, 9999999)}',
        'lat': f'{rng.uniform(36.5, 44.5):.6f}', 'lon': f'-{rng.uniform(84.0, 98.0):.6f}', 'milepost': f'{rng.uniform(0, 40):.1f}' if 'Route' in road or 'Highway' in road else '',
        'approver': _name(rng), 'approver_badge': str(rng.randrange(100, 9999)), 'case_no': f'{loss.year % 100}-{rng.randrange(10000, 99999)}',
        'occupants': occupants, 'lanes': rng.choice([2, 2, 4]), 'local': rng.random() < 0.5,
        'key': {'report_number': c['police']['report'], 'crash_date': _us(loss), 'officer': c['police']['officer'], 'driver1': ins['name'], 'driver2': cl['name']},
    }


# UB-04 chargemaster: rev code, description, HCPCS, low, high
ER_LEVEL = [('0450', 'EMERGENCY ROOM-LEVEL 4', '99284', 1180, 2400), ('0450', 'EMERGENCY ROOM-LEVEL 5', '99285', 2200, 3900)]
IMAGING = {'neck strain': [('0350', 'CT CERV SPINE W/O CONTRAST', '72125', 1600, 3400)],
           'lower back strain': [('0320', 'XR LUMBAR SPINE 2-3 VIEWS', '72100', 260, 520)],
           'left shoulder contusion': [('0320', 'XR SHOULDER LT 2+ VIEWS', '73030', 240, 480)],
           'concussion without loss of consciousness': [('0350', 'CT HEAD/BRAIN W/O CONTRAST', '70450', 1900, 3800)],
           'right wrist sprain': [('0320', 'XR WRIST RT 3+ VIEWS', '73110', 230, 460), ('0270', 'SPLINT WRIST PREFAB', 'L3908', 90, 180)],
           'chest wall contusion from seat belt': [('0324', 'XR CHEST 2 VIEWS', '71046', 210, 420), ('0730', 'EKG TRACING', '93005', 160, 340),
                                                   ('0301', 'TROPONIN I QUANT', '84484', 120, 260)],
           'right knee contusion': [('0320', 'XR KNEE RT 3 VIEWS', '73562', 240, 470)]}
OTHER_LINES = [('0300', 'CBC W/AUTO DIFF', '85025', 70, 160), ('0301', 'COMPREHENSIVE METABOLIC PANEL', '80053', 110, 260),
               ('0260', 'IV PUSH SINGLE/INITIAL DRUG', '96374', 280, 560), ('0260', 'IV HYDRATION INITIAL HOUR', '96360', 320, 610),
               ('0302', 'URINALYSIS AUTO W/O SCOPE', '81003', 40, 90), ('0320', 'XR CERV SPINE 2-3 VIEWS', '72040', 250, 500)]
DRUGS = [('0250', 'ACETAMINOPHEN 500MG TAB'), ('0250', 'IBUPROFEN 600MG TAB'), ('0250', 'CYCLOBENZAPRINE 10MG TAB'), ('0250', 'LIDOCAINE 5% PATCH'),
         ('0250', 'NAPROXEN 500MG TAB'), ('0250', 'METHOCARBAMOL 750MG TAB'), ('0636', 'KETOROLAC INJ 15MG', 'J1885'), ('0636', 'ONDANSETRON INJ 1MG', 'J2405'),
         ('0636', 'MORPHINE SULFATE INJ 10MG', 'J2270'), ('0258', 'SODIUM CHLORIDE 0.9% 1000ML', 'J7030'), ('0250', 'OXYCODONE-APAP 5-325 TAB'),
         ('0636', 'DIPHENHYDRAMINE INJ 50MG', 'J1200'), ('0250', 'TETANUS-DIPHTH TOXOID ADULT', ''), ('0250', 'LORAZEPAM 1MG TAB')]
SUPPLIES = ['IV START KIT', 'CERVICAL COLLAR', 'ICE PACK INSTANT', 'SALINE FLUSH 10ML', 'BLOOD COLLECTION TUBE', 'GAUZE 4X4 STERILE', 'ACE WRAP 3IN',
            'SLING ARM ADULT', 'ELECTRODE EKG', 'TUBING IV PRIMARY']


def hospital_bill(c, rng, spec):
    rng = random.Random(f"hospital-bill-{c['seed']}")  # one ER visit, one bill: the hospital's statement reads the same lines
    loss = _d(c['loss_date'])
    lines = []

    def add(rev, desc, hcpcs, lo, hi, units=1, day=loss):
        each = round(rng.uniform(lo, hi), 2)
        lines.append({'rev': rev, 'desc': desc, 'hcpcs': hcpcs, 'date': day.strftime('%m%d%y'), 'units': units, 'charge': round(each * units, 2)})

    add(*rng.choice(ER_LEVEL))
    for inj in c['injuries']:
        for x in IMAGING[inj]:
            add(*x)
    for x in rng.sample(OTHER_LINES, rng.randint(1, 4)):
        if x[2] == '72040' and 'neck strain' in c['injuries']:
            continue
        add(*x)
    if rng.random() < 0.4:
        add('0260', 'IV PUSH EA ADDL SEQ', '96375', 90, 220, rng.randint(1, 2))
    for d in rng.sample(DRUGS, rng.choice([rng.randint(2, 7), rng.randint(6, 14)])):
        add(d[0], d[1], d[2] if len(d) > 2 else '', 8, 140, rng.choice([1, 1, 1, 2]))
    for s in rng.sample(SUPPLIES, rng.randint(1, 8)):
        add('0270', s, '', 6, 95, rng.choice([1, 1, 2]))
    # chargemasters print in revenue code order
    lines.sort(key=lambda x: (x['rev'], x['hcpcs'] == '', x['desc']))
    total = round(sum(x['charge'] for x in lines), 2)
    pages = 1 if len(lines) <= 22 else 2
    p = c['claimant']
    admit_hr = c['loss_time'][:2]
    arrived = int(admit_hr) + rng.randint(0, 1)
    dh = min(23, arrived + rng.randint(3, 6))
    health = rng.random() < 0.5
    payer_a = (f"{rng.choice(SURNAMES).upper()} HEALTH PLAN" if health else c['claimant_insurer'].upper() + ' MED PAY')
    payer_b = c['claimant_insurer'].upper() + ' MED PAY' if health and rng.random() < 0.5 else None
    icd = [INJURY_ICD[i] for i in c['injuries']]
    ecode = {'rear-end': 'V4362XA', 'left-turn': 'V4352XA', 'intersection': 'V4352XA', 'sideswipe': 'V4352XA'}[c['collision']]
    extra_dx = rng.sample(['M542', 'R519', 'G44309', 'M7918', 'R0789'], rng.randint(0, 2))
    bill_date = loss + timedelta(days=rng.randrange(4, 25))
    pcn = b1.lookalike_id(rng, rng.choice(['E9#9#9#9#9', '9#9#9#9#9#9', 'ER9#9#9#9#']))
    mrn = b1.lookalike_id(rng, rng.choice(['M9#9#9#9', '9#9#9#9#9']))
    attending = c['hospital']['physician'].replace(', MD', '')
    af, al = attending.split(' ', 1)
    return {
        'lines': lines, 'total': total, 'pages': pages, 'admit_hr': f'{arrived:02d}', 'dh': f'{dh:02d}', 'payer_a': payer_a, 'payer_b': payer_b, 'health': health,
        'member_id': b1.lookalike_id(rng, rng.choice(['AAA9#9#9#9#9', '9#9#9#9#9#9', 'W9#9#9#9#9'])) if health else c['policy_number'][:2] + b1.lookalike_id(rng, '9#9#9#9#9'),
        'group': f'{rng.randrange(10000, 99999)}' if health else '', 'group_name': c['claimant']['jobs'][0]['employer'].upper() if health else '',
        'dx': [x.replace('.', '') for x in icd] + extra_dx, 'ecode': ecode, 'pcn': pcn, 'mrn': mrn, 'bill_date': bill_date.strftime('%m%d%y'),
        'tob': '0131', 'sex': _sex(p['first']), 'att_npi': b1.npi(rng), 'att_first': af.upper(), 'att_last': al.upper(), 'disch': '01', 'src': '7' if rng.random() < 0.5 else '1',
        'auth': '' if rng.random() < 0.7 else b1.lookalike_id(rng, 'AU9#9#9#9'), 'taxonomy': '282N00000X', 'dcn': '',
        'remarks': rng.choice(['AUTO ACCIDENT ' + loss.strftime('%m/%d/%Y') + ' - MVA', f"MVA {loss.strftime('%m/%d/%y')} OTHER PARTY INS: {c['insurer']['name'].upper()[:28]}", 'MOTOR VEHICLE ACCIDENT DOI ' + loss.strftime('%m%d%y')]),
        'key': {'patient_name': f"{p['last'].upper()}, {p['first'].upper()} {p['middle']}", 'total_charges': f"{total:,.2f}".replace(',', ''),
                'provider_name': c['hospital']['name'].upper(), 'service_date': loss.strftime('%m%d%y'), 'patient_control': pcn},
    }


INFO_ITEMS = ['Emergency room records', 'History & physical', 'Discharge summary', 'Progress notes', 'Physician orders', 'Radiology reports',
              'Radiology images (CD)', 'Laboratory results', 'Medication records', 'Consultation reports', 'Operative reports', 'Therapy notes (PT/OT)',
              'Itemized billing statement', 'UB-04 / CMS-1500 claim forms', 'Ambulance / EMS run report', 'Entire medical record']


def medical_authorization(c, rng, spec):
    loss = _d(c['loss_date'])
    att = c['attorney']
    variant = 'firm' if att and rng.random() < 0.55 else 'hospital'
    provider = c['hospital'] if rng.random() < 0.7 or not c['clinics'] else c['clinics'][0]
    if variant == 'firm':
        recipient = {'name': att['firm'], 'attn': att['name'], 'address': att['address'], 'phone': att['phone'], 'fax': att['fax']}
        signed = loss + timedelta(days=rng.randrange(6, 45))
        purpose = 'Legal / at the request of the individual'
    else:
        recipient = ({'name': att['firm'], 'attn': att['name'], 'address': att['address'], 'phone': att['phone'], 'fax': att['fax']}
                     if att and rng.random() < 0.4 else
                     {'name': c['insurer']['name'], 'attn': c['insurer']['bi_adjuster'] + ', Claim ' + c['claim_number'], 'address': c['insurer']['address'],
                      'phone': c['insurer']['phone'], 'fax': c['insurer']['fax']})
        signed = loss + timedelta(days=rng.randrange(8, 60))
        purpose = rng.choice(['Insurance claim', 'Legal / at the request of the individual'])
    n = rng.randint(4, 9)
    checked = set(rng.sample(range(len(INFO_ITEMS) - 1), n))
    if rng.random() < 0.2:
        checked = {len(INFO_ITEMS) - 1}
    expiry_kind = rng.choice(['date', 'event', 'year'])
    expiry = _us(signed + timedelta(days=365)) if expiry_kind != 'event' else ''
    p = c['claimant']
    pages = 2 if (variant == 'hospital' and rng.random() < 0.5) or (variant == 'firm' and rng.random() < 0.4) else 1
    title = ('AUTHORIZATION FOR RELEASE OF PROTECTED HEALTH INFORMATION' if variant == 'hospital'
             else rng.choice(['HIPAA AUTHORIZATION FOR RELEASE OF MEDICAL RECORDS', 'AUTHORIZATION TO RELEASE HEALTH INFORMATION']))
    form_no = f"HIM-{rng.randrange(100, 999)} (Rev. {rng.randrange(1, 12):02d}/{rng.randrange(19, 25)})"
    return {
        'title': title, 'variant': variant, 'provider': provider, 'recipient': recipient, 'purpose': purpose, 'checked': sorted(checked), 'info_items': INFO_ITEMS,
        'date_from': _us(loss), 'date_to': rng.choice(['Present', _us(signed)]), 'expiry_kind': expiry_kind, 'expiry': expiry, 'signed': _us(signed), 'pages': pages,
        'sensitive': rng.choice([[], [], ['HIV'], ['Mental health']]), 'form_no': form_no, 'mrn': b1.lookalike_id(rng, 'M9#9#9#9') if rng.random() < 0.5 else '',
        'witness': _name(rng) if rng.random() < 0.5 else '', 'deliver': rng.choice(['Mail', 'Fax', 'Secure email', 'Pick up']),
        'file_no': b1.lookalike_id(rng, '99-9#9#9') if variant == 'firm' else '',
        'key': {'patient_name': p['name'], 'patient_dob': _us(_d(p['dob'])), 'provider_name': provider['name'], 'recipient_name': recipient['name'], 'signed_date': _us(signed)},
    }


PERIODS = {'weekly': 52, 'biweekly': 26, 'semimonthly': 24, 'monthly': 12}


def _period_end(loss, freq, rng_anchor):
    """The last pay date before the loss."""
    if freq == 'monthly':
        return loss.replace(day=1) - timedelta(days=1)
    if freq == 'semimonthly':
        return loss.replace(day=15) if loss.day > 15 else loss.replace(day=1) - timedelta(days=1)
    step = 7 if freq == 'weekly' else 14
    d = date(2024, 1, 5) + timedelta(days=rng_anchor % step)
    while d + timedelta(days=step) < loss:
        d += timedelta(days=step)
    return d


def wage_verification(c, rng, spec):
    loss = _d(c['loss_date'])
    p = c['claimant']
    j = p['jobs'][0]
    hours = 40 if j['pay_basis'] == 'salary' else rng.choice([32, 36, 40, 40, 40])
    days_wk = 5 if hours >= 40 or j['pay_basis'] == 'salary' else 4
    daily_h = hours / days_wk
    rate = j['hourly_rate'] if j['pay_basis'] == 'hourly' else round(j['annual'] / 2080, 2)
    daily = round(rate * daily_h, 2)
    late = int(c['loss_time'][:2]) >= 15
    first_off = loss + timedelta(days=1) if late or loss.weekday() >= 5 else loss
    returned = loss + timedelta(days=7 * c['weeks_off_work'] + rng.randrange(0, 4))
    while returned.weekday() >= days_wk:
        returned += timedelta(days=1)
    last_off = returned - timedelta(days=1)
    workdays = []
    d = first_off
    while d <= last_off:
        if d.weekday() < days_wk:
            workdays.append(d)
        d += timedelta(days=1)
    if not workdays:
        workdays = [first_off]
    last_worked = loss if first_off != loss else loss - timedelta(days=1)
    while last_worked.weekday() >= days_wk:
        last_worked -= timedelta(days=1)
    pto_days = rng.choice([0, 0, min(len(workdays), rng.randint(1, 5))])
    lost_days = len(workdays) - pto_days
    lost = round(lost_days * daily, 2)
    per = PERIODS[j['frequency']]
    gross = round(j['annual'] / per, 2) if j['pay_basis'] == 'salary' else round(rate * hours * (52 / per), 2)
    stub_end = _period_end(loss, j['frequency'], rng.randrange(14))
    paydate = stub_end + timedelta(days=rng.choice([0, 5, 6]))
    nth = max(1, round((stub_end - date(stub_end.year, 1, 1)).days / (365 / per)))
    ytd = round(gross * nth, 2)
    weeks = []
    if j['pay_basis'] == 'hourly':
        for k in range(13, 0, -1):
            we = loss - timedelta(days=loss.weekday() + 2) - timedelta(days=7 * (k - 1))
            h = hours + rng.choice([0, 0, 0, -4, 2.5, 4, 6, -8])
            ot = max(0, h - 40)
            weeks.append({'end': _us(we), 'hours': h, 'ot': ot, 'gross': round(min(h, 40) * rate + ot * rate * 1.5, 2)})
    else:
        for k in range(13, 0, -1):
            we = loss - timedelta(days=loss.weekday() + 2) - timedelta(days=7 * (k - 1))
            weeks.append({'end': _us(we), 'hours': 40, 'ot': 0, 'gross': round(j['annual'] / 52, 2)})
    variant = rng.choice(['insurer', 'insurer', 'letter'])
    pages = 2 if (variant == 'insurer' and rng.random() < 0.6) or (variant == 'letter' and rng.random() < 0.35) else 1
    signed = returned + timedelta(days=rng.randrange(3, 30))
    shift = rng.choice(['7:00 AM - 3:30 PM', '8:00 AM - 4:30 PM', '9:00 AM - 5:30 PM', '6:00 AM - 2:30 PM', '3:00 PM - 11:30 PM'])
    title = 'EMPLOYER\'S LOST WAGE VERIFICATION' if variant == 'insurer' else 'Re: Verification of Lost Wages'
    return {
        'title': title if variant == 'insurer' else None, 'variant': variant, 'pages': pages, 'hours': hours, 'days_wk': days_wk, 'rate': rate, 'daily': daily,
        'first_off': _us(first_off), 'last_off': _us(last_off), 'returned': _us(returned), 'workdays': [_us(x) for x in workdays], 'dow': [x.strftime('%a') for x in workdays],
        'n_days': len(workdays), 'pto_days': pto_days, 'pto_amt': round(pto_days * daily, 2), 'lost_days': lost_days, 'lost': lost, 'hours_lost': round(lost_days * daily_h, 1),
        'gross': gross, 'stub_end': _us(stub_end), 'paydate': _us(paydate), 'ytd': ytd, 'weeks': weeks, 'avg_week': round(sum(w['gross'] for w in weeks) / 13, 2),
        'signed': _us(signed), 'shift': shift, 'signer': j['hr_contact'], 'signer_title': j['hr_title'], 'full_time': hours >= 36,
        'light_duty': rng.random() < 0.4, 'returned_full': rng.random() < 0.75, 'emp_id': f'{rng.randrange(10000, 99999)}', 'dept': rng.choice(['Operations', 'Administration', 'Finance', 'Facilities', 'Production', 'Client Services']),
        'last_worked': _us(last_worked), 'pto_type': rng.choice(['sick leave', 'PTO', 'vacation']), 'ref': b1.lookalike_id(rng, 'HR-9#9#9'),
        'insurer_form': f"CL-{rng.randrange(100, 999)} ({rng.randrange(1, 12):02d}-{rng.randrange(19, 25)})",
        'key': {'employee_name': p['name'], 'employer_name': j['employer'], 'wages_lost': f'${lost:,.2f}', 'hire_date': _us(_d(j['hired'])),
                'first_day_absent': _us(first_off)},
    }


RECORDS = {'loss_notice': loss_notice, 'policy_declarations': policy_declarations, 'crash_report': crash_report, 'hospital_bill': hospital_bill,
           'medical_authorization': medical_authorization, 'wage_verification': wage_verification}
