"""Records for the claim file's narrative documents: recorded statements, medical records, repair estimates and the
claimant's lawyer's letters.

Several documents in one packet tell the same story (the insured's and the claimant's statements, the ER note, the
demand letter), so the facts they share are drawn once per case from a case-seeded generator (scene, care, timeline),
never from the per-document `rng`. The per-document `rng` only picks wording, layout choices and lengths, so two
packets never read alike and two documents in one packet never disagree about the crash.

Page breaks are made in the browser: each template flows its blocks into fixed-height pages, so the length of the
record decides the page count."""
import random
from datetime import date, timedelta

import case as cases

SURNAMES, FIRST, TOWNS = cases.SURNAMES, cases.FIRST + cases.MORE_FIRST, cases.TOWNS


# ---------------------------------------------------------------- small helpers

def D(s):
    return date.fromisoformat(s)


def _crng(c, *tag):
    """A generator seeded by the case and a tag: the same in every document of a packet."""
    return random.Random('|'.join(str(x) for x in (c['seed'], 'narrative') + tag))


def wk(d):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def long_date(d):
    return f'{d:%B} {d.day}, {d.year}'


def mdy(d):
    return d.strftime('%m/%d/%Y')


def ampm(hhmm):
    h, m = int(hhmm[:2]), int(hhmm[3:5])
    return f"{(h - 1) % 12 + 1}:{m:02d} {'a.m.' if h < 12 else 'p.m.'}"


def add_min(hhmm, mins):
    t = int(hhmm[:2]) * 60 + int(hhmm[3:5]) + mins
    t = max(0, min(t, 23 * 60 + 59))
    return f'{t // 60:02d}:{t % 60:02d}'


def person_name(rng, c=None):
    """A staff name that never shares a first or last name with the people in the claim."""
    used = set()
    if c:
        for who in ('insured', 'claimant', 'witness'):
            if c.get(who):
                used |= {c[who]['first'], c[who]['last']}
        for x in [c['insurer']['adjuster'], c['insurer']['bi_adjuster'], c['hospital']['physician'], c['shop']['estimator'],
                  (c['attorney'] or {}).get('name', '')] + [k['provider'] for k in c['clinics']]:
            used |= set(x.replace(',', ' ').split())
    while True:
        f, l = rng.choice(FIRST), rng.choice(SURNAMES)
        if f not in used and l not in used:
            return f'{f} {l}'


def a_job(title):
    """'a dispatcher', 'an operations manager', 'a lab technician II'."""
    t = ' '.join(w if w in ('II', 'III') else w.lower() for w in title.split())
    return ('an ' if t[0] in 'aeiou' else 'a ') + t


def cap(s):
    return s[:1].upper() + s[1:]


def car(v):
    return f"{v['year']} {v['make']} {v['model']}"


def tidy(x):
    """Names that end in a full stop ("Co.", "Ins.") meet the sentence's own full stop: print one."""
    if isinstance(x, str):
        return x.replace('..', '.')
    if isinstance(x, list):
        return [tidy(v) for v in x]
    if isinstance(x, tuple):
        return tuple(tidy(v) for v in x)
    if isinstance(x, dict):
        return {k: (v if k == 'key' else tidy(v)) for k, v in x.items()}
    return x


def money(v):
    return f'${v:,.2f}'


def pick(rng, *options):
    return rng.choice(options)


def he(p):
    """Pronouns are not in the case; use the name instead, which is what transcripts and letters do anyway."""
    return p['first']


# ---------------------------------------------------------------- injuries

INJ = {
    'neck strain': dict(
        hpi='neck pain and stiffness',
        icd='S16.1XXA', dx='Strain of muscle, fascia and tendon at neck level', short='cervical strain', region='neck',
        complaint=['neck pain and stiffness', 'pain in the back of my neck', 'a stiff neck that goes up into the back of my head'],
        exam='Tenderness to palpation over the bilateral cervical paraspinal muscles and upper trapezius, right greater than left. No midline step-off or bony tenderness. Range of motion limited by pain in rotation and extension.',
        study='XR CERVICAL SPINE, 3 VIEWS', study_ct='CT CERVICAL SPINE WITHOUT CONTRAST',
        result='No acute fracture or malalignment. Straightening of the normal cervical lordosis, which may be positional or related to muscle spasm. Prevertebral soft tissues are within normal limits.',
        imp='No acute osseous abnormality. Loss of lordosis, likely muscle spasm.',
        mri='MRI CERVICAL SPINE WITHOUT CONTRAST', mri_find='At C5-C6 there is a small broad-based posterior disc bulge mildly effacing the ventral thecal sac without cord compression. Mild right foraminal narrowing. C4-C5 and C6-C7 are unremarkable. Cord signal is normal.',
        mri_imp='Small C5-C6 disc bulge with mild right foraminal narrowing. No cord compression.',
        pt='cervical', rom=[('Cervical flexion', 50), ('Cervical extension', 60), ('Rotation, right', 80), ('Rotation, left', 80), ('Side bend, right', 45), ('Side bend, left', 45)],
        tests=["Spurling's test: negative bilaterally, reproduces local neck pain on the right", 'Cervical distraction: relieves symptoms', 'Upper limb tension test: negative'],
        life=['turning her head to check traffic', 'sleeping through the night', 'working at a computer for more than an hour'],
        demand='a cervical sprain/strain with persistent paraspinal spasm and restricted range of motion'),
    'lower back strain': dict(
        hpi='low back pain',
        icd='S39.012A', dx='Strain of muscle, fascia and tendon of lower back', short='lumbar strain', region='low back',
        complaint=['lower back pain', 'pain across my lower back', 'my lower back locking up when I bend'],
        exam='Tenderness and palpable spasm over the bilateral lumbar paraspinal muscles. No midline tenderness. Straight leg raise negative bilaterally. Gait antalgic but steady.',
        study='XR LUMBAR SPINE, 2-3 VIEWS', study_ct='XR LUMBAR SPINE, 2-3 VIEWS',
        result='Vertebral body heights and alignment are maintained. Disc spaces are preserved. No pars defect. No acute fracture.',
        imp='No acute fracture or subluxation of the lumbar spine.',
        mri='MRI LUMBAR SPINE WITHOUT CONTRAST', mri_find='At L4-L5 there is a shallow posterior disc protrusion with an annular fissure, contacting but not displacing the traversing left L5 nerve root. L5-S1 shows mild facet arthropathy. Conus terminates normally at L1.',
        mri_imp='L4-L5 disc protrusion with annular fissure contacting the left L5 nerve root.',
        pt='lumbar', rom=[('Lumbar flexion', 60), ('Lumbar extension', 25), ('Side bend, right', 25), ('Side bend, left', 25)],
        tests=['Straight leg raise: negative bilaterally to 70 degrees', 'Slump test: negative', 'FABER: negative bilaterally'],
        life=['lifting anything heavier than a grocery bag', 'sitting through a full shift', 'bending to load the dishwasher'],
        demand='a lumbar sprain/strain with paraspinal spasm aggravated by sitting and bending'),
    'left shoulder contusion': dict(
        hpi='left shoulder pain',
        icd='S40.012A', dx='Contusion of left shoulder', short='left shoulder contusion', region='left shoulder',
        complaint=['left shoulder pain', 'a bruised and sore left shoulder', 'pain in my left shoulder when I lift my arm'],
        exam='Ecchymosis over the anterolateral left shoulder. Tender over the deltoid without bony step-off. Active abduction limited to 110 degrees by pain. Distal neurovascular status intact.',
        study='XR SHOULDER LEFT, 3 VIEWS', study_ct='XR SHOULDER LEFT, 3 VIEWS',
        result='No fracture or dislocation. Acromioclavicular and glenohumeral joints are congruent. Soft tissue swelling over the lateral shoulder.',
        imp='Soft tissue swelling without fracture or dislocation.',
        mri='MRI SHOULDER LEFT WITHOUT CONTRAST', mri_find='Bone marrow edema in the greater tuberosity consistent with contusion. Mild supraspinatus tendinosis without full-thickness tear. Small subacromial-subdeltoid bursal effusion. Labrum intact.',
        mri_imp='Greater tuberosity bone contusion and subacromial bursitis. No rotator cuff tear.',
        pt='shoulder', rom=[('L shoulder flexion', 180), ('L shoulder abduction', 180), ('L shoulder ER', 90), ('L shoulder IR', 70)],
        tests=['Neer impingement: positive on the left', 'Hawkins-Kennedy: positive on the left', 'Drop arm: negative'],
        life=['reaching up to a shelf', 'carrying a laundry basket', 'putting on a coat'],
        demand='a left shoulder contusion with bone bruising and post-traumatic bursitis'),
    'concussion without loss of consciousness': dict(
        hpi='headache and mild dizziness',
        icd='S06.0X0A', dx='Concussion without loss of consciousness', short='concussion', region='head',
        complaint=['a headache that will not go away', 'headaches and feeling foggy', 'a headache and some dizziness'],
        exam='Alert and oriented x4. GCS 15. Pupils equal and reactive. No scalp hematoma. Cranial nerves II-XII intact. Finger-to-nose intact. Mild difficulty with tandem gait. Reports photophobia.',
        study='CT HEAD WITHOUT CONTRAST', study_ct='CT HEAD WITHOUT CONTRAST',
        result='No intracranial hemorrhage, mass effect or midline shift. Ventricles and sulci are normal for age. No calvarial fracture. Visualized paranasal sinuses are clear.',
        imp='No acute intracranial abnormality.',
        mri='MRI BRAIN WITHOUT CONTRAST', mri_find='No intracranial hemorrhage or susceptibility artifact to suggest microhemorrhage. No restricted diffusion. Ventricles normal in size. No extra-axial collection.',
        mri_imp='Normal MRI of the brain.',
        pt='vestibular', rom=[('Cervical rotation, right', 80), ('Cervical rotation, left', 80)],
        tests=['VOMS: provokes headache 4/10 with horizontal saccades', 'Balance (single-leg stance): 12 seconds eyes open', 'Dix-Hallpike: negative'],
        life=['reading for more than a few minutes', 'being in bright or noisy rooms', 'concentrating at work'],
        demand='a concussion with post-concussive headaches, light sensitivity and difficulty concentrating'),
    'right wrist sprain': dict(
        hpi='right wrist pain and swelling',
        icd='S63.501A', dx='Unspecified sprain of right wrist', short='right wrist sprain', region='right wrist',
        complaint=['right wrist pain', 'a swollen right wrist', 'pain in my right wrist when I grip'],
        exam='Mild swelling over the dorsal right wrist. Tender over the scapholunate interval. No snuffbox tenderness. Grip strength reduced. Radial pulse 2+, capillary refill brisk.',
        study='XR WRIST RIGHT, 3 VIEWS', study_ct='XR WRIST RIGHT, 3 VIEWS',
        result='No fracture. Carpal alignment is maintained; the scapholunate interval is not widened. Mild dorsal soft tissue swelling.',
        imp='No acute fracture. Soft tissue swelling.',
        mri='MRI WRIST RIGHT WITHOUT CONTRAST', mri_find='Low-grade partial tear of the dorsal scapholunate ligament. Small radiocarpal joint effusion. TFCC intact. No occult scaphoid fracture.',
        mri_imp='Partial-thickness dorsal scapholunate ligament tear.',
        pt='wrist', rom=[('R wrist flexion', 80), ('R wrist extension', 70), ('R radial deviation', 20), ('R ulnar deviation', 30)],
        tests=['Watson scaphoid shift: painful, no clunk', 'Grip dynamometer: R 18 kg / L 31 kg', "Finkelstein's: negative"],
        life=['writing and typing', 'opening jars', 'carrying bags in the right hand'],
        demand='a right wrist sprain with a partial ligament injury and reduced grip strength'),
    'chest wall contusion from seat belt': dict(
        hpi='anterior chest wall pain where the seat belt crossed',
        icd='S20.211A', dx='Contusion of right front wall of thorax', short='chest wall contusion', region='chest',
        complaint=['chest pain where the seat belt was', 'pain across my chest when I breathe in', 'a sore chest from the seat belt'],
        exam='Linear ecchymosis across the chest in a seat belt distribution. Tender over the anterior chest wall without crepitus. Lungs clear bilaterally with equal breath sounds. No paradoxical movement.',
        study='XR CHEST, 2 VIEWS', study_ct='XR CHEST, 2 VIEWS',
        result='Lungs are clear. No pneumothorax or pleural effusion. Cardiomediastinal silhouette is normal. No displaced rib fracture identified.',
        imp='No acute cardiopulmonary process. No displaced rib fracture.',
        mri='XR RIBS RIGHT WITH PA CHEST', mri_find='No displaced rib fracture. No pneumothorax. Lungs clear.',
        mri_imp='No rib fracture.',
        pt='thoracic', rom=[('Thoracic rotation, right', 40), ('Thoracic rotation, left', 40)],
        tests=['Rib spring test: tender at right ribs 4-6', 'Deep inspiration: reproduces pain 5/10'],
        life=['taking a deep breath', 'rolling over in bed', 'laughing or coughing'],
        demand='a chest wall contusion from the seat belt with painful breathing for several weeks'),
    'right knee contusion': dict(
        hpi='right knee pain after striking the dashboard',
        icd='S80.01XA', dx='Contusion of right knee', short='right knee contusion', region='right knee',
        complaint=['right knee pain', 'a swollen right knee where it hit the dash', 'pain in my right knee going up stairs'],
        exam='Abrasion and ecchymosis over the anterior right knee. Small effusion. Tender over the patella and medial joint line. Lachman and drawer stable. Able to bear weight with pain.',
        study='XR KNEE RIGHT, 3 VIEWS', study_ct='XR KNEE RIGHT, 3 VIEWS',
        result='No fracture. Small suprapatellar joint effusion. Joint spaces are preserved. Prepatellar soft tissue swelling.',
        imp='Small joint effusion and soft tissue swelling. No fracture.',
        mri='MRI KNEE RIGHT WITHOUT CONTRAST', mri_find='Bone marrow edema in the anterior patella consistent with contusion. Small joint effusion. Menisci and cruciate ligaments intact. Prepatellar soft tissue edema.',
        mri_imp='Patellar bone contusion with joint effusion. No internal derangement.',
        pt='knee', rom=[('R knee flexion', 135), ('R knee extension', 0)],
        tests=['Lachman: negative', 'McMurray: negative', 'Patellar grind: positive'],
        life=['climbing stairs', 'kneeling', 'standing for long periods'],
        demand='a right knee contusion with a patellar bone bruise and joint effusion'),
}

MECH = {'rear-end': 'rear-end', 'left-turn': 'left-turn', 'intersection': 'broadside (T-bone)', 'sideswipe': 'sideswipe'}


# ---------------------------------------------------------------- the crash, the same in every document of a packet

def scene(c):
    r = _crng(c, 'scene')
    hh = int(c['loss_time'][:2])
    dark = hh >= 19 or hh < 7
    ax = r.choice([('north', 'south', 'east', 'west'), ('east', 'west', 'north', 'south')])
    road, cross = c['location']['road'], c['location']['cross']
    limit = r.choice([45, 55]) if road.startswith('County') else r.choice([35, 40, 45, 50])
    kind = c['collision']
    control = 'traffic signal' if kind in ('rear-end', 'left-turn') else ('stop sign' if kind == 'intersection' and r.random() < 0.5 else ('traffic signal' if kind == 'intersection' else 'none'))
    weather = r.choice(['clear', 'clear', 'overcast', 'light rain', 'drizzle', 'sunny'])
    wet = weather in ('light rain', 'drizzle')
    if kind == 'rear-end':
        ins_dir = cl_dir = ax[0]
        ins_area, cl_area = 'front', 'rear'
        ins_speed, cl_speed = r.choice([20, 25, 30, 35]), 0
        cite = 'following too closely'
    elif kind == 'left-turn':
        ins_dir, cl_dir = ax[0], ax[1]
        ins_area, cl_area = 'right side', 'front'
        ins_speed, cl_speed = r.choice([5, 10, 10, 15]), limit - r.choice([0, 5, 5, 10])
        cite = 'failure to yield right of way on a left turn'
    elif kind == 'intersection':
        ins_dir, cl_dir = ax[2], ax[0]
        ins_area, cl_area = 'front', 'left side'
        ins_speed, cl_speed = r.choice([15, 20, 25, 30]), limit - r.choice([0, 5, 10])
        cite = 'failure to stop at a stop sign' if control == 'stop sign' else 'disregarding a red signal'
    else:
        ins_dir = cl_dir = ax[0]
        ins_area, cl_area = 'right side', 'left side'
        ins_speed, cl_speed = limit - r.choice([0, 5]), limit - r.choice([0, 5, 10])
        cite = 'improper lane change'
    injuries = c['injuries']
    amb = r.random() < (0.75 if 'concussion without loss of consciousness' in injuries else 0.45)
    next_day = (not amb) and r.random() < 0.35
    ins_trip = r.choice(['heading home from work', 'on my way to the grocery store', 'going to pick up my kid from practice',
                         'on my way to a dentist appointment', 'heading over to my sister\'s place', 'driving to the hardware store',
                         'coming back from the gym', 'on my way to work'])
    cl_trip = r.choice(['on my way to work', 'heading home from work', 'going to pick up a prescription', 'on my way to my mother\'s house',
                        'running errands', 'coming back from lunch'])
    w = c['witness']
    wpos = r.choice(['driving behind', 'stopped at the light on the cross street', 'waiting to pull out of the gas station on the corner',
                     'walking on the sidewalk', 'sitting at the bus stop'])
    return dict(
        kind=kind, dark=dark, light='dark, street lights on' if dark else ('dusk' if hh in (18, 19) else 'daylight'),
        road=road, cross=cross, town=c['location']['town'], county=c['location']['county'], limit=limit, control=control,
        weather=weather, wet=wet, surface='wet' if wet else 'dry', ins_dir=ins_dir, cl_dir=cl_dir, ins_area=ins_area, cl_area=cl_area,
        ins_speed=ins_speed, cl_speed=cl_speed, cite=cite, cited=r.random() < 0.65, ambulance=amb, ed_next_day=next_day,
        airbags=r.random() < (0.5 if kind != 'sideswipe' else 0.2), ins_trip=ins_trip, cl_trip=cl_trip,
        ins_pass=r.choice([None, None, None, 'my daughter', 'my husband', 'my wife', 'a coworker']),
        tow=r.random() < 0.6, wpos=wpos if w else None, w_favours_claimant=r.random() < 0.8, photos=r.random() < 0.7,
        ems=f"{c['location']['county'].replace(' County', '')} County EMS",
        ins_lanes=r.choice(['two lanes each way', 'two lanes in each direction with a turn lane']),
    )


def _clinic_kind(name):
    for k, key in (('Physical Therapy', 'pt'), ('Chiropractic', 'chiro'), ('Spine & Rehab', 'rehab'), ('Orthopedic', 'ortho'),
                   ('Urgent Care', 'uc'), ('Family Medicine', 'pcp'), ('Imaging Center', 'imaging')):
        if k in name:
            return key
    return 'pcp'


THERAPY = ('pt', 'chiro', 'rehab')


def care(c):
    """Every visit, its date and its charge: the medical records and the demand letter agree on them."""
    r = _crng(c, 'care')
    sc = scene(c)
    L = D(c['loss_date'])
    if sc['ed_next_day']:
        ed = L + timedelta(days=1)
        arrive = f'{r.randrange(8, 12):02d}:{r.randrange(0, 60):02d}'
    else:
        ed = L
        arrive = add_min(c['loss_time'], r.randrange(35, 110))
        if arrive >= '23:00':
            arrive = '23:05'
    los = r.randrange(150, 360)
    dc_time = add_min(arrive, los)
    ed_charge = round(r.uniform(3200, 9800), 2)
    visits, prev = [], ed
    for i, cl in enumerate(c['clinics']):
        kind = _clinic_kind(cl['name'])
        start = wk(prev + timedelta(days=r.randrange(3, 12) if i == 0 else r.randrange(7, 24)))
        if kind in THERAPY:
            n = r.randint(8, 24)
            ds, d = [], start
            while len(ds) < n:
                ds.append(d)
                d = wk(d + timedelta(days=r.choice([1, 2, 2, 3, 3, 4])))
            ch = [round(r.uniform(285, 420), 2)] + [round(r.uniform(165, 340), 2) for _ in ds[1:]]
        elif kind == 'imaging':
            ds = [start]
            ch = [round(r.uniform(1450, 2650), 2)]
        else:
            n = r.randint(2, 4)
            ds, d = [], start
            for _ in range(n):
                ds.append(d)
                d = wk(d + timedelta(days=r.randrange(10, 29)))
            lo, hi = (325, 480) if kind == 'ortho' else (180, 320)
            ch = [round(r.uniform(lo, hi), 2)] + [round(r.uniform(lo * 0.45, hi * 0.55), 2) for _ in ds[1:]]
        pain0 = r.randint(6, 8)
        pains = [max(1, round(pain0 - (pain0 - r.randint(1, 3)) * k / max(1, len(ds) - 1))) for k in range(len(ds))]
        visits.append(dict(kind=kind, dates=[d.isoformat() for d in ds], charges=ch, pains=pains, chunk=r.randint(3, 6),
                           mrn=f'{r.randrange(100000, 999999)}', start=start.isoformat()))
        prev = start
    last = max([D(v['dates'][-1]) for v in visits] + [ed])
    return dict(ed=ed.isoformat(), arrive=arrive, discharge=dc_time, ed_charge=ed_charge, ed_mrn=f"{r.choice(['E', 'M', ''])}{r.randrange(10000000, 99999999)}",
                csn=str(r.randrange(10 ** 9, 10 ** 10)), amb_charge=round(r.uniform(950, 1850), 2) if sc['ambulance'] else 0.0,
                rx_charge=round(r.uniform(24, 118), 2), clinics=visits, last=last.isoformat(), pain0=r.randint(6, 9),
                esi=r.choice([3, 3, 4]), vitals=dict(bp=f'{r.randrange(122, 158)}/{r.randrange(74, 96)}', hr=r.randrange(78, 108),
                                                     rr=r.choice([16, 18, 18, 20]), t=round(r.uniform(97.6, 98.9), 1), spo2=r.randrange(96, 100)))


def timeline(c):
    r = _crng(c, 'timeline')
    L = D(c['loss_date'])
    rep = max(D(c['reported']), L)
    rep_letter = wk(L + timedelta(days=r.randrange(9, 28)))
    cl_stmt = wk(L + timedelta(days=r.randrange(2, 7)))
    if c['attorney'] and cl_stmt >= rep_letter:
        cl_stmt = wk(L + timedelta(days=2))
    tl = dict(ins_stmt=wk(rep + timedelta(days=r.randrange(0, 4))), cl_stmt=cl_stmt, wit_stmt=wk(L + timedelta(days=r.randrange(3, 15))),
              rep_letter=rep_letter, inspect=wk(L + timedelta(days=r.randrange(2, 9))))
    tl['supplement'] = wk(tl['inspect'] + timedelta(days=r.randrange(6, 16)))
    last = D(care(c)['last'])
    tl['demand'] = wk(max(last + timedelta(days=r.randrange(30, 95)), L + timedelta(days=r.randrange(120, 200))))
    return tl


# ---------------------------------------------------------------- recorded statement

def _other_people(c, tag):
    r = _crng(c, tag)
    kind = r.choice(['Distribution Center', 'Medical Group', 'Public Schools', 'Manufacturing', 'Credit Union', 'Home Health', 'Logistics'])
    return dict(employer=f'{r.choice(TOWNS + SURNAMES)} {kind}', title=r.choice(cases.JOB_TITLES), years=r.randint(1, 19),
                street=f"{r.randrange(100, 9899)} {r.choice(cases.STREET_WORDS)} {r.choice(cases.STREET_TYPES)}", town=r.choice(TOWNS),
                zip=str(r.randrange(60000, 79999)), married=r.choice(['Married.', 'Single.', 'Divorced.', 'Married, yes.']),
                vehicle=r.choice(['Honda Accord', 'Chevy Equinox', 'Ford Escape', 'Nissan Sentra', 'Subaru Outback', 'Toyota Tacoma']),
                glasses=r.random() < 0.4)


def _statement(c, rng, speaker):
    sc, cr, tl = scene(c), care(c), timeline(c)
    ins, cl = c['insured'], c['claimant']
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    road, cross, town = sc['road'], sc['cross'], sc['town']
    verbose = rng.uniform(0.45 if speaker == 'witness' else 0.05, 1.0) ** 0.8  # how chatty: drives the length
    ex = []

    def qa(q, a):
        ex.append((q, a))

    def maybe(q, a, p=None):
        if rng.random() < (verbose if p is None else p * (0.35 + 0.65 * verbose)):
            qa(q, a)

    def more(section):
        pool = _extras(c, sc, rng, speaker, section)
        k = min(len(pool), round(len(pool) * verbose * rng.uniform(0.7, 1.15)))
        for i in sorted(rng.sample(range(len(pool)), k)):
            qa(*pool[i])

    def told(q, story):
        """A long answer, broken up by the interviewer's prompts when the speaker is chatty."""
        parts = [x.strip().rstrip('.') + '.' for x in story.split('. ') if x.strip()]
        n = 1 if verbose < 0.45 or len(parts) < 2 else min(len(parts), rng.randint(2, 3))
        cuts = sorted(rng.sample(range(1, len(parts)), n - 1)) if n > 1 else []
        last = 0
        for j, cut in enumerate(cuts + [len(parts)]):
            qa(q if j == 0 else rng.choice(['Okay.', 'Uh-huh. Go ahead.', 'Okay. And then what happened?', 'Go on.', 'Mm-hmm.', 'And then?']), ' '.join(parts[last:cut]))
            last = cut

    if speaker == 'insured':
        p, me, other, myv, ov = ins, 'insured', cl, iv, cv
        sdate = tl['ins_stmt']
    elif speaker == 'claimant':
        p, me, other, myv, ov = cl, 'claimant', ins, cv, iv
        sdate = tl['cl_stmt']
    else:
        p, me, other, myv, ov = c['witness'], 'witness', None, None, None
        sdate = tl['wit_stmt']
    if speaker == 'claimant':
        job = dict(employer=cl['jobs'][0]['employer'], title=cl['jobs'][0]['title'],
                   years=max(1, (D(c['loss_date']) - D(cl['jobs'][0]['hired'])).days // 365), **{k: v for k, v in _other_people(c, 'clp').items() if k in ('married', 'glasses')})
        home = cl['address']
    else:
        o = _other_people(c, speaker)
        job = o
        home = ins['address'] if speaker == 'insured' else dict(street=o['street'], town=o['town'], state='WM', zip=o['zip'])
    adj = c['insurer']['bi_adjuster'] if speaker == 'claimant' else c['insurer']['adjuster']
    start = f'{rng.randrange(9, 16):02d}:{rng.randrange(0, 60):02d}'
    L = D(c['loss_date'])
    ldate = long_date(L)

    # opening
    qa(f"This is {adj} with {c['insurer']['name'].rstrip('.')}. Today is {long_date(sdate)} and the time is {ampm(start)} I'm speaking by telephone with {p['name']} regarding claim number {c['claim_number']}, a motor vehicle accident that occurred on {ldate}. {p['first']}, this statement is being recorded with your permission. Is that correct?",
       pick(rng, 'Yes.', 'Yes, that\'s fine.', 'Yes, it is.'))
    qa('And you understand that I am recording our conversation?', pick(rng, 'Yes.', 'I do.', 'Yes, I understand.'))
    qa('Could you please state your full name and spell your last name for me?', f"{p['name'].replace('.', '')}. Last name is {'-'.join(p['last'].upper())}.")
    qa('And your date of birth?', long_date(D(p['dob'])) + '.')
    qa('What is your current address?', f"{home['street']}, {home['town']}, {home.get('state', 'WM')} {home['zip']}.")
    maybe('How long have you lived there?', pick(rng, 'About three years.', 'Going on eight years now.', 'Since 2019.', 'A little over a year.', 'Most of my life, really.'))
    qa('And the best phone number to reach you?', f"{p['phone']}.")
    maybe('Are you married?', job['married'], 0.6)
    if speaker != 'witness':
        qa('Do you have a valid driver\'s license?', pick(rng, 'Yes.', 'Yes, from WM.', 'Yes, it\'s current.'))
        maybe('Any restrictions on the license?', 'Corrective lenses.' if job['glasses'] else 'No, none.')
        if job['glasses']:
            maybe('Were you wearing your glasses at the time?', pick(rng, 'Yes, I always wear them to drive.', 'Yes.'), 0.8)
    more('id')
    # employment
    qa('Are you currently employed?', pick(rng, f"Yes, I work at {job['employer']}.", f"Yes. {job['employer']}.", f"I am, at {job['employer']}."))
    qa('What do you do there?', pick(rng, f"I'm {a_job(job['title'])}.", f"{job['title']}.", f"My title is {job['title']}."))
    maybe('How long have you worked there?', pick(rng, f"About {job['years']} years.", f"{job['years']} years in {'March' if job['years'] % 2 else 'the fall'}.", f"Going on {job['years']} years."))
    if speaker == 'claimant':
        jb = cl['jobs'][0]
        qa('Are you full-time?', pick(rng, 'Full-time, yes.', 'Yes, forty hours a week, sometimes more.', 'Full-time.'))
        maybe('Hourly or salary?', f"Hourly, {money(jb['hourly_rate'])} an hour." if jb['hourly_rate'] else 'Salary.', 0.7)

    if speaker in ('insured', 'claimant'):
        # the trip
        trip = sc['ins_trip'] if me == 'insured' else sc['cl_trip']
        qa(f"Let's talk about the accident on {ldate}. What vehicle were you driving?", f"My {car(myv)}. It's {pick(rng, 'a', 'kind of a')} {myv['colour'].lower()} {pick(rng, 'color', 'one')}.")
        qa('Who owns that vehicle?', pick(rng, 'I do.', 'I do. It\'s paid off.', 'Me. Well, me and the bank.', 'It\'s in my name.'))
        maybe('Any mechanical problems with it before the accident? Brakes, lights, anything like that?', pick(rng, 'No, it was running fine.', 'No. I just had the brakes done in the spring.', 'Nothing I know of.'))
        passenger = sc['ins_pass'] if me == 'insured' else None
        qa('Was anyone else in the vehicle with you?', f"Yes, {passenger} was in the front seat." if passenger else pick(rng, 'No, just me.', 'No, I was by myself.', 'No.'))
        qa('Where were you coming from and where were you going?', pick(rng, f"I was {trip}.", f"I was {trip}. I'd just left the house maybe ten minutes before.", f"I was {trip}, so I was going {(sc['ins_dir'] if me == 'insured' else sc['cl_dir'])} on {road if not (me == 'insured' and sc['kind'] == 'intersection') else cross}."))
        maybe('Were you in a hurry at all?', pick(rng, 'No, not at all.', 'No. I had plenty of time.', 'No, I wasn\'t running late or anything.'))
        maybe(f"How familiar are you with that area, {road} and {cross}?", pick(rng, 'Very. I drive through there every day.', 'I go through there a few times a week.', 'Pretty familiar. It\'s near my work.'))
        maybe('Were you on the phone or using any device at the time?', pick(rng, 'No. My phone was in my purse.' if p['first'] else '', 'No, my phone was in the cup holder.', 'No. Absolutely not.', 'No, it was in my pocket.'), 0.85)
        maybe('Had you had anything to drink or taken any medication that day?', pick(rng, 'No.', 'No, nothing.', 'Just my coffee in the morning.'), 0.7)
        more('trip')
        # weather and road
        qa('What were the weather conditions?', {'clear': pick(rng, 'Clear. It was a nice day.', 'Clear, no rain.'), 'sunny': 'Sunny. Very sunny actually.',
                                                  'overcast': pick(rng, 'Cloudy, but it wasn\'t raining.', 'Overcast.'),
                                                  'light rain': pick(rng, 'It was raining a little. Light rain.', 'Light rain, I had my wipers on low.'),
                                                  'drizzle': pick(rng, 'Kind of drizzly.', 'It was drizzling on and off.')}[sc['weather']])
        qa('And the road surface, was it wet or dry?', 'It was wet.' if sc['wet'] else pick(rng, 'Dry.', 'It was dry.'))
        qa('Was it daylight or dark?', 'It was dark, but the street lights were on.' if sc['dark'] else pick(rng, 'Daylight.', 'It was light out.', 'Broad daylight.'))
        maybe('How was traffic?', pick(rng, 'Moderate. Normal for that time of day.', 'Pretty light.', 'Kind of busy, it was around rush hour.', 'Not bad.'))
        qa(f"Describe {road} at that location for me. How many lanes?", pick(rng, f"It's {sc['ins_lanes']}.", f"{sc['ins_lanes'].capitalize()}.") if sc['kind'] in ('sideswipe', 'left-turn') else pick(rng, 'One lane each way.', 'One lane each direction, with a turn lane at the light.', 'Two lanes, one each way.'))
        qa('What is the speed limit there?', pick(rng, f"{sc['limit']}.", f"I believe it's {sc['limit']}.", f"{sc['limit']} miles an hour."))
        if sc['control'] != 'none':
            qa('Is there a traffic control at the intersection?', f"There's a stop sign on {cross}. {road} doesn't stop." if sc['control'] == 'stop sign' else pick(rng, 'Yes, there\'s a light.', 'It\'s a traffic light.'))
        # the collision
        told('Okay. In your own words, tell me what happened.', _account(c, sc, rng, me))
        more('collision')
        _collision_detail(c, sc, rng, me, qa, maybe)
        qa('How fast were you going at the time of impact?', _speed_answer(sc, rng, me))
        maybe(f"How fast do you think the other vehicle was going?", _other_speed(sc, rng, me), 0.8)
        qa('Where on your vehicle was the impact?', _impact_answer(sc, rng, me, myv))
        maybe('Did your airbags deploy?', ('Yes, the front ones and the side curtain.' if sc['airbags'] else 'No.') if me == 'claimant' else 'No.', 0.8)
        qa('After the impact, where did the vehicles end up?', pick(rng, 'We both ended up in the intersection, kind of angled.', 'I pulled over to the shoulder after. The other car stayed where it was.', 'Mine got pushed a few feet forward. We both stayed there till the police came.', f"We ended up just past {cross}, on the right side."))
        qa('Did the police come to the scene?', pick(rng, f"Yes, a deputy from the {c['police']['agency']}." if 'Sheriff' in c['police']['agency'] else f"Yes, {c['police']['agency']} came.", f"Yes, {c['police']['agency']}. They took a report."))
        maybe('Do you know if anyone was given a ticket?', _ticket_answer(sc, rng, me), 0.85)
        maybe(f"Did you speak with the other driver?", _talk_other(sc, rng, me, other), 0.9)
        if sc['photos']:
            maybe('Did you take any photos at the scene?', pick(rng, 'Yes, I took some of both cars on my phone.', 'A few, yes. I can send them to you.', 'My passenger did. I can send them.' if passenger else 'Yes, of the damage.'), 0.8)
        maybe('Were there any witnesses?', (f"There was a {pick(rng, 'lady', 'young woman', 'guy', 'man')} who stopped and gave the officer {pick(rng, 'her', 'his', 'their')} name." if c['witness'] else pick(rng, 'Not that I know of.', 'I don\'t think anybody stopped.', 'No, nobody stuck around.')), 0.9)
        qa('Was your vehicle driveable afterwards?', f"No, it was towed{' to ' + c['tow']['name'] if rng.random() < 0.5 else ''}." if (sc['tow'] and me == 'claimant') else pick(rng, 'Yes, I drove it home.', 'It was driveable, but the fender was rubbing the tire.', 'I could drive it, yes.'))
        more('after')
        # injuries
        if me == 'claimant':
            inj = [INJ[k] for k in c['injuries']]
            first = rng.choice(inj[0]['complaint'])
            qa('Were you injured in the accident?', pick(rng, f"Yes. I have {first}.", f"Yes. Right away I had {first}.", f"Yes. I hit pretty hard. I have {first}."))
            for i in inj[1:]:
                qa('Anything else?', pick(rng, f"And {rng.choice(i['complaint'])}.", f"Also {rng.choice(i['complaint'])}."))
            if sc['ambulance']:
                qa('Did you go to the hospital?', f"Yes, the ambulance took me to {c['hospital']['name']}.")
            elif sc['ed_next_day']:
                qa('Did you go to the hospital?', pick(rng, f"Not that day. I thought I was okay. The next morning I could barely move, so I went to {c['hospital']['name']}.", f"The next day. I woke up really sore and went to the emergency room at {c['hospital']['name']}."))
            else:
                qa('Did you go to the hospital?', pick(rng, f"Yes, my {pick(rng, 'husband', 'sister', 'son', 'friend')} drove me to {c['hospital']['name']} that afternoon.", f"Yes, I drove myself to {c['hospital']['name']} after the police left."))
            maybe('What did they do for you there?', pick(rng, f"They did X-rays{' and a CT scan of my head' if 'concussion without loss of consciousness' in c['injuries'] else ''}, gave me something for the pain and sent me home.", 'They took X-rays and gave me a shot for the pain and a prescription for muscle relaxers.', 'They checked me over, did X-rays and told me to follow up with my doctor.'), 0.9)
            started = [(cl0, v) for cl0, v in zip(c['clinics'], cr['clinics']) if D(v['start']) <= tl['cl_stmt']]
            if started:
                qa('Have you had any treatment since then?', f"I've started going to {started[0][0]['name']}. I've been {('a couple of times so far' if started[0][1]['kind'] in THERAPY else 'once')}.")
            else:
                qa('Have you had any treatment since then?', pick(rng, f"I have an appointment set up at {c['clinics'][0]['name']}.", f"Not yet. The ER said to follow up, so I'm getting in with {c['clinics'][0]['name']}."))
            qa('Have you missed any time from work?', pick(rng, f"Yes. I haven't been back since. My doctor has me off.", 'Yes, I\'ve been out since the accident.', 'Yes. I tried to go in one day and had to leave.'))
            maybe('Before this accident, had you ever injured your neck, back, or any of the areas you\'ve mentioned?', pick(rng, 'No, never.', 'No. I\'ve never had any problems like this.', 'I pulled a muscle in my back years ago, like ten years ago, but nothing since.'), 0.9)
            maybe('Any prior car accidents?', pick(rng, 'No.', 'One small fender-bender in college. Nobody was hurt.', 'No, this is my first.'), 0.8)
            maybe('How are you feeling today?', pick(rng, 'Still really sore. Some days are better than others.', 'Not great. The headaches are the worst part.' if 'concussion without loss of consciousness' in c['injuries'] else 'Not great. It still hurts to do basic things.', 'A little better, but I\'m nowhere near normal.'), 0.85)
            maybe('Do you have health insurance?', pick(rng, 'Yes, through work.', 'Yes, through my employer.', 'Yes.'), 0.6)
        else:
            qa('Were you injured?', pick(rng, 'No. I was shaken up but I wasn\'t hurt.', 'No, I was fine. A little sore the next day, that\'s all.', 'No.'))
            if sc['ins_pass']:
                qa('Was your passenger injured?', pick(rng, 'No, they were fine.', 'No. Just shook up.'))
            qa(f"Do you know whether the other driver was hurt?", pick(rng, 'They said their neck hurt. The ambulance came for them.' if sc['ambulance'] else 'She said she was okay at the scene. She was walking around and talking.', 'I don\'t know. They seemed okay but they were upset.', 'They were holding their neck. I think the ambulance checked them out.'))
    else:
        w = c['witness']
        wpos = sc['wpos']
        qa(f"I understand you saw the accident on {ldate} at {road} and {cross}. Is that right?", pick(rng, 'Yes, I did.', 'Yes. I saw the whole thing.', 'Yes.'))
        qa('Do you know either of the drivers involved?', pick(rng, 'No. I\'d never seen either of them before.', 'No, not at all.', 'No.'))
        qa('Where were you when it happened?', f"I was {wpos}.")
        maybe('What were you doing there?', pick(rng, 'Just heading home.', 'I was on my way to work.', 'Waiting for my ride.', 'I was getting gas.'), 0.8)
        qa('What were the weather and road conditions?', ('It was raining a little and the road was wet.' if sc['wet'] else pick(rng, 'Clear and dry.', 'Dry. It was a nice day.')) + (' It was dark.' if sc['dark'] else ''))
        qa('Did you have a clear view?', pick(rng, 'Yes, nothing was in the way.', 'Yes, I was looking right at it.', 'Pretty clear, yes.'))
        told('Tell me what you saw.', _witness_account(c, sc, rng))
        more('collision')
        maybe('What drew your attention to the vehicles?', pick(rng, 'The sound of the brakes, I think.', 'I was just watching the light.', 'I saw the car coming fast and thought, that\'s not going to stop.'))
        maybe('Did you hear a horn or brakes before the impact?', pick(rng, 'I heard brakes right before.', 'No horn. Maybe brakes at the last second.', 'I don\'t remember a horn.'))
        qa('Did you speak to either driver?', pick(rng, 'I asked the lady in the ' + cv['make'] + ' if she was okay. She said her neck hurt.', 'I went over to make sure everyone was okay and stayed until the police got there.', 'Just to ask if they were okay.'))
        qa('Did you give a statement to the police?', pick(rng, 'Yes, I gave the officer my name and told him what I saw.', 'Yes, I talked to the deputy.' if 'Sheriff' in c['police']['agency'] else 'Yes, I talked to the officer.', 'Yes. They took my information.'))
        maybe('Did either driver say anything about how it happened?', pick(rng, f"The {iv['make']} driver kept saying they didn't see the other car.", 'Not to me.', 'The man said something like the other car came out of nowhere.'), 0.8)
        maybe('Were you injured or was your vehicle involved in any way?', 'No, not at all.', 0.8)
        more('w_after')
    more('end')
    # closing
    qa('Is there anything else you\'d like to add that I haven\'t asked about?', pick(rng, 'No, I think that\'s everything.', 'No.', 'Just that I want this taken care of.', 'No, that\'s it.'))
    qa('Has everything you have told me today been true and correct to the best of your knowledge?', pick(rng, 'Yes.', 'Yes, it has.'))
    qa(f"And did you understand that this statement was being recorded, and was it recorded with your permission?", pick(rng, 'Yes.', 'Yes, it was.', 'Yes, with my permission.'))
    end = add_min(start, max(9, len(ex) // 3 + rng.randrange(2, 9)))
    qa(f"Thank you, {p['first']}. That concludes the statement. The time is {ampm(end)}.", None)
    return ex, sdate, start, end, adj, p, me


def _extras(c, sc, rng, speaker, section):
    """Optional probing questions by section; a chatty statement asks most of them."""
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    road, cross = sc['road'], sc['cross']
    me_v = iv if speaker == 'insured' else cv
    ov = cv if speaker == 'insured' else iv
    pk = lambda *o: rng.choice(o)
    if section == 'id':
        out = [('Is that a house or an apartment?', pk('A house.', 'An apartment.', 'It\'s a townhouse.', 'A duplex. I rent the upstairs.')),
               ('Who lives there with you?', pk('Just me.', 'My wife and two kids.', 'My husband.', 'My partner and my daughter.', 'My mom lives with me.')),
               ('Is that a cell phone or a landline?', pk('Cell.', 'My cell.', 'Cell phone.')),
               ('Do you have an email address we can use?', pk('Yes, it\'s on file. The same one.', 'I\'d rather you just call.', 'Yes, you have it already.')),
               ('Do you speak and understand English comfortably, or would you like an interpreter?', pk('English is fine.', 'No, English is fine.')),
               ('Are you taking any medication right now that would affect your memory or your ability to give this statement?', pk('No.', 'No, nothing like that.'))]
        if speaker != 'witness':
            out += [('How long have you been driving?', pk('Since I was sixteen.', 'About twenty years.', 'A long time. Over twenty-five years.')),
                    ('Any tickets or accidents in the last five years?', pk('No.', 'One speeding ticket, maybe three years ago.', 'No, nothing.', 'A parking ticket, if that counts.'))]
        else:
            out += [('And what kind of vehicle do you drive?', pk('A Honda Civic.', 'A pickup, a Silverado.', 'I don\'t have a car right now.', 'A minivan.'))]
        return out
    if section == 'trip':
        return [('What time did you leave?', pk('Maybe fifteen minutes before.', 'Around twenty minutes before it happened.', 'I\'m not sure exactly. Not long before.')),
                ('Was there anything distracting you? Radio, food, anything like that?', pk('The radio was on, but low.', 'No.', 'No, nothing.')),
                ('Was your seat belt on?', pk('Yes.', 'Yes, always.', 'Yes, it was.')),
                ('Were your headlights on?', pk('Yes, they\'re automatic.', 'Yes.', 'I think so. They come on by themselves.')),
                (f"How long have you had the {me_v['make']}?", pk('About two years.', 'Since it was new.', 'A little over a year.', 'Four years.')),
                ('Any aftermarket equipment on the vehicle? Lift kit, tinted windows, anything like that?', pk('No.', 'Just tinted windows.', 'Remote start, that\'s all.')),
                (f"Is {road} a road you use often?", pk('Every day.', 'A few times a week.', 'Pretty often.')),
                ('Were you following a GPS or navigation app?', pk('No, I knew where I was going.', 'No.', 'It was on, but I wasn\'t looking at it.'))]
    if section == 'collision':
        out = [('What lane were you in?', pk('The right lane.', 'The only lane. It\'s one lane each way there.', 'The left lane.') if speaker != 'witness' else pk('I wasn\'t in the road.', 'I was off to the side.')),
               ('How far away from the intersection did you first see the other car?', pk('Hard to say. Maybe a hundred feet.', 'Not far. A few car lengths.', 'I\'m not sure.')),
               ('Could you see the driver?', pk('Not really.', 'Not until after.', 'I could see there was one person in it.')),
               ('Was there any other traffic around you?', pk('A couple of cars, but nobody else was involved.', 'There was a car behind me.', 'Not much.')),
               ('Were there any pedestrians or bicyclists nearby?', pk('No.', 'Not that I saw.', 'There was someone on the sidewalk, I think.')),
               ('Did anything block your view?', pk('No.', 'No, it was clear.', 'There was a truck parked on the corner, but I could see past it.')),
               ('How loud was the impact?', pk('Very loud. Like a bang.', 'Loud. Everyone looked.', 'It was a big crunch.')),
               ('Did either vehicle spin or roll?', pk('No.', 'Mine turned a little.', 'No, they just stopped.')),
               ('Was there any debris in the road afterward?', pk('Yes, pieces of bumper everywhere.', 'Some glass and plastic.', 'A lot of plastic from the bumper.')),
               ('Did any fluids leak?', pk('I think coolant. There was steam.', 'Not that I saw.', 'Something was dripping.'))]
        if speaker == 'witness':
            out += [('How far were you from the impact?', pk('Maybe fifty feet.', 'Across the street, so maybe sixty feet.', 'Close. Thirty feet.')),
                    (f"What color was the {iv['make']}?", f"{iv['colour']}, I think."),
                    (f"And the {cv['make']}?", pk(f"{cv['colour']}.", f"Kind of {cv['colour'].lower().split()[-1]}.")),
                    ('Who was at fault, in your opinion?', pk(f"The {iv['make']}. No question.", f"The {iv['make']}, I\'d say.", 'I\'d rather not guess.') if sc['w_favours_claimant'] else pk('I honestly can\'t say.', 'Maybe a bit of both.')),
                    ('Did you see what the signal was?', pk('Yes, I was watching it.', 'Not exactly at the moment it happened.', 'I think so.') if sc['control'] == 'traffic signal' else pk('There\'s no light there, just the stop sign.', 'It\'s a stop sign.'))]
        return out
    if section == 'after':
        out = [('How long were you at the scene?', pk('About an hour.', 'Forty-five minutes or so.', 'A long time. Over an hour.')),
               ('Did anyone call 911?', pk('Yes, I did.', 'The other driver did, I think.', 'A bystander called.')),
               ('Did you exchange insurance information?', pk('Yes.', 'The officer did it for us.', 'Yes, we took pictures of each other\'s cards.')),
               ('Did the officer give you a report number?', pk(f"Yes, it's {c['police']['report']}.", 'Yes, it\'s on a little slip. I can send it.', 'Yes.')),
               ('Where is the vehicle now?', pk(f"At {c['shop']['name']}.", f"It went to {c['tow']['name']}'s yard.", 'In my driveway.', 'At the body shop.')),
               ('Have you rented a car?', pk(f"Yes, from {c['rental']['name']}.", 'Not yet.', 'I\'m borrowing my brother\'s truck.')),
               ('Was there any damage to the vehicle from before this accident?', pk('No, none.', 'A small scratch on the bumper, that\'s all.', 'A crack in the windshield. That was already there.')),
               ('Have you ever had another claim with any insurance company?', pk('No.', 'A windshield claim a few years ago.', 'One, a long time ago.'))]
        return out
    if section == 'w_after':
        return [('How long did you stay at the scene?', pk('Until the police came, maybe twenty minutes.', 'About half an hour.', 'Until the ambulance left.')),
                ('Did you call 911?', pk('Yes, I called right away.', 'Someone else already had.', 'I did, yes.')),
                ('Did you see anyone get hurt?', pk(f"The {cv['make']} driver was holding their neck.", 'The driver of the second car looked hurt. They stayed in the car.', 'I couldn\'t tell. They were both shaken up.')),
                ('Did an ambulance come?', 'Yes, it came for the other driver.' if sc['ambulance'] else pk('Not while I was there.', 'I don\'t think so.')),
                ('Did you take any photos or video?', pk('No, I didn\'t think to.', 'I took one picture after.', 'No.')),
                ('Has anyone else contacted you about the accident?', pk('No, you\'re the first.', 'The officer called me once to check something.', 'No.')),
                ('If needed, would you be willing to sign a written statement?', pk('Yes, that\'s fine.', 'Sure.', 'I guess so, yes.')),
                ('Was the sun or anything else in your eyes?', pk('No.', 'No, the sun was behind me.', 'No, it was overcast.')),
                ('Did you see the drivers get out of their cars?', pk('Yes, they both got out after a minute.', f"The {iv['make']} driver got out right away.", 'One of them did.')),
                ('Did either driver appear impaired in any way?', pk('No.', 'Not that I could tell.', 'No, they seemed upset, that\'s all.')),
                ('Did you notice either car\'s turn signals?', pk('No.', 'I didn\'t notice.', 'I don\'t remember seeing any.'))]
    if section == 'end':
        return [('Is there anyone else you think we should talk to?', pk('No.', 'Not that I can think of.', 'Maybe the officer.')),
                ('Do you have any questions for me?', pk('How long will this take?', 'When will I hear back?', 'No.', 'What happens next?')),
                ('If you think of anything else, you can call me directly. Do you have my number?', pk('Yes, I have it.', 'Can you give it to me again?', 'Yes.'))]
    return []


def _account(c, sc, rng, me):
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    road, cross = sc['road'], sc['cross']
    k = sc['kind']
    if me == 'insured':
        oc = f"the {cv['make']}"
        return {
            'rear-end': pick(rng, f"I was going {sc['ins_dir']} on {road}, behind {oc}. We were coming up on the light at {cross} and it was green, and then all of a sudden {oc} just stopped. Slammed on the brakes. I hit my brakes as hard as I could but I couldn't stop in time and I bumped into the back of it.",
                             f"Traffic was moving along on {road}. {cap(oc)} was in front of me. The light at {cross} turned yellow and I figured we'd both go through, but they stopped short, really short, and I ran into them. I wasn't following that close. They just stopped for no reason."),
            'left-turn': pick(rng, f"I was going {sc['ins_dir']} on {road} and I was turning left onto {cross}. I had a green light. I waited for the cars coming the other way and there was a gap. {cap(oc)} was way back, I mean way back, so I started my turn. They must have been flying because they were on me before I got across.",
                              f"I had the green and I was in the left turn lane on {road} to go onto {cross}. I looked, the {cv['make']} was far enough back, so I went. I think they sped up to make the light. They hit the passenger side of my car."),
            'intersection': (pick(rng, f"I was on {cross} heading {sc['ins_dir']}. I came to a complete stop at the stop sign. I looked left, looked right, nothing was coming, so I pulled out. Then out of nowhere {oc} was there. It came over the rise really fast.",
                                  f"I stopped at the stop sign on {cross}. I always stop there. I looked both ways and I didn't see anything, and as I was going across {road} the {cv['make']} hit me. I honestly don't know where they came from.")
                             if sc['control'] == 'stop sign' else
                             pick(rng, f"I was going {sc['ins_dir']} on {cross}. My light was green. I'm sure it was green. I went into the intersection and {oc} came from my left and we hit. I think they ran the red.",
                                  f"My light was green on {cross}. I was going through and {oc} came through on {road}. I'm pretty sure it was their red. It happened so fast.")),
            'sideswipe': pick(rng, f"I was going {sc['ins_dir']} on {road} in the left lane. I needed to get over to the right lane to make my turn, so I put my signal on and checked my mirror and it was clear. When I started over, the {cv['make']} was suddenly right there. I think it was in my blind spot or it sped up. Honestly I think it drifted over too.",
                              f"I was in the left lane on {road}. I signaled, looked, and started moving into the right lane. Next thing I hear this scraping noise. The {cv['make']} was right next to me. I don't know where it came from. I never saw it in my mirror."),
        }[k]
    oc = f"the {iv['make']}"
    return {
        'rear-end': pick(rng, f"I was going {sc['cl_dir']} on {road} and I was stopped at the red light at {cross}. I'd been stopped for a few seconds, maybe five seconds, and then I got slammed from behind. I didn't even see {oc} coming. My head went back into the headrest and then forward.",
                         f"The light at {cross} was red so I stopped. I was first in line. I was sitting there with my foot on the brake and {oc} just plowed into the back of me. It pushed me forward a few feet. I looked in the mirror after and the driver was looking down."),
        'left-turn': pick(rng, f"I was going {sc['cl_dir']} on {road}, straight through the intersection at {cross}. I had a green light. {cap(oc)} was coming the other way and it just turned left right in front of me. There was nothing I could do. I slammed on the brakes but I hit the side of it.",
                          f"I had a green light on {road}. I was going straight. {cap(oc)} was waiting to turn left, and right when I got to the intersection it turned in front of me. I didn't have time to stop. I hit the passenger side."),
        'intersection': (pick(rng, f"I was going {sc['cl_dir']} on {road}. {road} doesn't have a stop there, only {cross} does. {cap(oc)} came off {cross} and just went right through the stop sign. It didn't even slow down. It hit my driver's door.",
                                f"I was driving on {road} like normal. {cap(oc)} was on {cross}. I saw it coming up to the stop sign and I thought it was going to stop, but it didn't. It rolled right out in front of me and hit my side.")
                         if sc['control'] == 'stop sign' else
                         pick(rng, f"My light was green. I was going {sc['cl_dir']} on {road} through the intersection at {cross}, and {oc} ran the red light and hit me on the driver's side.",
                              f"I had a green light on {road}. {cap(oc)} came from {cross} and ran the red. It T-boned me on my side.")),
        'sideswipe': pick(rng, f"I was going {sc['cl_dir']} on {road} in the right lane. {cap(oc)} was in the left lane, a little ahead of me. All of a sudden it came over into my lane. No signal, nothing. It hit the whole driver's side of my car and pushed me toward the curb.",
                          f"I was in the right lane on {road}, just driving. {cap(oc)} started coming over into my lane. I honked but it kept coming. It scraped down my driver's side."),
    }[k]


def _collision_detail(c, sc, rng, me, qa, maybe):
    k = sc['kind']
    if me == 'insured':
        if k == 'rear-end':
            qa('How far behind the other vehicle were you?', pick(rng, 'A couple of car lengths. Two, maybe three.', 'I was a safe distance back. A few car lengths.', 'Not that close. Maybe two car lengths.'))
            maybe('Did you see their brake lights?', pick(rng, 'Yes, but it was all at once.', 'I saw them come on, but they stopped really hard.', 'I think so. It happened fast.'))
        elif k == 'left-turn':
            qa('Did you have a green arrow or a regular green light?', pick(rng, 'A regular green. There\'s no arrow there.', 'Just a green ball.', 'Regular green.'))
            qa('When you started your turn, how far away was the other vehicle?', pick(rng, 'Maybe half a block. Far enough.', 'Several hundred feet, I thought.', 'Far. Like by the gas station.'))
        elif k == 'intersection':
            qa('When did you first see the other vehicle?', pick(rng, 'Right before the impact. A second, maybe.', 'Not until it was right there.', 'When I was already in the intersection.'))
            maybe('Is there anything blocking the view at that corner?', pick(rng, 'There\'s a hedge and a sign on the corner. You have to pull up a bit to see.', 'Kind of. There\'s a bit of a hill.', 'Parked cars sometimes.'))
        else:
            qa('Did you use your turn signal?', pick(rng, 'Yes.', 'Yes, I always do.', 'Yes, I had it on.'))
            qa('Did you look over your shoulder before changing lanes?', pick(rng, 'I checked my mirror.', 'I looked in the mirror and I think I glanced over.', 'Yes. Well, the mirror.'))
    else:
        if k == 'rear-end':
            qa('How long had you been stopped before the impact?', pick(rng, 'A few seconds. Five seconds maybe.', 'Long enough to come to a full stop and sit there.', 'Maybe three or four seconds.'))
            maybe('Did you see the other vehicle in your mirror before it hit you?', pick(rng, 'I looked up and it was right there. I braced myself.', 'No, I didn\'t see it until it hit me.', 'At the last second.'))
        elif k == 'left-turn':
            qa('What color was your light as you entered the intersection?', pick(rng, 'Green.', 'Green. Solid green.', 'It was green.'))
            qa('Did you brake or swerve?', pick(rng, 'I braked as hard as I could.', 'I hit the brakes and tried to go right, but there wasn\'t time.', 'I braked. There was no time to swerve.'))
        elif k == 'intersection':
            qa('Did you have a stop sign or a light?' if sc['control'] == 'stop sign' else 'What color was your light?', 'No stop sign for me. Only the cross street has one.' if sc['control'] == 'stop sign' else pick(rng, 'Green.', 'It was green. I\'m sure.'))
            qa('When did you first see the other vehicle?', pick(rng, 'When it was coming up to the intersection. I thought it would stop.', 'Just a second before it hit me.', 'Right as it pulled out.'))
        else:
            qa('Did you see a turn signal on the other vehicle?', pick(rng, 'No. No signal.', 'No, I didn\'t see one.', 'If it was on I didn\'t see it.'))
            qa('Were you staying in your lane?', pick(rng, 'Yes. I was in the middle of my lane.', 'Yes, absolutely.', 'Yes.'))
    maybe('Did you sound your horn?', pick(rng, 'No, there wasn\'t time.', 'I don\'t think so.', 'Yes, right before.'), 0.6)
    maybe('Did you brake before the impact?', pick(rng, 'Yes.', 'Yes, hard.', 'I think so, it was all really fast.'), 0.7)


def _speed_answer(sc, rng, me):
    s = sc['ins_speed'] if me == 'insured' else sc['cl_speed']
    if s == 0:
        return pick(rng, 'I was stopped. Zero.', 'I wasn\'t moving. I was stopped at the light.', 'I was at a complete stop.')
    s2 = s - (5 if me == 'insured' and s > 10 else 0)
    return pick(rng, f'About {s2}.', f'Maybe {s2} miles an hour.', f'Under the limit. {s2}, {s2 + 5} at most.', f'I\'d say {s2}.')


def _other_speed(sc, rng, me):
    if me == 'insured':
        if sc['kind'] == 'rear-end':
            return pick(rng, 'They were stopping.', 'They went from moving to stopped really fast.')
        return pick(rng, f"Fast. Over the limit. At least {sc['limit'] + 15}.", 'Too fast. Definitely over the limit.', f"I'd guess {sc['limit'] + 10} or more.")
    return pick(rng, 'Fast. Faster than it should have been.', f"I don't know. {sc['ins_speed'] + 10}? It didn't slow down.", 'I don\'t know, I didn\'t see it coming.', 'It didn\'t seem to slow down at all.')


def _impact_answer(sc, rng, me, v):
    area = sc['ins_area'] if me == 'insured' else sc['cl_area']
    return {'front': pick(rng, 'The front end. The bumper and hood.', 'Front. The bumper is pushed in and the hood is buckled.', 'The front, mostly the driver\'s side of the front.'),
            'rear': pick(rng, 'The rear. The back bumper and the hatch.' if 'Utility' in v.get('body', '') else 'The back. Bumper and trunk.', 'The rear end. It\'s pushed in pretty bad.'),
            'right side': pick(rng, 'The passenger side, the front door and fender.', 'The right side. Front fender and the passenger door.'),
            'left side': pick(rng, 'The driver\'s side. Both doors.', 'The driver\'s door and the front fender.', 'My side, the driver\'s side.')}[area]


def _ticket_answer(sc, rng, me):
    if not sc['cited']:
        return pick(rng, 'Not that I know of.', 'I don\'t think so. The officer just gave us the report number.', 'No, nobody got a ticket.')
    if me == 'insured':
        return pick(rng, f"I got one, for {sc['cite']}. I'm going to fight it.", f"They wrote me a ticket for {sc['cite']}, but I don't think that's fair.", 'I did get a citation. I haven\'t decided what I\'m doing about it.')
    return pick(rng, 'The other driver did. The officer told me.', f"I think the other driver got a ticket for {sc['cite']}.", 'Yes, the other driver.')


def _talk_other(sc, rng, me, other):
    if me == 'insured':
        return pick(rng, 'A little. I asked if they were okay. They said their neck hurt.', 'Just to exchange information.', 'I asked if they were all right. I didn\'t say much else.')
    return pick(rng, 'He kept saying he didn\'t see me.', 'They said sorry, they didn\'t see me.', 'Just to get their insurance. They didn\'t say much.', 'They said I came out of nowhere, which isn\'t true.')


def _witness_account(c, sc, rng):
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    road, cross = sc['road'], sc['cross']
    a, b = f"the {iv['colour'].lower()} {iv['make']}", f"the {cv['colour'].lower()} {cv['make']}"
    fav = sc['w_favours_claimant']
    k = sc['kind']
    if k == 'rear-end':
        return (f"{cap(b)} was stopped at the red light on {road}. {cap(a)} came up behind it and just didn't stop. I don't think it braked until the very last second. It hit the back of {b} pretty hard." if fav else
                f"{cap(b)} was ahead and the light changed and it stopped pretty quick. {cap(a)} was behind it and couldn't stop. I'd say both of them could have done better, honestly.")
    if k == 'left-turn':
        return (f"{cap(a)} was turning left onto {cross} and it turned right in front of {b}, which was going straight. {cap(b)} had the green. There was no way it could have stopped." if fav else
                f"{cap(a)} turned left and {b} was coming the other way. {cap(b)} was going pretty quick, I'll say that. But {a} shouldn't have turned when it did.")
    if k == 'intersection':
        ctl = 'went through the stop sign without stopping' if sc['control'] == 'stop sign' else 'went through on the red'
        return (f"{cap(a)} came down {cross} and {ctl}. {cap(b)} was on {road} and had nowhere to go. {cap(a)} hit it right in the driver's side." if fav else
                f"{cap(a)} pulled out from {cross} and {b} hit it, or it hit {b}, it was hard to tell. I think {a} {'rolled the stop sign' if sc['control'] == 'stop sign' else 'had a stale yellow at best'}.")
    return (f"They were both going {sc['ins_dir']} on {road}. {cap(a)} was in the left lane and moved over into the right lane where {b} was. I didn't see a blinker. It hit {b} on the side." if fav else
            f"They were side by side on {road}. {cap(a)} started to change lanes and they came together. I think {a} came over, but {b} was kind of hanging in its blind spot.")


def recorded_statement(c, rng, spec):
    speaker = spec.get('speaker', 'insured')
    ex, sdate, start, end, adj, p, me = _statement(c, rng, speaker)
    title = rng.choice(['RECORDED STATEMENT', 'TRANSCRIPT OF RECORDED STATEMENT', 'Recorded Telephone Statement', 'STATEMENT TRANSCRIPT'])
    role = {'insured': rng.choice(['Insured driver', 'Named insured / driver', 'Insured']),
            'claimant': rng.choice(['Claimant driver', 'Claimant / other driver', 'Third-party claimant']),
            'witness': rng.choice(['Independent witness', 'Witness', 'Non-party witness'])}[speaker]
    tr = _crng(c, 'transcriber')
    fmt = rng.choice(['%m/%d/%Y', 'long'])
    sd = long_date(sdate) if fmt == 'long' else mdy(sdate)
    return tidy(dict(title=title, ex=[{'q': q, 'a': a} for q, a in ex], role=role, spacing=rng.choice([18, 20, 20, 24, 26]), start=ampm(start), end=ampm(end),
                adjuster=adj, phone=p['phone'], speaker=speaker,
                service=f"{person_name(tr, c).split()[-1]} {tr.choice(['Transcription Services', 'Reporting & Transcription', 'Legal Transcripts LLC'])}",
                transcriptionist=f"{rng.choice('ABCDEFGHJKLMNPRSTW')}{rng.choice('ABCDEFGHJKLMNPRSTW')}",
                job=f'{rng.randrange(10000, 99999)}', loss=mdy(D(c['loss_date'])), loc=f"{c['location']['road']} at {c['location']['cross']}, {c['location']['town']}, WM",
                key={'claim_number': c['claim_number'], 'interviewee': p['name'], 'statement_date': sd, 'interviewer': adj}))


# ---------------------------------------------------------------- medical records

def _vis(c, k):
    return care(c)['clinics'][k]


def _ed_note(c, rng):
    sc, cr = scene(c), care(c)
    cl = c['claimant']
    age = (D(cr['ed']) - D(cl['dob'])).days // 365
    inj = [INJ[k] for k in c['injuries']]
    v = cr['vitals']
    hosp = c['hospital']
    nurse = person_name(rng, c) + ', RN'
    L = D(c['loss_date'])
    when = 'earlier today' if not sc['ed_next_day'] else 'yesterday'
    belt = rng.choice(['restrained', 'restrained with lap and shoulder belt'])
    pos = 'driver'
    mech = {'rear-end': f"was stopped at a red light when her vehicle was struck from behind at an estimated {sc['ins_speed']} mph",
            'left-turn': f"was traveling at approximately {sc['cl_speed']} mph when a vehicle turned left across her path, causing a frontal impact",
            'intersection': f"was traveling at approximately {sc['cl_speed']} mph when her vehicle was struck on the driver side by a vehicle entering from a side street",
            'sideswipe': f"was traveling at approximately {sc['cl_speed']} mph when another vehicle changing lanes struck the driver side of her vehicle"}[sc['kind']]
    # the case has no sex: use neutral phrasing by name
    mech = mech.replace('her vehicle', 'the patient\'s vehicle').replace('her path', 'the patient\'s path')
    cc = [i['hpi'] for i in inj]
    complaints = cc[0] if len(cc) == 1 else ', '.join(cc[:-1]) + ' and ' + cc[-1]
    hpi = (f"{cl['first']} {cl['last']} is a {age}-year-old who presents {'by EMS (' + sc['ems'] + ')' if sc['ambulance'] else 'ambulatory'} following a motor vehicle collision {when}. "
           f"Patient was the {belt} {pos} of a {car(c['claimant_vehicle'])} that {mech}. "
           f"Airbags {'deployed' if sc['airbags'] else 'did not deploy'}. {rng.choice(['Denies', 'Patient denies'])} loss of consciousness{'' if 'concussion without loss of consciousness' not in c['injuries'] else ' but reports feeling dazed for several minutes and a persistent headache'}. "
           f"{'Self-extricated and was ambulatory at the scene. ' if not sc['ambulance'] else 'Placed in cervical collar by EMS as a precaution. '}"
           f"{'Symptoms worsened overnight and patient presents the following morning. ' if sc['ed_next_day'] else ''}"
           f"Now complains of {complaints}. Pain rated {cr['pain0']}/10, {rng.choice(['aching and sharp with movement', 'constant, worse with movement', 'throbbing, worse with movement'])}. "
           f"{rng.choice(['Denies numbness, tingling or weakness in the extremities.', 'No radiating numbness or weakness.', 'Denies paresthesias.'])} "
           f"{rng.choice(['Denies chest pain or shortness of breath.', 'No abdominal pain.', 'No nausea or vomiting.'])} "
           f"No anticoagulant use.")
    ros = [('Constitutional', 'Negative for fever and chills.'), ('Eyes', 'Photophobia.' if 'concussion without loss of consciousness' in c['injuries'] else 'Negative for visual disturbance.'),
           ('Respiratory', 'Pain with deep inspiration.' if 'chest wall contusion from seat belt' in c['injuries'] else 'Negative for shortness of breath.'),
           ('Cardiovascular', 'Negative for palpitations.'), ('Gastrointestinal', 'Negative for abdominal pain, nausea, vomiting.'),
           ('Musculoskeletal', 'Positive for ' + ', '.join(i['region'] for i in inj) + ' pain.'),
           ('Neurological', 'Positive for headache, dizziness.' if 'concussion without loss of consciousness' in c['injuries'] else 'Negative for weakness, numbness, headache.'),
           ('Psychiatric', rng.choice(['Anxious about the accident.', 'Negative.']))]
    exam = [('General', rng.choice(['Alert, in mild distress due to pain.', 'Well-appearing, uncomfortable, moving cautiously.'])),
            ('HEENT', 'Normocephalic, atraumatic. PERRL. EOMI.'),
            ('Neck', next((i['exam'] for i in inj if i['region'] == 'neck'), 'Supple. No midline tenderness. Full range of motion.')),
            ('Chest', next((i['exam'] for i in inj if i['region'] == 'chest'), 'No chest wall tenderness. No seat belt sign.')),
            ('Lungs', 'Clear to auscultation bilaterally.'), ('Cardiovascular', 'Regular rate and rhythm. No murmur.'),
            ('Abdomen', 'Soft, nontender, nondistended. No seat belt sign.'),
            ('Back', next((i['exam'] for i in inj if i['region'] == 'low back'), 'No midline thoracic or lumbar tenderness.')),
            ('Extremities', ' '.join(i['exam'] for i in inj if i['region'] in ('left shoulder', 'right wrist', 'right knee')) or 'Full range of motion in all extremities. No deformity.'),
            ('Neuro', next((i['exam'] for i in inj if i['region'] == 'head'), 'Alert and oriented x3. GCS 15. Strength 5/5 and sensation intact in all extremities.')),
            ('Skin', 'Warm and dry. ' + rng.choice(['Abrasion as noted.', 'No lacerations.']))]
    studies = []
    t = add_min(cr['arrive'], rng.randrange(40, 80))
    for i in inj:
        studies.append(dict(name=i['study_ct'] if (sc['ambulance'] and i['region'] == 'neck' and rng.random() < 0.6) else i['study'], time=t,
                            find=i['result'], imp=i['imp'], reader=person_name(rng, c) + ', MD'))
        t = add_min(t, rng.randrange(5, 25))
    meds = [('Ketorolac 15 mg IM', 'once'), ('Acetaminophen 1,000 mg PO', 'once')]
    if 'concussion without loss of consciousness' not in c['injuries']:
        meds.append(('Cyclobenzaprine 5 mg PO', 'once'))
    else:
        meds.append(('Ondansetron 4 mg ODT', 'once'))
    course = [(cr['arrive'], f"Patient arrived {'via EMS' if sc['ambulance'] else 'by private vehicle'}. Triaged ESI {cr['esi']}. {'C-collar in place.' if sc['ambulance'] else ''}".strip()),
              (add_min(cr['arrive'], rng.randrange(20, 45)), f"Seen and examined by {hosp['physician']}. {meds[0][0]} ordered for pain."),
              (add_min(cr['arrive'], rng.randrange(50, 90)), 'Imaging ordered and completed as listed.' + (' C-collar cleared clinically and radiographically and removed.' if sc['ambulance'] else '')),
              (add_min(cr['discharge'], -rng.randrange(25, 50)), f"Reassessed. Pain improved to {max(2, cr['pain0'] - rng.randint(2, 4))}/10. Tolerating PO. Ambulating without difficulty."),
              (cr['discharge'], 'Discharged home in stable condition' + rng.choice([' accompanied by family.', '.', ' with friend driving.']))]
    mdm = (f"{age}-year-old {('restrained driver')} in a {MECH[sc['kind']]} motor vehicle collision. Differential included fracture, ligamentous injury"
           f"{', intracranial hemorrhage' if 'concussion without loss of consciousness' in c['injuries'] else ''}{', pneumothorax and rib fracture' if 'chest wall contusion from seat belt' in c['injuries'] else ''} and intra-abdominal injury. "
           f"Imaging reviewed by me and negative for acute fracture. Exam is consistent with {', '.join(i['short'] for i in inj)}. "
           f"{'Canadian CT Head Rule applied given dazed episode; CT negative. ' if 'concussion without loss of consciousness' in c['injuries'] else ''}"
           f"Pain controlled in the ED. Patient is appropriate for outpatient management with follow-up. Return precautions discussed and patient verbalized understanding.")
    rx = [rng.choice(['Naproxen 500 mg tablet, 1 tab PO BID with food, #20', 'Ibuprofen 600 mg tablet, 1 tab PO q6h PRN pain, #30']),
          'Cyclobenzaprine 5 mg tablet, 1 tab PO at bedtime PRN spasm, #10' if 'concussion without loss of consciousness' not in c['injuries'] else 'Acetaminophen 500 mg, 2 tabs PO q6h PRN headache, OTC',
          ]
    dx = [(i['icd'], i['dx']) for i in inj] + [('V43.52XA', 'Car driver injured in collision with other motor vehicle in traffic accident, initial encounter')]
    return dict(hpi=hpi, ros=ros, exam=exam, studies=studies, meds=meds, course=course, mdm=mdm, rx=rx, dx=dx, nurse=nurse,
                cc=rng.choice(['MVC', 'Motor vehicle collision', 'MVC - ' + inj[0]['region'] + ' pain', 'Car accident']),
                pmh=rng.choice(['No significant past medical history.', 'Seasonal allergies.', 'Hypertension, controlled.', 'Asthma, mild intermittent.', 'Hypothyroidism.']),
                psh=rng.choice(['None.', 'Appendectomy.', 'Cholecystectomy.', 'Tonsillectomy as a child.']),
                homemeds=rng.choice(['None.', 'Lisinopril 10 mg daily.', 'Levothyroxine 50 mcg daily.', 'Albuterol inhaler PRN.', 'Cetirizine 10 mg daily.']),
                allergies=rng.choice(['NKDA', 'Penicillin (rash)', 'Sulfa drugs (hives)', 'NKDA']),
                social=rng.choice(['Never smoker. Occasional alcohol. No drug use.', 'Former smoker, quit 2016. Social alcohol.', 'Nonsmoker. Denies alcohol or drug use.']),
                work=f"Works as {a_job(cl['jobs'][0]['title'])} at {cl['jobs'][0]['employer']}.",
                followup=c['clinics'][0]['name'] if rng.random() < 0.5 else 'primary care provider')


def _soap(c, rng, ci, k):
    """One daily note for therapy visit k at clinic ci."""
    v = _vis(c, ci)
    inj = [INJ[x] for x in c['injuries']]
    pain = v['pains'][k]
    first = inj[0]
    trend = 'improving' if k and pain < v['pains'][max(0, k - 3)] else rng.choice(['unchanged', 'slowly improving', 'about the same'])
    S = rng.choice([f"Patient reports {first['region']} pain {pain}/10 today, {trend} overall.",
                    f"Pt states {first['region']} is {'a little better' if trend != 'unchanged' else 'about the same'} since last visit. Pain {pain}/10.",
                    f"Reports pain {pain}/10. {rng.choice(['Slept better this week.', 'Had a flare-up after work on Tuesday.', 'Still stiff in the mornings.', 'Was able to drive for 30 min without increase in symptoms.'])}"])
    if len(inj) > 1:
        S += f" {inj[1]['region'].capitalize()} {rng.choice(['less irritable', 'still sore', 'improving'])}."
    if v['kind'] == 'chiro':
        tx = [('98941', 'CMT, spinal, 3-4 regions', '', 1), ('97140', 'Manual therapy / myofascial release', 15, 1), ('97012', 'Mechanical traction', 12, 1),
              ('97010', 'Hot/cold pack', 10, 1)]
    else:
        tx = [('97110', 'Therapeutic exercise', rng.choice([15, 23, 30]), rng.choice([1, 2])), ('97140', 'Manual therapy', rng.choice([8, 15, 15]), 1),
              ('97112', 'Neuromuscular re-education', rng.choice([8, 15]), 1), ('97530', 'Therapeutic activities', rng.choice([8, 15]), 1), ('97014', 'E-stim, unattended', 15, 1)]
        tx = rng.sample(tx, rng.randint(3, 5))
    O = rng.choice([f"{first['pt'].capitalize()} AROM {'improved' if trend != 'unchanged' else 'unchanged'} from last visit. {rng.choice(first['tests'])}. Palpation: {rng.choice(['decreased tone', 'moderate hypertonicity', 'trigger point present'])} {first['region']} musculature.",
                    f"Tolerated {', '.join(t[1].lower() for t in tx[:2])}. {first['pt'].capitalize()} ROM limited approx {rng.randrange(10, 35)}% in end range. {rng.choice(['Posture: forward head.', 'Guarded movement noted.', 'No guarding today.'])}"])
    A = rng.choice([f"Pt tolerated treatment well with {'decreased' if trend != 'unchanged' else 'no change in'} symptoms post-session. Progressing toward goals.",
                    f"Responding to care. Continues to demonstrate deficits in {first['pt']} mobility and endurance affecting {rng.choice(first['life'])}.",
                    'Good tolerance to today\'s session. Progress is consistent with expected recovery from MVC-related soft tissue injury.'])
    P = rng.choice(['Continue POC. Progress strengthening as tolerated.', 'Continue current plan of care, 2-3x/week.', 'Continue POC; add resisted exercise next visit. HEP reviewed.'])
    return dict(date=v['dates'][k], no=k + 1, S=S, O=O, A=A, P=P, tx=tx, pain=pain, mins=sum(t[2] or 0 for t in tx))


def _clinic_note(c, rng, ci, visit):
    cl = c['claimant']
    clinic = c['clinics'][ci]
    v = _vis(c, ci)
    inj = [INJ[x] for x in c['injuries']]
    sc = scene(c)
    cr = care(c)
    kind = v['kind']
    L = D(c['loss_date'])
    blocks = []

    def H(t, **kw):
        blocks.append(dict(k='h', t=t, **kw))

    def Pp(t):
        blocks.append(dict(k='p', t=t))

    def KV(rows):
        blocks.append(dict(k='kv', rows=rows))

    def T(head, rows, w=None):
        blocks.append(dict(k='tbl', head=head, rows=rows, w=w))

    mech = {'rear-end': 'was rear-ended while stopped at a light', 'left-turn': 'was struck head-on when another vehicle turned left across their path',
            'intersection': 'was broadsided on the driver side at an intersection', 'sideswipe': 'was sideswiped on the driver side by a vehicle changing lanes'}[sc['kind']]
    if kind == 'imaging':
        d = v['dates'][0]
        studies = [inj[0]] + ([inj[1]] if len(inj) > 1 and rng.random() < 0.5 else [])
        title = 'RADIOLOGY REPORT'
        for s in studies:
            H(s['mri'])
            KV([('Exam date', mdy(D(d))), ('Accession', f'{rng.randrange(10 ** 7, 10 ** 8)}'), ('Referring', c['hospital']['physician'] if rng.random() < 0.5 else person_name(rng, c) + ', DO'),
                ('Clinical history', f"MVC {mdy(L)}. Persistent {s['region']} pain. {rng.choice(['Evaluate for disc injury.', 'Rule out internal derangement.', 'Evaluate for ligamentous injury.', 'Persistent symptoms despite conservative care.'])}")])
            H('TECHNIQUE', sub=True)
            Pp(rng.choice(['Multiplanar, multisequence MR imaging was performed on a 1.5 Tesla magnet without intravenous contrast.', 'Sagittal and axial T1, T2 and STIR sequences were obtained on a 3T system without contrast.']))
            H('COMPARISON', sub=True)
            Pp(f"Radiographs from {c['hospital']['name']} dated {mdy(D(cr['ed']))}.")
            H('FINDINGS', sub=True)
            Pp(s['mri_find'])
            Pp(rng.choice(['The visualized soft tissues are unremarkable.', 'No suspicious marrow replacing lesion.', 'Surrounding musculature demonstrates normal bulk and signal.']))
            H('IMPRESSION', sub=True)
            Pp('1. ' + s['mri_imp'])
            Pp('2. ' + rng.choice(['Findings may be post-traumatic in the setting of recent MVC; clinical correlation recommended.', 'No acute fracture.', 'Correlate clinically.']))
            Pp(f"Electronically signed by {clinic['provider'] if clinic['provider'].endswith(('MD', 'DO')) else person_name(rng, c) + ', MD'} on {mdy(D(d))} {rng.randrange(12, 18)}:{rng.randrange(10, 59)}.")
        return title, blocks, d, None

    if visit == 0 or kind not in THERAPY and visit == 0:
        d = v['dates'][0]
        if kind in THERAPY:
            title = rng.choice(['INITIAL EVALUATION', 'Initial Evaluation and Plan of Care', 'NEW PATIENT EVALUATION']) if kind != 'chiro' else rng.choice(['CHIROPRACTIC INITIAL EXAMINATION', 'New Patient Examination'])
        else:
            title = rng.choice(['NEW PATIENT VISIT', 'Office Visit Note', 'Initial Consultation']) if kind != 'uc' else rng.choice(['URGENT CARE VISIT', 'Provider Note'])
        KV([('Date of service', mdy(D(d))), ('Visit type', 'Initial'), ('Date of injury', mdy(L)), ('Referred by', rng.choice([c['hospital']['physician'], 'Self', 'Attorney referral' if c['attorney'] else 'Self'])),
            ('Provider', clinic['provider']), ('Payer', rng.choice(['Auto - third party liability', 'Health insurance', 'Med-Pay / PIP', 'Letter of protection' if c['attorney'] else 'Health insurance']))])
        H('SUBJECTIVE' if kind in THERAPY else 'HISTORY OF PRESENT ILLNESS')
        Pp(f"{cl['first']} {cl['last']} presents {(D(d) - L).days} days after a motor vehicle collision on {mdy(L)}. Patient was the restrained driver and {mech} on {sc['road']} in {sc['town']}. "
           f"{'Transported by ambulance to' if sc['ambulance'] else 'Evaluated at'} {c['hospital']['name']} {'that day' if not sc['ed_next_day'] else 'the following day'}, where X-rays were negative and patient was discharged with medication.")
        Pp(f"Current complaints: {'; '.join(i['hpi'] for i in inj)}. Pain {v['pains'][0]}/10 at worst {min(10, v['pains'][0] + 2)}/10. "
           f"Aggravated by {rng.choice(inj[0]['life'])} and {rng.choice(['prolonged sitting', 'driving', 'lifting', 'looking down'])}. Eased by rest, heat and medication. "
           f"{rng.choice(['Sleep disturbed 2-3 times nightly.', 'Wakes with stiffness each morning.', 'Difficulty finding a comfortable position to sleep.'])}")
        Pp(f"Work: {cl['jobs'][0]['title']} at {cl['jobs'][0]['employer']}. Currently off work since the accident. "
           f"Prior history: {rng.choice(['denies prior injury to the affected areas', 'no prior neck or back complaints', 'remote low back strain 10 years ago, fully resolved'])}.")
        if kind in THERAPY:
            KV([('Neck Disability Index' if inj[0]['region'] == 'neck' else 'Oswestry Disability Index' if inj[0]['region'] == 'low back' else 'QuickDASH' if inj[0]['region'] in ('left shoulder', 'right wrist') else 'LEFS' if inj[0]['region'] == 'right knee' else 'Headache Disability Index',
                 f"{rng.randrange(28, 56)}% ({rng.choice(['moderate', 'moderate', 'severe'])} disability)"), ('Patient goals', rng.choice(['Return to work without pain', 'Sleep through the night', 'Drive without neck pain', 'Get back to the gym']))])
        H('OBJECTIVE' if kind in THERAPY else 'PHYSICAL EXAMINATION')
        if kind not in THERAPY:
            Pp(f"Vitals: BP {rng.randrange(118, 142)}/{rng.randrange(72, 90)}, HR {rng.randrange(64, 92)}, Wt {rng.randrange(128, 232)} lb. General: well-developed, in no acute distress but moves guardedly.")
        for i in inj:
            Pp(f"{i['region'].capitalize()}: {i['exam']}")
        rows = []
        for i in inj:
            for name, normal in i['rom']:
                pct = rng.uniform(0.45, 0.8)
                rows.append([name, f'{normal}', f'{round(normal * pct / 5) * 5}', rng.choice(['Pain at end range', 'Pain, guarding', 'Stiffness', 'Pulling'])])
        T(['Motion', 'Normal (deg)', 'Measured (deg)', 'Comment'], rows)
        mmt = []
        for i in inj[:2]:
            for m in {'neck': ['Deep neck flexors', 'Upper trapezius'], 'low back': ['Hip extension', 'Abdominals'], 'left shoulder': ['L shoulder flexion', 'L shoulder ER'],
                      'head': ['Grip (R/L)'], 'right wrist': ['R grip', 'R wrist extension'], 'chest': ['Trunk rotation'], 'right knee': ['R quadriceps', 'R hamstrings']}[i['region']]:
                mmt.append([m, rng.choice(['4-/5', '4/5', '3+/5', '4/5']), rng.choice(['pain-limited', 'guarded', ''])])
        T(['Manual muscle test', 'Grade', 'Note'], mmt)
        H('Special tests', sub=True)
        for i in inj:
            for tst in i['tests']:
                blocks.append(dict(k='li', t=tst))
        H('ASSESSMENT')
        T(['ICD-10', 'Diagnosis'], [[i['icd'], i['dx'] + ', initial encounter'] for i in inj] + [['V43.52XD' if rng.random() < 0.5 else 'V43.52XA', 'Car driver injured in collision with other motor vehicle in traffic accident']])
        Pp(rng.choice([f"Patient presents with signs and symptoms consistent with {', '.join(i['short'] for i in inj)} sustained in the MVC of {mdy(L)}. Based on the history, the mechanism of injury and the absence of prior complaints, it is my opinion within a reasonable degree of medical probability that these injuries were caused by that collision.",
                       f"Findings are consistent with post-traumatic {', '.join(i['short'] for i in inj)}. Mechanism of injury is consistent with the reported {MECH[sc['kind']]} collision. Prognosis is {rng.choice(['good', 'fair to good', 'good with compliance'])}."]))
        H('PLAN')
        if kind in THERAPY:
            weeks = rng.choice([6, 8, 8, 10, 12])
            Pp(f"Frequency: {rng.choice(['2', '3', '2-3'])}x/week for {weeks} weeks. Treatment to include {rng.choice(['therapeutic exercise, manual therapy, neuromuscular re-education and modalities as indicated', 'spinal manipulation, soft tissue mobilization, mechanical traction and home exercise'])}.")
            gl = [f"STG (3 wks): decrease pain to {max(2, v['pains'][0] - 3)}/10 with daily activities.", f"STG (3 wks): independent with home exercise program.",
                  f"LTG ({weeks} wks): restore {inj[0]['pt']} ROM to within functional limits.", f"LTG ({weeks} wks): return to full duty as {a_job(cl['jobs'][0]['title'])} without restriction."]
            for g in gl:
                blocks.append(dict(k='li', t=g))
            T(['CPT', 'Description', 'Units'], [['97161' if kind != 'chiro' else '99203', 'Evaluation, ' + rng.choice(['low', 'moderate']) + ' complexity', '1'], ['97110', 'Therapeutic exercise', str(rng.randint(1, 2))], ['97140', 'Manual therapy techniques', '1']])
        else:
            for t in [rng.choice(['Naproxen 500 mg BID with food x 14 days.', 'Meloxicam 15 mg daily x 14 days.', 'Continue OTC ibuprofen as needed.']),
                      rng.choice(['Referral to physical therapy 2-3x/week.', 'Referral to chiropractic care.', 'Physical therapy referral placed.']),
                      f"Work status: off work through {mdy(wk(D(d) + timedelta(days=rng.randrange(10, 28))))}, then re-evaluate.",
                      rng.choice(['MRI if no improvement in 4-6 weeks.', 'Ice/heat alternating, gentle ROM.', 'Return precautions reviewed.']),
                      f"Follow up in {rng.choice(['2', '3', '4'])} weeks."]:
                blocks.append(dict(k='li', t=t))
        Pp(f"Electronically signed by {clinic['provider']} on {mdy(D(d))}.")
        return title, blocks, d, None

    if kind in THERAPY:
        m = v['chunk']
        n = len(v['dates'])
        chunks = [list(range(s, min(n, s + m))) for s in range(1, n, m)] or [[0]]
        idx = chunks[min(visit, len(chunks)) - 1]
        of_n = rng.random() < 0.5
        title = rng.choice(['DAILY NOTES', 'Daily Treatment Notes', 'Progress Notes', 'TREATMENT NOTES'])
        for j in idx:
            s = _soap(c, rng, ci, j)
            blocks.append(dict(k='visit', t=f"{mdy(D(s['date']))} - Visit {s['no']}" + (f" of {n}" if of_n else ''), sub2=f"Time in {rng.randrange(7, 17):02d}:{rng.choice(['00', '15', '30', '45'])}  Total {s['mins'] or rng.randrange(25, 45)} min"))
            blocks.append(dict(k='soap', S=s['S'], O=s['O'], A=s['A'], P=s['P'], tx=[[t[0], t[1], str(t[2] or ''), str(t[3])] for t in s['tx']], sig=clinic['provider']))
        if idx[-1] == n - 1:
            H('DISCHARGE SUMMARY')
            Pp(f"Patient attended {n} visits from {mdy(D(v['dates'][0]))} to {mdy(D(v['dates'][-1]))}. Pain reduced from {v['pains'][0]}/10 to {v['pains'][-1]}/10. "
               + rng.choice(['Goals met. Discharged to independent home exercise program.', 'Most goals met; residual end-range stiffness. Discharged to HEP with instructions to return if symptoms worsen.', 'Plateaued with conservative care. Recommend follow-up with physician for residual symptoms.']))
        return title, blocks, v['dates'][idx[0]], None

    # physician follow-up
    k = min(visit, len(v['dates']) - 1)
    d = v['dates'][k]
    pain = v['pains'][k]
    title = rng.choice(['FOLLOW-UP VISIT', 'Office Visit - Established Patient', 'Progress Note'])
    KV([('Date of service', mdy(D(d))), ('Visit type', 'Follow-up'), ('Date of injury', mdy(L)), ('Provider', clinic['provider'])])
    H('SUBJECTIVE')
    Pp(f"Returns for follow-up of injuries from MVC on {mdy(L)}. Reports pain {pain}/10, {'improved' if pain < v['pains'][0] else 'unchanged'} from initial visit of {mdy(D(v['dates'][0]))}. "
       f"{rng.choice(['Attending therapy and finds it helpful.', 'Has been doing home exercises.', 'Medication helps somewhat; causes mild stomach upset.'])} "
       f"{rng.choice(['Still unable to tolerate a full work day.', 'Trialed light duty for two days with increased symptoms.', 'Sleeping better.'])}")
    H('OBJECTIVE')
    for i in inj:
        Pp(f"{i['region'].capitalize()}: {'Improved tenderness; ' if pain < v['pains'][0] else ''}{i['exam'].split('.')[0]}.")
    H('ASSESSMENT / PLAN')
    T(['ICD-10', 'Diagnosis'], [[i['icd'].replace('A', 'D', 1) if i['icd'].endswith('A') else i['icd'], i['dx'] + ', subsequent encounter'] for i in inj])
    for t in [rng.choice(['Continue physical therapy.', 'Continue chiropractic care, taper frequency.', 'Continue home exercise program.']),
              f"Work status: {rng.choice(['off work until next visit', 'may return to modified duty with no lifting over 15 lb', 'released to full duty'])}.",
              rng.choice(['MRI ordered given persistent symptoms.', 'Refill naproxen.', 'Trigger point injection offered; patient declined.']),
              f"Return in {rng.choice(['2', '3', '4'])} weeks."]:
        blocks.append(dict(k='li', t=t))
    Pp(f"Electronically signed by {clinic['provider']} on {mdy(D(d))}.")
    return title, blocks, d, None


def medical_records(c, rng, spec):
    prov = spec.get('provider', 0)
    visit = spec.get('visit', 0)
    cl = c['claimant']
    cr = care(c)
    tl_print = None
    blocks = []
    dc = None
    if prov == 0:
        f = c['hospital']
        n = _ed_note(c, rng)
        title = rng.choice(['ED Provider Note', 'EMERGENCY DEPARTMENT RECORD', 'Emergency Physician Documentation', 'ED Visit Summary'])
        d = cr['ed']
        mrn = cr['ed_mrn']
        v = cr['vitals']
        blocks.append(dict(k='kv', rows=[('Arrival', f"{mdy(D(d))} {cr['arrive']}"), ('Mode of arrival', 'EMS' if scene(c)['ambulance'] else 'Walk-in'),
                                         ('Attending', f['physician']), ('Triage nurse', n['nurse']), ('Acuity', f"ESI {cr['esi']}"), ('CSN', cr['csn']),
                                         ('Discharge', f"{mdy(D(d))} {cr['discharge']}"), ('PCP', rng.choice(['None on file', person_name(rng, c) + ', MD']))]))
        blocks.append(dict(k='h', t='TRIAGE VITALS'))
        blocks.append(dict(k='tbl', head=['Time', 'BP', 'Pulse', 'Resp', 'Temp', 'SpO2', 'Pain'],
                           rows=[[cr['arrive'], v['bp'], str(v['hr']), str(v['rr']), f"{v['t']} °F", f"{v['spo2']}%", f"{cr['pain0']}/10"],
                                 [add_min(cr['discharge'], -30), f"{int(v['bp'].split('/')[0]) - rng.randrange(4, 14)}/{int(v['bp'].split('/')[1]) - rng.randrange(0, 8)}", str(v['hr'] - rng.randrange(4, 14)), '16', f"{v['t']} °F", f"{v['spo2']}%", f"{max(2, cr['pain0'] - 3)}/10"]]))
        blocks.append(dict(k='h', t='CHIEF COMPLAINT'))
        blocks.append(dict(k='p', t=n['cc']))
        blocks.append(dict(k='h', t='HISTORY OF PRESENT ILLNESS'))
        blocks.append(dict(k='p', t=n['hpi']))
        blocks.append(dict(k='h', t='PAST HISTORY'))
        blocks.append(dict(k='kv', rows=[('Medical', n['pmh']), ('Surgical', n['psh']), ('Medications', n['homemeds']), ('Allergies', n['allergies']), ('Social', n['social'] + ' ' + n['work'])]))
        blocks.append(dict(k='h', t='REVIEW OF SYSTEMS'))
        blocks.append(dict(k='kv', rows=n['ros']))
        blocks.append(dict(k='p', t='All other systems reviewed and negative.'))
        blocks.append(dict(k='h', t='PHYSICAL EXAM'))
        blocks.append(dict(k='kv', rows=n['exam']))
        blocks.append(dict(k='h', t='RESULTS'))
        for s in n['studies']:
            blocks.append(dict(k='h', t=f"{s['name']}  ({mdy(D(d))} {s['time']})", sub=True))
            blocks.append(dict(k='p', t='Findings: ' + s['find']))
            blocks.append(dict(k='p', t='Impression: ' + s['imp'] + f"  Read by {s['reader']}."))
        blocks.append(dict(k='h', t='ED COURSE'))
        blocks.append(dict(k='tbl', head=['Time', 'Event'], rows=[[t, e] for t, e in n['course']], w=[60, None]))
        blocks.append(dict(k='h', t='MEDICATIONS ADMINISTERED'))
        blocks.append(dict(k='tbl', head=['Medication', 'Route / dose', 'Given'], rows=[[m.split(' ', 1)[0], m.split(' ', 1)[1], add_min(cr['arrive'], 30 + 15 * j)] for j, (m, _) in enumerate(n['meds'])]))
        if rng.random() < 0.55:
            blocks.append(dict(k='h', t='ORDERS'))
            orders = [[add_min(cr['arrive'], 18 + 4 * j), o, f['physician'], 'Completed'] for j, o in enumerate(
                [s_['name'] for s_ in n['studies']] + [m for m, _ in n['meds']] + rng.sample(['Ice pack to affected area', 'Ambulate with assistance', 'Discharge when criteria met', 'Pain reassessment q1h', 'C-spine precautions' if scene(c)['ambulance'] else 'Fall precautions'], 3))]
            blocks.append(dict(k='tbl', head=['Time', 'Order', 'Ordered by', 'Status'], rows=orders, w=[60, None, 170, 80]))
        if rng.random() < 0.6:
            blocks.append(dict(k='h', t='NURSING NOTES'))
            t0, notes = cr['arrive'], []
            for txt in [f"Pt received to room {rng.randrange(1, 32)} {'via EMS stretcher with C-collar' if scene(c)['ambulance'] else 'ambulatory with steady gait'}. Reports MVC as restrained driver. Pain {cr['pain0']}/10. Call light within reach.",
                        f"Triage assessment complete. Skin warm/dry. Pt alert and oriented x4. {rng.choice(['Family at bedside.', 'Pt tearful, reassurance provided.', 'Pt resting with eyes closed.'])}",
                        f"Medicated per MAR. Ice applied to {INJ[c['injuries'][0]]['region']}. Will reassess.",
                        'Pt transported to radiology via stretcher. Returned without incident.',
                        f"Pain reassessed: {max(2, cr['pain0'] - rng.randint(2, 4))}/10. Pt reports relief with medication. {rng.choice(['Tolerating PO fluids.', 'Requests water; approved.', 'Ambulated to restroom independently.'])}",
                        f"Discharge instructions reviewed with pt{rng.choice(['', ' and family'])} using teach-back. Prescriptions sent to pharmacy. Pt verbalized understanding. Discharged ambulatory."]:
                notes.append([t0, txt, n['nurse'] if len(notes) % 2 == 0 else person_name(rng, c) + ', RN'])
                t0 = add_min(t0, rng.randrange(25, 55))
            notes[-1][0] = cr['discharge']
            blocks.append(dict(k='tbl', head=['Time', 'Note', 'Author'], rows=notes, w=[50, None, 150]))
        blocks.append(dict(k='h', t='MEDICAL DECISION MAKING'))
        blocks.append(dict(k='p', t=n['mdm']))
        blocks.append(dict(k='h', t='CLINICAL IMPRESSION'))
        blocks.append(dict(k='tbl', head=['ICD-10', 'Diagnosis'], rows=[list(x) for x in n['dx']], w=[80, None]))
        blocks.append(dict(k='h', t='DISPOSITION'))
        blocks.append(dict(k='p', t=f"Discharged to home at {cr['discharge']}. Condition: stable. Follow up with {n['followup']} in {rng.choice(['3-5 days', '1 week', '2-3 days'])}. "
                                    f"{'Work note provided: off work 3 days.' if rng.random() < 0.6 else ''}"))
        blocks.append(dict(k='h', t='PRESCRIPTIONS'))
        for x in n['rx']:
            blocks.append(dict(k='li', t=x))
        blocks.append(dict(k='p', t=f"Electronically signed by {f['physician']} on {mdy(D(d))} at {add_min(cr['discharge'], rng.randrange(10, 140))}."))
        with_dc = rng.random() < 0.6
        if 'discharge' in spec:  # the packet builder can force the discharge-instructions handout on (or off)
            with_dc = bool(spec['discharge'])
        if with_dc:
            dc = _discharge(c, rng, n)
        facility = f['name']
    else:
        ci = prov - 1
        f = c['clinics'][ci]
        title, blocks, d, _ = _clinic_note(c, rng, ci, visit)
        mrn = _vis(c, ci)['mrn']
        facility = f['name']
    for b in blocks:
        b.setdefault('sub', False)
        b.setdefault('w', None)
    printed_on = wk(max(D(cr['last']), D(d)) + timedelta(days=rng.randrange(5, 60)))
    printer = person_name(rng, c)
    sd = mdy(D(d))
    return tidy(dict(title=title, blocks=blocks, dc=dc, mrn=mrn, facility=facility, fac=f, date=sd, printed=f"{mdy(printed_on)} {rng.randrange(8, 17)}:{rng.randrange(10, 59)}",
                printer=printer, dob=mdy(D(cl['dob'])), sex='', age=(D(d) - D(cl['dob'])).days // 365, ed=prov == 0,
                key={'patient_name': f"{cl['last'].upper()}, {cl['first'].upper()} {cl['middle']}", 'dob': mdy(D(cl['dob'])), 'facility': facility, 'service_date': sd}))


def _discharge(c, rng, n):
    inj = [INJ[k] for k in c['injuries']]
    items = []
    for i in inj:
        items.append((i['short'].capitalize(),
                      {'neck': 'A neck strain is a stretch injury to the muscles of the neck. It often feels worse the day after the accident. Use ice for 20 minutes at a time for the first 2 days, then heat. Gentle range of motion is better than complete rest.',
                       'low back': 'A back strain is an injury to the muscles of the lower back. Keep moving gently; bed rest slows recovery. Use ice or heat for 20 minutes at a time. Avoid heavy lifting for 1-2 weeks.',
                       'head': 'A concussion is a mild brain injury. Rest your brain: limit screens, reading and bright light for the next 2 days. Do not drive while you have symptoms. Someone should stay with you for the first 24 hours.',
                       'chest': 'A chest wall contusion is a bruise to the chest muscles and ribs. It can hurt to breathe deeply, but take 10 deep breaths every hour while awake to keep your lungs clear.',
                       'left shoulder': 'A shoulder contusion is a bruise to the muscles and tissues of the shoulder. Ice for 20 minutes several times a day. Use a sling only if needed for comfort.',
                       'right wrist': 'A wrist sprain is a stretch or tear of the ligaments of the wrist. Wear the splint as instructed. Keep the wrist raised above your heart when possible.',
                       'right knee': 'A knee contusion is a bruise to the knee. Ice and elevate. Use crutches if needed until you can walk without a limp.'}[i['region']]))
    return dict(lines=items, rx=n['rx'], followup=n['followup'], relaxer=any('Cyclobenzaprine' in x for x in n['rx']),
                warn=rng.sample(['Severe or worsening headache', 'Repeated vomiting', 'Numbness, tingling or weakness in the arms or legs', 'Loss of bladder or bowel control',
                                 'Trouble breathing or chest pain', 'Confusion or unusual sleepiness', 'Pain that is not controlled by your medicine', 'Fever over 101 °F'], 6),
                lang=rng.choice(['English', 'English']), nurse=n['nurse'])


# ---------------------------------------------------------------- repair estimate

AREAS = {
    'front': ['FRONT BUMPER', 'GRILLE', 'HOOD', 'HEADLAMPS', 'RADIATOR SUPPORT', 'COOLING', 'LT FENDER', 'RT FENDER'],
    'rear': ['REAR BUMPER', 'LIFT GATE', 'TAIL LAMPS', 'REAR BODY & FLOOR', 'LT QUARTER PANEL'],
    'right side': ['RT FENDER', 'RT FRONT DOOR', 'RT REAR DOOR', 'FRONT BUMPER', 'RT FRONT SUSPENSION'],
    'left side': ['LT FENDER', 'LT FRONT DOOR', 'LT REAR DOOR', 'LT QUARTER PANEL', 'LT ROCKER/PILLARS', 'REAR BUMPER'],
}
PARTS = {  # (op, description, price range, labour range, paint range, part?)
    'FRONT BUMPER': [('Repl', 'Bumper cover w/o park sensors', (310, 690), (1.8, 3.0), (2.8, 3.6)), ('Repl', 'Reinforcement bar', (180, 420), (0.8, 1.5), None),
                     ('Repl', 'Energy absorber', (60, 160), (0.2, 0.4), None), ('Repl', 'Lower grille', (70, 210), (0.3, 0.5), None),
                     ('R&I', 'License bracket', None, (0.2, 0.3), None), ('Repl', 'LT fog lamp assy', (90, 260), (0.3, 0.5), None),
                     ('Repl', 'Bumper cover upper retainer', (40, 95), (0.3, 0.6), None), ('Add', 'Add for Clear Coat', None, None, (1.0, 1.4))],
    'GRILLE': [('Repl', 'Grille assy w/ chrome surround', (220, 560), (0.5, 0.9), None), ('Repl', 'Emblem, front', (45, 120), (0.2, 0.2), None)],
    'HOOD': [('Repl', 'Hood panel, aluminum', (480, 1150), (1.6, 2.4), (2.9, 3.6)), ('Repl', 'Hood hinge LT', (40, 120), (0.4, 0.6), (0.3, 0.5)),
             ('Repl', 'Hood hinge RT', (40, 120), (0.4, 0.6), (0.3, 0.5)), ('R&I', 'Hood insulator', None, (0.2, 0.3), None),
             ('Repl', 'Hood latch', (35, 90), (0.3, 0.4), None), ('Add', 'Under side', None, None, (1.0, 1.4))],
    'HEADLAMPS': [('Repl', 'LT Headlamp assy LED', (380, 1180), (0.4, 0.6), None), ('Repl', 'RT Headlamp assy LED', (380, 1180), (0.4, 0.6), None),
                  ('Rpr', 'Aim headlamps', None, (0.5, 0.6), None)],
    'RADIATOR SUPPORT': [('Repl', 'Radiator support upper tie bar', (140, 360), (2.5, 4.5), (1.2, 1.8)), ('Repl', 'Lock support', (65, 140), (0.3, 0.6), None),
                         ('Repl', 'Air deflector lower', (30, 85), (0.2, 0.4), None)],
    'COOLING': [('Repl', 'A/C condenser', (210, 480), (0.9, 1.6), None), ('Repl', 'Radiator assy', (240, 520), (1.1, 1.8), None),
                ('Rpr', 'Recover/recharge A/C refrigerant', (60, 150), (1.0, 1.3), None), ('Rpr', 'Coolant, add/drain & fill', (25, 60), (0.4, 0.6), None)],
    'LT FENDER': [('Repl', 'LT Fender', (190, 480), (2.0, 2.8), (2.2, 2.8)), ('Repl', 'LT Fender liner', (45, 120), (0.3, 0.5), None), ('Blnd', 'LT Front door', None, None, (1.0, 1.4))],
    'RT FENDER': [('Repl', 'RT Fender', (190, 480), (2.0, 2.8), (2.2, 2.8)), ('Repl', 'RT Fender liner', (45, 120), (0.3, 0.5), None), ('Blnd', 'RT Front door', None, None, (1.0, 1.4))],
    'RT FRONT DOOR': [('Rpr', 'RT Front door shell', None, (2.5, 5.0), (2.4, 3.0)), ('R&I', 'RT Front door trim panel', None, (0.4, 0.6), None),
                      ('R&I', 'RT Mirror assy', None, (0.3, 0.4), None), ('Repl', 'RT Front belt molding', (55, 140), (0.3, 0.5), None),
                      ('R&I', 'RT Front door handle', None, (0.3, 0.4), None)],
    'RT REAR DOOR': [('Blnd', 'RT Rear door', None, None, (1.1, 1.5)), ('R&I', 'RT Rear door handle', None, (0.3, 0.4), None)],
    'LT FRONT DOOR': [('Repl', 'LT Front door shell', (520, 1100), (2.6, 3.6), (2.6, 3.2)), ('R&I', 'LT Front door trim panel', None, (0.4, 0.6), None),
                      ('Repl', 'LT Mirror assy, power heated', (180, 520), (0.3, 0.5), (0.5, 0.6)), ('Repl', 'LT Front belt molding', (55, 140), (0.3, 0.5), None),
                      ('R&I', 'LT Front glass', None, (0.6, 0.9), None), ('Repl', 'LT Front door weatherstrip', (60, 160), (0.3, 0.5), None)],
    'LT REAR DOOR': [('Rpr', 'LT Rear door shell', None, (2.0, 4.0), (2.3, 2.9)), ('R&I', 'LT Rear door handle', None, (0.3, 0.4), None),
                     ('Repl', 'LT Rear belt molding', (45, 120), (0.3, 0.5), None)],
    'LT QUARTER PANEL': [('Rpr', 'LT Quarter panel', None, (2.5, 5.5), (2.6, 3.3)), ('R&I', 'LT Quarter glass molding', None, (0.3, 0.5), None), ('Repl', 'LT Quarter splash shield', (40, 110), (0.3, 0.4), None)],
    'LT ROCKER/PILLARS': [('Rpr', 'LT Rocker panel', None, (1.5, 3.0), (1.6, 2.2)), ('Repl', 'LT Rocker molding', (90, 240), (0.4, 0.6), (0.8, 1.0))],
    'REAR BUMPER': [('Repl', 'Rear bumper cover', (290, 640), (1.6, 2.6), (2.7, 3.4)), ('Repl', 'Rear reinforcement', (160, 380), (0.7, 1.2), None),
                    ('Repl', 'Rear energy absorber', (55, 140), (0.2, 0.4), None), ('R&I', 'Rear park assist sensor (4)', None, (0.6, 1.0), None),
                    ('Repl', 'Rear bumper step pad', (70, 180), (0.3, 0.5), None), ('Add', 'Add for Clear Coat', None, None, (1.0, 1.3))],
    'LIFT GATE': [('Rpr', 'Lift gate / trunk lid outer panel', None, (2.0, 4.0), (2.4, 3.0)), ('R&I', 'Lift gate trim panel', None, (0.4, 0.6), None),
                  ('R&I', 'License lamp', None, (0.2, 0.3), None), ('Repl', 'Emblem, rear', (35, 95), (0.2, 0.2), None)],
    'TAIL LAMPS': [('Repl', 'LT Tail lamp assy', (160, 520), (0.3, 0.5), None), ('Repl', 'RT Tail lamp assy', (160, 520), (0.3, 0.5), None)],
    'REAR BODY & FLOOR': [('Rpr', 'Rear body panel', None, (2.0, 4.5), (1.5, 2.2)), ('Repl', 'Rear floor pan extension', (70, 190), (1.2, 2.0), (0.6, 0.9)),
                          ('Rpr', 'Spare tire well', None, (1.0, 2.0), (0.8, 1.0))],
    'RT FRONT SUSPENSION': [('Repl', 'RT Lower control arm', (140, 380), (1.0, 1.5), None), ('Repl', 'RT Outer tie rod end', (40, 110), (0.6, 0.9), None),
                            ('Repl', 'RT Wheel, alloy 18x7.5', (290, 640), (0.3, 0.3), None)],
}
PARTS.update({
    'RESTRAINT SYSTEMS': [('Repl', 'Driver air bag module', (520, 1180), (0.6, 0.9), None), ('Repl', 'Passenger air bag module', (610, 1320), (0.8, 1.2), None),
                          ('Repl', 'LT Front seat belt retractor w/ pretensioner', (210, 480), (0.8, 1.2), None), ('Repl', 'Air bag control module', (240, 620), (0.6, 0.9), None),
                          ('Rpr', 'Clear SRS codes and verify', None, (0.5, 0.8), None)],
    'WINDSHIELD': [('Repl', 'Windshield glass w/ camera bracket', (480, 1250), (1.8, 2.4), None), ('Repl', 'Urethane kit', (32, 60), None, None),
                   ('R&I', 'Cowl panel', None, (0.5, 0.8), None), ('R&I', 'Wiper arms (2)', None, (0.2, 0.3), None)],
    'INSTRUMENT PANEL': [('Repl', 'Instrument panel upper cover', (380, 920), (3.5, 5.0), None), ('R&I', 'Instrument cluster', None, (0.6, 0.9), None),
                         ('R&I', 'Glove box assy', None, (0.3, 0.4), None)],
    'FRONT SUSPENSION': [('Repl', 'LT Lower control arm', (140, 380), (1.0, 1.5), None), ('Repl', 'LT Strut assy', (160, 420), (1.2, 1.6), None),
                         ('Repl', 'LT Outer tie rod end', (40, 110), (0.6, 0.9), None), ('Repl', 'LT Wheel, alloy', (290, 640), (0.3, 0.3), None)],
    'REAR SUSPENSION': [('Repl', 'Rear lower control arm RT', (110, 290), (0.9, 1.3), None), ('Repl', 'Rear shock absorber RT', (80, 210), (0.7, 1.0), None)],
    'EXHAUST': [('Repl', 'Muffler & tail pipe assy', (260, 620), (0.8, 1.2), None), ('Repl', 'Exhaust hanger', (18, 45), (0.2, 0.3), None)],
    'INTERIOR TRIM': [('R&I', 'LT Front seat', None, (0.8, 1.0), None), ('Repl', 'LT B-pillar trim upper', (45, 130), (0.3, 0.5), None),
                      ('R&I', 'Headliner', None, (1.5, 2.4), None), ('Repl', 'LT Front door trim panel', (180, 460), (0.8, 1.0), None)],
    'ROOF': [('Rpr', 'Roof rail LT', None, (1.5, 3.0), (1.6, 2.2)), ('R&I', 'Roof molding LT', None, (0.4, 0.6), None)],
})
HEAVY = {'front': ['RESTRAINT SYSTEMS', 'WINDSHIELD', 'INSTRUMENT PANEL', 'FRONT SUSPENSION'], 'rear': ['REAR SUSPENSION', 'EXHAUST', 'RESTRAINT SYSTEMS'],
         'right side': ['FRONT SUSPENSION', 'INTERIOR TRIM', 'WINDSHIELD'], 'left side': ['INTERIOR TRIM', 'ROOF', 'RESTRAINT SYSTEMS']}
SMALL = [('Repl', 'Clips & retainers (pkg)', (9, 38), None, None), ('Repl', 'Push pin retainer (10)', (6, 24), None, None),
         ('Add', 'Add for Edging', None, None, (0.4, 0.7)), ('Add', 'Add for Underside', None, None, (0.5, 1.0)), ('Add', 'Flex additive', (12, 28), None, None),
         ('R&I', 'Splash shield', None, (0.3, 0.5), None), ('Repl', 'Nameplate', (25, 85), (0.2, 0.3), None), ('R&I', 'Wheel opening molding', None, (0.3, 0.4), None),
         ('Repl', 'Connector repair kit', (30, 90), (0.5, 0.8), None), ('Repl', 'Seal / weatherstrip', (35, 110), (0.3, 0.5), None),
         ('Repl', 'Label, caution', (8, 22), (0.1, 0.2), None), ('Repl', 'Mounting bolt kit', (14, 40), None, None), ('R&I', 'Inner liner fasteners', None, (0.2, 0.3), None),
         ('Add', 'Tint color', None, None, (0.5, 0.5)), ('Add', 'Three stage add', None, None, (0.6, 1.0))]
SUBLET = [('Subl', 'ADAS camera / radar calibration (sublet)', (180, 420)), ('Subl', 'Towing (sublet)', (95, 260)), ('Subl', 'Four wheel alignment (sublet)', (110, 180)),
          ('Subl', 'Storage, 3 days (sublet)', (90, 210)), ('Subl', 'Glass labor kit (sublet)', (45, 120))]
MISC = [('Rpr', 'Pre-repair scan', 'M', (0.5, 1.0)), ('Rpr', 'Post-repair scan', 'M', (0.5, 1.0)), ('Rpr', 'Cover car for overspray', '', (0.2, 0.4)),
        ('Rpr', 'Hazardous waste disposal', '', None), ('Rpr', 'Clean for delivery', '', (0.5, 0.8)), ('Rpr', 'Corrosion protection', '', (0.4, 0.6)),
        ('Rpr', 'Color sand & buff', '', (0.6, 1.0)), ('Rpr', 'Feather, prime & block', '', (0.6, 1.0)), ('Rpr', 'Four wheel alignment', 'M', (1.0, 1.0)),
        ('Rpr', 'Set-up and measure', 'F', (1.0, 1.5))]
SUPP_EXTRA = {'front': [('Repl', 'Radiator support side member LT', (90, 240), (1.8, 2.8), (0.8, 1.2)), ('Repl', 'Headlamp mounting bracket', (30, 80), (0.3, 0.5), None),
                        ('Repl', 'Front impact sensor', (90, 210), (0.4, 0.6), None), ('Repl', 'Grille shutter assy', (180, 420), (0.6, 0.9), None),
                        ('Repl', 'Washer reservoir', (60, 150), (0.5, 0.8), None), ('Rpr', 'Frame rail LT front', None, (2.0, 4.0), (0.6, 0.9))],
              'rear': [('Repl', 'Rear body panel inner', (110, 290), (1.5, 2.5), (0.8, 1.1)), ('Repl', 'Rear bumper bracket LT', (25, 70), (0.3, 0.4), None),
                       ('Repl', 'Exhaust tail pipe', (90, 210), (0.6, 0.8), None), ('Rpr', 'Rear frame rail RT', None, (1.5, 3.0), (0.6, 0.8)),
                       ('Repl', 'Blind spot radar sensor', (240, 560), (0.4, 0.6), None)],
              'right side': [('Repl', 'RT Front door outer panel', (240, 520), (2.0, 3.0), (2.2, 2.6)), ('Repl', 'RT Inner tie rod', (45, 120), (0.7, 1.0), None),
                             ('Repl', 'RT Wheel speed sensor', (45, 120), (0.4, 0.6), None), ('Rpr', 'RT Hinge pillar', None, (1.0, 2.0), (0.6, 0.8))],
              'left side': [('Repl', 'LT Side curtain air bag', (420, 980), (1.6, 2.4), None), ('Repl', 'LT Front seat belt pretensioner', (210, 480), (0.8, 1.2), None),
                            ('Rpr', 'LT B-pillar', None, (2.0, 3.5), (0.8, 1.1)), ('Repl', 'LT Side impact sensor', (90, 210), (0.4, 0.6), None),
                            ('Repl', 'LT Rocker panel', (180, 420), (3.0, 4.5), (1.4, 1.8))]}


def _pn(rng, make):
    L = 'ABCDEFGHJKLMNPRSTUVWXYZ'
    if make in ('Toyota', 'Lexus'):
        return f'{rng.randrange(52000, 89999)}-{rng.choice(["0R", "42", "47", "06", "33"])}{rng.randrange(100, 999)}'
    if make in ('Ford', 'Lincoln'):
        return f'{rng.choice("FGHJKLMN")}{rng.choice(L)}{rng.randrange(1, 9)}Z-{rng.randrange(10, 99)}{rng.choice(L)}{rng.randrange(100, 999)}-{rng.choice(L)}{rng.choice(L)}'
    if make in ('Honda', 'Acura'):
        return f'{rng.randrange(60000, 84999)}-T{rng.choice(L)}{rng.choice(L)}-A{rng.randrange(0, 99):02d}ZZ'
    if make in ('Chevrolet', 'GMC', 'Buick', 'Cadillac'):
        return f'{rng.randrange(84000000, 85999999)}'
    if make in ('Nissan', 'Infiniti'):
        return f'{rng.choice(["62022", "F5100", "26060", "63101", "80101"])}-{rng.randrange(1, 9)}{rng.choice(L)}{rng.choice(L)}{rng.randrange(0, 9)}{rng.choice("ABH")}'
    return f'{rng.randrange(68000000, 68999999)}A{rng.choice(L)}'


def _estimate_lines(c, vehicle):
    sc = scene(c)
    v = c['insured_vehicle'] if vehicle == 'insured' else c['claimant_vehicle']
    area = sc['ins_area'] if vehicle == 'insured' else sc['cl_area']
    r = _crng(c, 'estimate', vehicle)
    severity = r.uniform(0.45, 1.0)
    heavy = (vehicle == 'insured' and v.get('total_loss')) or r.random() < 0.45
    groups = []
    for a in AREAS[area] + (r.sample(HEAVY[area], r.randint(1, len(HEAVY[area]))) if heavy else []):
        if a in AREAS[area][:3] or r.random() < severity:
            items = [x for k, x in enumerate(PARTS[a]) if k == 0 or r.random() < severity]
            items += r.sample(SMALL, r.randint(2, 4 + round(5 * severity)))
            groups.append((a, items))
    lines = []
    for a, items in groups:
        lines.append(dict(hdr=a, note=''))
        for op, desc, price, lab, paint in items:
            ptype = r.choice(['', '', 'A/M', 'LKQ']) if price and op == 'Repl' and price[0] >= 60 else ''
            note = ''
            if ptype == 'A/M':
                note = r.choice(['Aftermarket part - certified quality', 'Non-OEM part, see disclosure', 'A/M part per insurer guidelines'])
            elif ptype == 'LKQ':
                note = f"Recycled part, grade {r.choice('AB')}, {r.randrange(18, 96)},{r.randrange(100, 999)} mi"
            elif op == 'Blnd':
                note = 'Blend adjacent panel for color match'
            elif op == 'Rpr' and paint and r.random() < 0.5:
                note = r.choice(['Repair time judgment', 'Includes pull and fill', 'Damage approx 30% of panel'])
            elif op == 'Repl' and paint and r.random() < 0.4:
                note = r.choice(['Overlap minor panel deducted', 'Incl. 0.4 clear coat', 'Edges included'])
            lines.append(dict(op=op, desc=desc, pn=_pn(r, v['make']) if price and op == 'Repl' else '', qty='1' if price else '',
                              price=round(r.uniform(*price), 2) if price else None, lab=round(r.uniform(*lab) * 10) / 10 if lab else None,
                              paint=round(r.uniform(*paint) * 10) / 10 if paint else None, ptype=ptype, ltype='M' if a in ('COOLING', 'RT FRONT SUSPENSION') else 'B', note=note))
    lines.append(dict(hdr='MISCELLANEOUS OPERATIONS', note=''))
    for op, desc, lt, lab in r.sample(MISC, r.randint(4, 8)):
        lines.append(dict(op=op, desc=desc, pn='', qty='', price=round(r.uniform(8, 28), 2) if 'waste' in desc else None,
                          lab=round(r.uniform(*lab) * 10) / 10 if lab else None, paint=None, ptype='', ltype=lt or 'B', note=''))
    for op, desc, (lo, hi) in r.sample(SUBLET, r.randint(1, 3)):
        lines.append(dict(op=op, desc=desc, pn='', qty='1', price=round(r.uniform(lo, hi), 2), lab=None, paint=None, ptype='', ltype='B', note='', sublet=True))
    supp = []
    for op, desc, price, lab, paint in r.sample(SUPP_EXTRA[area], r.randint(2, len(SUPP_EXTRA[area]))):
        supp.append(dict(op=op, desc=desc, pn=_pn(r, v['make']) if price else '', qty='1' if price else '', price=round(r.uniform(*price), 2) if price else None,
                         lab=round(r.uniform(*lab) * 10) / 10 if lab else None, paint=round(r.uniform(*paint) * 10) / 10 if paint else None, ptype='', ltype='F' if 'rail' in desc.lower() or 'pillar' in desc.lower() else 'B', sup='S01',
                         note=r.choice(['Found on teardown', 'Hidden damage found after disassembly', '', 'Per re-inspection'])))
    if r.random() < 0.6:  # a price correction on an existing part, as supplements do
        repl = [x for x in lines if x.get('op') == 'Repl' and x.get('price')]
        if repl:
            x = r.choice(repl)
            supp.append(dict(op='Repl', desc=x['desc'] + ' (price change)', pn=x['pn'], qty='1', price=round(x['price'] * r.uniform(0.08, 0.25), 2), lab=None, paint=None, ptype='', ltype='B', sup='S01', note='Price change per vendor invoice'))
    rates = dict(body=r.choice([52, 54, 56, 58, 60, 62, 64]), paint=r.choice([52, 54, 56, 58, 60, 62]), mech=r.choice([95, 105, 110, 118, 125]), frame=r.choice([62, 66, 70, 75]),
                 supplies=r.choice([36, 38, 40, 42, 44, 46]), tax=r.choice([0.055, 0.06, 0.065, 0.07, 0.0725]))
    return lines, supp, rates, area


def _totals(lines, rates, deductible):
    parts = sum(x['price'] for x in lines if x.get('price') and 'waste' not in x['desc'] and not x.get('sublet'))
    misc = sum(x['price'] for x in lines if x.get('price') and 'waste' in x['desc'])
    sublet = sum(x['price'] for x in lines if x.get('sublet'))
    oem = sum(x['price'] for x in lines if x.get('price') and x.get('op') == 'Repl' and not x.get('ptype'))
    am = sum(x['price'] for x in lines if x.get('price') and x.get('ptype') == 'A/M')
    lkq = sum(x['price'] for x in lines if x.get('price') and x.get('ptype') == 'LKQ')
    other = parts - oem - am - lkq
    hrs = {'B': 0.0, 'M': 0.0, 'F': 0.0}
    for x in lines:
        if x.get('lab'):
            hrs[x['ltype']] += x['lab']
    paint = sum(x['paint'] for x in lines if x.get('paint'))
    body_l, paint_l, mech_l, frame_l = hrs['B'] * rates['body'], paint * rates['paint'], hrs['M'] * rates['mech'], hrs['F'] * rates['frame']
    supplies = paint * rates['supplies']
    tax = round((parts + supplies + misc) * rates['tax'], 2)
    sub = parts + body_l + paint_l + mech_l + frame_l + supplies + misc + sublet
    total = round(sub + tax, 2)
    return dict(parts=round(parts, 2), misc=round(misc, 2), sublet=round(sublet, 2), oem=round(oem, 2), am=round(am, 2), lkq=round(lkq, 2), other=round(other, 2), body_h=round(hrs['B'], 1), paint_h=round(paint, 1), mech_h=round(hrs['M'], 1), frame_h=round(hrs['F'], 1),
                body=round(body_l, 2), paint=round(paint_l, 2), mech=round(mech_l, 2), frame=round(frame_l, 2), supplies=round(supplies, 2), sub=round(sub, 2), tax=tax,
                total=total, deductible=deductible, net=round(total - deductible, 2))


def repair_estimate(c, rng, spec):
    version = spec.get('version', 0)
    vehicle = spec.get('vehicle', 'insured')
    tl, sc = timeline(c), scene(c)
    r = _crng(c, 'estimate-head', vehicle)
    v = dict(c['insured_vehicle'] if vehicle == 'insured' else c['claimant_vehicle'])
    owner = c['insured'] if vehicle == 'insured' else c['claimant']
    if 'mileage' not in v:
        v['mileage'] = float(max(3000, (D(c['loss_date']).year - v['year'] + 1) * r.randrange(9000, 14500)))
    if 'body' not in v:
        v['body'] = r.choice(['4 Door Sedan', '4 Door Utility', 'Crew Cab Pickup', '4 Door Hatchback'])
    lines, supp, rates, area = _estimate_lines(c, vehicle)
    deductible = r.choice([500.0, 500.0, 1000.0, 250.0]) if vehicle == 'insured' else 0.0
    n = 0
    for x in lines:
        n += 1
        x['no'] = n
        x.setdefault('sup', '')
    base = _totals(lines, rates, deductible)
    all_lines = lines
    sup_tot = None
    if version >= 1:
        add = []
        for x in supp:
            n += 1
            add.append(dict(x, no=n))
        all_lines = lines + [dict(hdr='SUPPLEMENT 1 ADDITIONS', note='', no='', sup='S01')] + add
        sup_tot = _totals([x for x in all_lines if not x.get('hdr')], rates, deductible)
    tot = sup_tot or base
    d = tl['supplement'] if version >= 1 else tl['inspect']
    poi = {'front': '12 Front', 'rear': '06 Rear', 'right side': '02 Right Front Pillar', 'left side': '09 Left Side'}[area]
    title = ('Supplement of Record 1 with Summary' if version >= 1 else r.choice(['Estimate of Record', 'Preliminary Estimate', 'Workfile Estimate']))
    opts = r.sample(['Air Conditioning', 'Power Steering', 'Power Brakes', 'Power Windows', 'Power Locks', 'Power Mirrors', 'Heated Mirrors', 'Tilt Wheel',
                     'Cruise Control', 'Rear Defogger', 'Keyless Entry', 'Alarm', 'Message Center', 'Steering Wheel Touch Controls', 'Backup Camera',
                     'Intermittent Wipers', 'AM Radio', 'FM Radio', 'Stereo', 'Search/Seek', 'Auxiliary Audio Connection', 'Bluetooth', 'Navigation System',
                     'Driver Airbag', 'Passenger Airbag', 'Anti-Lock Brakes (4)', '4 Wheel Disc Brakes', 'Front Side Impact Airbags', 'Head/Curtain Airbags',
                     'Lane Departure Warning', 'Blind Spot Detection', 'Forward Collision Warning', 'Cloth Seats', 'Bucket Seats', 'Heated Seats',
                     'Aluminum/Alloy Wheels', 'Clear Coat Paint', 'Metallic Paint', 'Privacy Glass', 'Roof Rack'], r.randint(18, 30))
    ro = f'{r.randrange(10000, 99999)}'
    wf = r.choice(['', 'A', 'B'])
    sd = mdy(d)
    ins = c['insurer']
    return dict(title=title, version=version, lines=all_lines, totals=tot, base=base, rates=rates, v=v, owner=owner, vehicle=vehicle, ro=ro,
                workfile=f'{r.randrange(10 ** 7, 10 ** 8):x}{wf}'[:9], fed_id=f'{r.randrange(10, 99)}-{r.randrange(1000000, 9999999)}', poi=poi,
                damage=area, date=sd, inspect=mdy(tl['inspect']), loss=mdy(D(c['loss_date'])), reported=mdy(D(c['reported'])),
                appraiser=c['shop']['estimator'] if vehicle == 'claimant' or r.random() < 0.6 else person_name(r, c),
                insured_name=c['insured']['name'], adjuster=ins['adjuster'] if vehicle == 'insured' else ins['bi_adjuster'],
                claimant_or_insured='Claimant' if vehicle == 'claimant' else 'Insured', opts=opts, prod=f"{r.randrange(1, 12):02d}/{v['year'] - (1 if r.random() < 0.4 else 0)}",
                int_colour=r.choice(['Black', 'Gray', 'Ash', 'Charcoal', 'Tan', 'Graphite']), condition=r.choice(['Good', 'Good', 'Average', 'Excellent']),
                loss_type=('Collision' if vehicle == 'insured' else 'Liability'), time=f'{rng.randrange(8, 17)}:{rng.randrange(10, 59)}',
                sup_date=mdy(tl['supplement']), drivable=not sc['tow'],
                key={'claim_number': c['claim_number'], 'owner': owner['name'].upper() if rng.random() < 0.5 else owner['name'], 'vin': v['vin'], 'total': money(tot['total']), 'estimate_date': sd})


# ---------------------------------------------------------------- lawyer's letters

def _firm_extra(c):
    r = _crng(c, 'firm')
    a = c['attorney']
    partners = [a['name']] + [person_name(r, c) for _ in range(r.randint(1, 4))]
    return dict(partners=partners, paralegal=person_name(r, c), email=f"{a['name'].split()[0][0].lower()}{a['name'].split()[-1].lower()}@{a['firm'].split()[0].lower().strip(',')}law.example",
                web=f"www.{a['firm'].split()[0].lower().strip(',')}law.example", file=f"{r.randrange(19, 26)}-{r.randrange(1000, 9999)}",
                style=r.choice(['centered', 'left', 'band']), colour=r.choice(['#1d2b4f', '#3a1f1f', '#1f3a2c', '#222222', '#2b3d5c']),
                since=r.randrange(1978, 2016))


def representation_letter(c, rng, spec):
    a, ins, cl = c['attorney'], c['insurer'], c['claimant']
    tl, sc = timeline(c), scene(c)
    fx = _firm_extra(c)
    L = long_date(D(c['loss_date']))
    d = tl['rep_letter']
    title = rng.choice(['RE: Notice of Representation', 'Re: Letter of Representation', 'RE: Letter of Representation and Request for Policy Limits',
                        'Re: Notice of Attorney Representation'])
    adj = rng.choice([ins['bi_adjuster'], ins['adjuster']])
    paras = [
        rng.choice([f"Please be advised that this firm has been retained to represent {cl['name']} for injuries and damages sustained in a motor vehicle collision on {L}, at or near {sc['road']} and {sc['cross']} in {sc['town']}, involving your insured, {c['insured']['name']}.",
                    f"This office represents {cl['name']} in connection with personal injuries and other losses arising out of the collision of {L} with a vehicle operated by your insured, {c['insured']['name']}. Please accept this letter as formal notice of our representation.",
                    f"Kindly be advised that the undersigned has been retained by {cl['name']} to pursue a claim for bodily injury and related damages resulting from the motor vehicle collision that occurred on {L} in {sc['town']}, {c['location']['county']}, involving your insured."]),
        rng.choice(["Please direct all future communications regarding this claim to this office. Do not contact our client directly for any reason, including to obtain a recorded statement, medical authorizations or information about the claim. Any statement taken from our client after receipt of this letter will be considered taken in violation of this notice.",
                    "From this date forward, all contact concerning this matter must be made through this office. You may not communicate with our client, whether in person, by telephone, by mail or electronically. Our client will not give a recorded statement."]),
        rng.choice(["We request that you disclose the limits of all liability insurance policies that may provide coverage for this loss, including any umbrella or excess policies, and that you provide a copy of the declarations page for each. Please also confirm whether your insured was acting within the course and scope of employment at the time of the collision.",
                    "Please provide, within thirty (30) days, a written statement of the bodily injury liability limits applicable to this loss under your insured's policy, together with a certified copy of the declarations page, and the limits of any excess or umbrella coverage known to you."]),
        rng.choice(["Please preserve all evidence relating to this collision, including the vehicles, any event data recorder information, photographs, video and recorded statements.",
                    f"We further request that you and your insured preserve all evidence relating to this collision, including but not limited to: the {car(c['insured_vehicle'])} (VIN {c['insured_vehicle']['vin']}) and its event data recorder; all photographs and video; any dash camera footage; repair estimates and appraisals; cell phone records for the time of the collision; and all recorded statements. Do not repair, salvage or dispose of the vehicle until we have had an opportunity to inspect it.",
                    f"This letter also serves as notice to preserve evidence. Please ensure that the vehicle driven by your insured, a {car(c['insured_vehicle'])}, is not repaired, sold or destroyed before our inspection, and that its airbag control module data is preserved. Please also preserve all photographs, scene diagrams, statements, telephone records and electronic data in your or your insured's possession."]),
    ]
    if rng.random() < 0.45:
        paras.append(rng.choice([f"If you have already obtained a recorded statement from our client, please forward a copy of the recording and any transcript to this office. Please also provide any photographs of the vehicles and a copy of the property damage estimate for our client's {car(c['claimant_vehicle'])}.",
                                 "If your company has paid or will pay any property damage or medical payments benefits on our client's behalf, please notify this office before any payment is issued, and include this firm as a payee on any bodily injury settlement draft."]))
    if rng.random() < 0.35:
        paras.append(rng.choice([f"Our client is currently treating for injuries sustained in the collision. We will forward medical records and bills when treatment is complete, together with our demand. Any liens of which we are aware will be identified at that time.",
                                 "Our client continues to receive treatment. Please do not request medical records or authorizations directly from our client or from any provider; any records you require will be supplied through this office."]))
    paras.append(rng.choice(['Thank you for your prompt attention to this matter. Please acknowledge receipt of this letter and confirm the claim number and adjuster assigned.',
                             'Please acknowledge receipt of this notice in writing. We look forward to working with you toward a resolution of this claim.',
                             'Your prompt acknowledgment of this letter is appreciated. Please contact me with any questions.']))
    return tidy(dict(title=title, paras=paras, adj=adj, fx=fx, fs=rng.choice([12.5, 13, 13, 14]), date=long_date(d), via=rng.choice(['VIA FACSIMILE AND U.S. MAIL', 'Via Fax: ' + ins['fax'], 'SENT VIA EMAIL AND FIRST CLASS MAIL', 'VIA CERTIFIED MAIL, RETURN RECEIPT REQUESTED']),
                cert=f"{rng.randrange(7000, 9599)} {rng.randrange(1000, 9999)} {rng.randrange(1000, 9999)} {rng.randrange(1000, 9999)} {rng.randrange(10, 99)}",
                initials=f"{a['name'].split()[0][0]}{a['name'].split()[-1][0]}/{fx['paralegal'][0].lower()}{fx['paralegal'].split()[-1][0].lower()}",
                key={'claimant_name': cl['name'], 'claim_number': c['claim_number'], 'attorney_name': a['name'], 'letter_date': long_date(d)}))


def _specials_schedule(c, cr, sc, pharmacy, rx_items, total):
    """The enclosed Schedule of Medical Specials: one line per date of service with its procedure codes and charge.
    Charges come from care(c), as the letter's own specials table, so the two totals agree. Clinic visits are split
    into the same codes the clinic statements bill (records_claim_extra.visits, whose lines add up to each visit's
    charge). The emergency visit is one line at care(c)'s ED charge: the UB-04 draws its lines from the document's
    own seed, so its total is not a function of the case and can't be matched here."""
    try:
        from records_claim_extra import visits as _visits
    except (ImportError, AttributeError):
        _visits = None
    generic = {'pt': ('97110, 97140', 'PHYSICAL THERAPY SESSION'), 'rehab': ('97110, 97140', 'REHAB THERAPY SESSION'),
               'chiro': ('98941, 97140', 'CHIROPRACTIC MANIPULATION, MANUAL THERAPY'), 'imaging': ('72148', 'MRI W/O CONTRAST'),
               'ortho': ('99213', 'OFFICE VISIT, ESTABLISHED PATIENT'), 'uc': ('99213', 'OFFICE VISIT, ESTABLISHED PATIENT'),
               'pcp': ('99213', 'OFFICE VISIT, ESTABLISHED PATIENT')}
    groups = []
    if sc['ambulance']:
        groups.append(dict(provider=sc['ems'], lines=[dict(date=mdy(D(c['loss_date'])), code='A0427, A0425', desc='ALS EMERGENCY TRANSPORT, GROUND MILEAGE', charge=cr['amb_charge'])]))
    groups.append(dict(provider=c['hospital']['name'], lines=[dict(date=mdy(D(cr['ed'])), code='99284' if cr['esi'] == 3 else '99283',
                                                                   desc='EMERGENCY DEPT VISIT, IMAGING, LAB, MEDS (UB-04)', charge=cr['ed_charge'])]))
    for k, (clinic, v) in enumerate(zip(c['clinics'], cr['clinics']), 1):
        billed = None
        if _visits:
            try:
                billed = _visits(c, k)[1]
            except Exception:  # a sibling module still being written must not break the letter
                billed = None
        lines = []
        for i, (iso, ch) in enumerate(zip(v['dates'], v['charges'])):
            if billed and i < len(billed):
                codes = ', '.join(x['code'] + (f"-{x['mod']}" if x['mod'] else '') for x in billed[i]['lines'])
                desc = billed[i]['lines'][0]['desc'] + (' ET AL.' if len(billed[i]['lines']) > 1 else '')
            else:
                codes, desc = generic.get(v['kind'], ('99213', 'OFFICE VISIT'))
            lines.append(dict(date=mdy(D(iso)), code=codes, desc=desc, charge=round(ch, 2)))
        groups.append(dict(provider=clinic['name'], lines=lines))
    groups.append(dict(provider=pharmacy, lines=[dict(date=mdy(D(cr['ed'])), code='RX', desc=f"PRESCRIPTION MEDICATIONS ({rx_items} ITEM{'S' if rx_items > 1 else ''})", charge=cr['rx_charge'])]))
    for g in groups:
        g['subtotal'] = money(round(sum(x['charge'] for x in g['lines']), 2))
        for x in g['lines']:
            x['amount'] = money(x['charge'])
    return dict(groups=groups, total=money(total), lines=sum(len(g['lines']) for g in groups))


def demand_letter(c, rng, spec):
    a, ins, cl = c['attorney'], c['insurer'], c['claimant']
    tl, sc, cr = timeline(c), scene(c), care(c)
    fx = _firm_extra(c)
    Ld = D(c['loss_date'])
    L = long_date(Ld)
    d = tl['demand']
    job = cl['jobs'][0]
    inj = [INJ[k] for k in c['injuries']]
    iv, cv = c['insured_vehicle'], c['claimant_vehicle']
    blocks = []

    def H(t):
        blocks.append(dict(k='h', t=t))

    def Pp(t):
        blocks.append(dict(k='p', t=t))

    Pp(rng.choice([f"As you know, this office represents {cl['name']} for injuries sustained in a motor vehicle collision with your insured, {c['insured']['name']}, on {L}. Our client has now completed treatment, and we write to present this claim for settlement.",
                   f"This firm represents {cl['name']} with respect to the injuries and losses arising from the collision of {L}. Our client has reached maximum medical improvement, and we submit the following settlement demand together with the enclosed supporting documentation.",
                   f"Please accept this letter as our client's demand for settlement of the bodily injury claim arising from the {L} collision caused by your insured. The facts, the treatment and the damages are set out below."]))
    H('FACTS OF THE COLLISION')
    acts = {'rear-end': f"{cl['first']} was stopped at the red signal at {sc['cross']}, traveling {sc['cl_dir']}bound on {sc['road']}, when your insured, driving a {car(iv)}, failed to stop and struck the rear of {cl['first']}'s {car(cv)}. The force of the impact pushed the {cv['make']} forward and threw {cl['first']} back against the seat and headrest and then forward against the seat belt.",
            'left-turn': f"{cl['first']} was proceeding {sc['cl_dir']}bound through the intersection of {sc['road']} and {sc['cross']} on a green signal when your insured, traveling in the opposite direction in a {car(iv)}, turned left directly across {cl['first']}'s path. {cl['first']} had no opportunity to avoid the collision, and the front of the {cv['make']} struck the passenger side of your insured's vehicle.",
            'intersection': f"{cl['first']} was traveling {sc['cl_dir']}bound on {sc['road']}, which has the right of way at {sc['cross']}. Your insured, driving a {car(iv)} on {sc['cross']}, {'failed to stop at the posted stop sign' if sc['control'] == 'stop sign' else 'entered the intersection against a red signal'} and struck the driver side of {cl['first']}'s {car(cv)} at speed.",
            'sideswipe': f"{cl['first']} was traveling {sc['cl_dir']}bound in the right lane of {sc['road']} when your insured, driving a {car(iv)} in the left lane, moved into {cl['first']}'s lane without signaling or ensuring the lane was clear, striking the entire driver side of {cl['first']}'s {car(cv)}."}
    Pp(f"On {L}, at approximately {ampm(c['loss_time'])}, {acts[sc['kind']]} " + rng.choice([f"Conditions were {sc['weather']} and the roadway was {sc['surface']}.", f"The weather was {sc['weather']} and visibility was good." if not sc['dark'] else 'It was dark, but the intersection is well lit.']))
    if sc['airbags']:
        Pp(f"The airbags in {cl['first']}'s vehicle deployed. " + (f"{cl['first']} was transported from the scene by {sc['ems']}." if sc['ambulance'] else f"{cl['first']} was shaken and in pain at the scene."))
    H('LIABILITY')
    Pp(f"The {c['police']['agency']} responded and prepared a crash report (Report No. {c['police']['report']})." +
       (f" The investigating officer, {c['police']['officer']}, cited your insured for {sc['cite']}." if sc['cited'] else f" The investigating officer, {c['police']['officer']}, identified your insured's {sc['cite']} as the contributing factor.") +
       (f" An independent witness, {c['witness']['name']}, confirmed that your insured caused the collision." if c['witness'] and sc['w_favours_claimant'] else ''))
    Pp(rng.choice([f"Under WM law a driver who {'follows another vehicle more closely than is reasonable and prudent' if sc['kind'] == 'rear-end' else 'fails to yield the right of way' if sc['kind'] in ('left-turn', 'intersection') else 'changes lanes without first ascertaining that the movement can be made safely'} is negligent. Liability is clear and we trust it will not be disputed.",
                   "There is no evidence that our client contributed to this collision in any way. Liability rests entirely with your insured."]))
    H('INJURIES AND TREATMENT')
    ed = D(cr['ed'])
    Pp(f"{c['hospital']['name']} ({mdy(ed)}): " + (f"{cl['first']} arrived by ambulance" if sc['ambulance'] else f"{cl['first']} presented to the emergency department {'the morning after the collision when symptoms worsened' if sc['ed_next_day'] else 'the same day'}")
       + f" complaining of {', '.join(i['region'] for i in inj)} pain rated {cr['pain0']}/10. Imaging included {', '.join(i['study'].lower().replace('xr', 'X-rays of the').replace(', 3 views', '').replace(', 2 views', '').replace(', 2-3 views', '') for i in inj)}. "
       + f"{c['hospital']['physician']} diagnosed {', '.join(i['short'] for i in inj)}, administered medication and discharged {cl['first']} with prescriptions and instructions to follow up.")
    if rng.random() < 0.6:
        Pp(f"The emergency physician documented on examination: \"{inj[0]['exam']}\" The clinical impression was {', '.join(i['dx'].lower() for i in inj)}.")
    rows = []
    if sc['ambulance']:
        rows.append([sc['ems'], mdy(Ld), '1', money(cr['amb_charge'])])
    rows.append([c['hospital']['name'], mdy(ed), '1', money(cr['ed_charge'])])
    total_specials = cr['amb_charge'] + cr['ed_charge']
    for clinic, v in zip(c['clinics'], cr['clinics']):
        n = len(v['dates'])
        d0, d1 = D(v['dates'][0]), D(v['dates'][-1])
        kind = v['kind']
        if kind in THERAPY:
            Pp(f"{clinic['name']} ({mdy(d0)} to {mdy(d1)}): {cl['first']} began {'chiropractic' if kind == 'chiro' else 'physical therapy'} care with {clinic['provider']}, presenting with pain of {v['pains'][0]}/10 and restricted {inj[0]['pt']} range of motion. "
               f"Over {n} visits {cl['first']} received {rng.choice(['manual therapy, therapeutic exercise and neuromuscular re-education', 'spinal manipulation, soft tissue work, traction and a home exercise program'])}. At discharge, pain had improved to {v['pains'][-1]}/10"
               + rng.choice([', though residual stiffness remains.', ', but symptoms continue to flare with prolonged activity.', '.']))
            if rng.random() < 0.5:
                Pp(f"At the initial evaluation on {mdy(d0)}, {clinic['provider']} recorded: \"{inj[0]['region'].capitalize()}: {inj[0]['exam']}\" Range of motion was measured well below normal, and the treatment plan called for care two to three times per week.")
            if rng.random() < 0.5:
                Pp(f"At the initial evaluation on {mdy(d0)}, {clinic['provider']} recorded: \"{inj[0]['region'].capitalize()}: {inj[0]['exam']}\" Range of motion was measured well below normal, and the treatment plan called for care two to three times per week.")
        elif kind == 'imaging':
            Pp(f"{clinic['name']} ({mdy(d0)}): Because symptoms persisted, {cl['first']} underwent an {inj[0]['mri'].replace('WITHOUT CONTRAST', '').strip().lower().replace('mri', 'MRI of the')}, which showed {inj[0]['mri_imp'][0].lower() + inj[0]['mri_imp'][1:]}")
        else:
            Pp(f"{clinic['name']} ({mdy(d0)}{' to ' + mdy(d1) if n > 1 else ''}): {clinic['provider']} evaluated {cl['first']} over {n} visit{'s' if n > 1 else ''}, documenting {inj[0]['exam'].split('.')[0].lower()}, prescribing anti-inflammatory medication and keeping {cl['first']} off work. "
               + rng.choice([f"{clinic['provider'].split(',')[0]} has stated that the injuries were caused by the collision.", 'Causation is documented in the enclosed records.', '']))
        total_specials += sum(v['charges'])
        rows.append([clinic['name'], f"{mdy(d0)} - {mdy(d1)}" if n > 1 else mdy(d0), str(n), money(sum(v['charges']))])
    rows.append([rng.choice([f"{sc['town']} Pharmacy", 'Prescription medications', f"{c['location']['county'].replace(' County', '')} Drug"]), mdy(ed), str(rng.randint(1, 3)), money(cr['rx_charge'])])
    total_specials += cr['rx_charge']
    total_specials = round(total_specials, 2)
    sched = _specials_schedule(c, cr, sc, rows[-1][0], int(rows[-1][2]), total_specials) if spec.get('specials_page') else None
    if rng.random() < 0.75:
        H(rng.choice(['TREATMENT CHRONOLOGY', 'CHRONOLOGY OF TREATMENT']))
        svc = {'pt': ['Physical therapy: therapeutic exercise, manual therapy', 'Physical therapy session', 'PT: neuromuscular re-ed, manual therapy'],
               'chiro': ['Chiropractic adjustment, soft tissue therapy', 'Spinal manipulation, traction', 'Chiropractic treatment'],
               'rehab': ['Rehab session: exercise, manual therapy', 'Spinal rehab treatment', 'Therapy session, e-stim'],
               'ortho': ['Orthopedic follow-up', 'Orthopedic re-evaluation'], 'uc': ['Urgent care follow-up', 'Recheck visit'],
               'pcp': ['Office follow-up', 'Physician follow-up'], 'imaging': ['MRI']}
        chron = [[mdy(ed), c['hospital']['name'], 'Emergency department evaluation, imaging, medication', money(cr['ed_charge'])]]
        for clinic, v in zip(c['clinics'], cr['clinics']):
            for k, (dd, ch) in enumerate(zip(v['dates'], v['charges'])):
                what = ('Initial evaluation' if v['kind'] != 'imaging' else inj[0]['mri'].title()) if k == 0 else rng.choice(svc[v['kind']])
                chron.append([mdy(D(dd)), clinic['name'], what, money(ch)])
        chron.sort(key=lambda x: (x[0][6:], x[0][:5]))
        Pp(rng.choice([f"{cl['first']} attended {len(chron)} appointments in all. Each is listed below with the charge billed.",
                       'The dates of service are summarized below; each entry is supported by the enclosed records and bills.']))
        blocks.append(dict(k='tbl', head=['Date', 'Provider', 'Service', 'Charge'], rows=chron, total=None))
    if rng.random() < 0.6:
        pd = _totals(_estimate_lines(c, 'claimant')[0], _estimate_lines(c, 'claimant')[2], 0)
        H('PROPERTY DAMAGE')
        Pp(f"The force of the collision is reflected in the damage to {cl['first']}'s {car(cv)}. The repair estimate prepared by {c['shop']['name']} totals {money(pd['total'])}, "
           + rng.choice(['including replacement of structural components.', f"covering damage across the {scene(c)['cl_area']} of the vehicle.", 'and photographs of the vehicle are enclosed.']))
    H('MEDICAL SPECIALS')
    Pp(rng.choice(['The reasonable and necessary charges for this treatment are itemized below. Copies of each bill are enclosed.',
                   'Our client incurred the following medical expenses as a direct result of the collision:']))
    blocks.append(dict(k='tbl', head=['Provider', 'Dates of service', 'Visits', 'Amount'], rows=rows, total=['Total medical specials', '', '', money(total_specials)]))
    if sched:
        Pp('Each date of service, with its procedure code and charge, is listed in the enclosed Schedule of Medical Specials.')
    if rng.random() < 0.45:
        H('FUTURE MEDICAL CARE')
        Pp(rng.choice([f"Although {cl['first']} has been discharged from active care, the treating providers anticipate periodic flare-ups requiring further treatment. We estimate future care at {money(round(rng.uniform(2500, 9500), -2))}, including a course of therapy and follow-up physician visits.",
                       f"{cl['first']}'s providers have recommended a home exercise program indefinitely and re-evaluation if symptoms persist. A future care allowance should be included in any settlement.",
                       f"Given the {inj[0]['short']} and the findings on examination, further evaluation and possible injections have been discussed. Those costs are not included in the specials above."]))
    H('LOST WAGES')
    weekly = job['annual'] / 52
    wages = round(weekly * c['weeks_off_work'], 2)
    Pp(f"{cl['first']} is employed as {a_job(job['title'])} by {job['employer']}" + (f", earning {money(job['hourly_rate'])} per hour" if job['hourly_rate'] else f", at an annual salary of {money(job['annual'])}") +
       f". On the advice of treating providers, {cl['first']} was unable to work for {c['weeks_off_work']} week{'s' if c['weeks_off_work'] > 1 else ''} following the collision. "
       f"At an average weekly wage of {money(weekly)}, the lost earnings total {money(wages)}. The enclosed wage verification from {job['hr_contact']}, {job['hr_title']}, confirms these figures.")
    H('PAIN AND SUFFERING')
    life = [rng.choice(i['life']) for i in inj]
    Pp(rng.choice([f"The numbers above do not capture what {cl['first']} has been through. For weeks after the collision, {cl['first']} struggled with {', '.join(life)}. ",
                   f"Beyond the medical bills, this collision took months from {cl['first']}'s life. Ordinary tasks such as {', '.join(life)} became painful or impossible. "]) +
       rng.choice([f"{cl['first']} was unable to {rng.choice(['coach a child\'s soccer team', 'attend a planned family trip', 'keep up with a regular gym routine', 'help care for an elderly parent', 'work in the garden'])} and lost sleep for weeks.",
                   f"{cl['first']} describes the anxiety of driving through intersections since the crash and continues to avoid {sc['road']}.",
                   f"{cl['first']} continues to experience {inj[0]['region']} discomfort with prolonged activity, and there is no guarantee these symptoms will fully resolve."]))
    Pp(f"{cl['first']} suffered {', '.join(i['demand'] for i in inj[:-1]) + (', and ' if len(inj) > 1 else '') + inj[-1]['demand']}. These injuries were documented from the day of the collision and were consistently reported to every provider.")
    if rng.random() < 0.6:
        H('SUMMARY OF DAMAGES')
        blocks.append(dict(k='tbl', head=['Category', 'Amount'], rows=[['Past medical expenses', money(total_specials)], ['Lost wages', money(wages)],
                                                                       ['Out-of-pocket expenses (mileage, co-pays)', money(round(rng.uniform(85, 640), 2))],
                                                                       ['Pain, suffering and loss of enjoyment of life', 'To be determined']], total=None))
    H('DEMAND')
    general = total_specials * rng.uniform(2.2, 4.5)
    demand = round((total_specials + wages + general) / 1000) * 1000 + rng.choice([0, 0, 500])
    deadline = d + timedelta(days=rng.choice([21, 30, 30, 45]))
    Pp(f"In summary, our client's economic damages are {money(total_specials)} in medical specials and {money(wages)} in lost wages, a total of {money(round(total_specials + wages, 2))}. "
       f"Considering the clear liability, the nature of the injuries and the months of treatment, we hereby demand {money(demand)} in full settlement of {cl['first']}'s bodily injury claim.")
    blocks.append(dict(k='demand', label='SETTLEMENT DEMAND', amount=money(demand)))
    Pp(rng.choice([f"This offer will remain open until 5:00 p.m. on {long_date(deadline)}. If we do not receive a response by then, the offer will be withdrawn and we will proceed accordingly, including filing suit.",
                   f"Please respond in writing by {long_date(deadline)}. If this claim is not resolved by that date, this offer is withdrawn without further notice and we will advise our client regarding litigation.",
                   f"We ask for your written response no later than {long_date(deadline)}. Should the policy limits be less than this demand, please tender the limits and provide a sworn statement of no other coverage."]))
    Pp(rng.choice(['We look forward to your prompt response.', 'Thank you for your attention to this claim.', 'Please contact me with any questions.']))
    enc = [f"Medical records, {c['hospital']['name']}"] + [f"Medical records, {x['name']}" for x in c['clinics']] + \
          [f"Itemized bills (UB-04 and CMS-1500), all providers", f"Wage verification, {job['employer']}", 'Pay stubs (most recent)', f"Police crash report No. {c['police']['report']}"]
    if sc['ambulance']:
        enc.insert(1, f"Ambulance run report and bill, {sc['ems']}")
    if rng.random() < 0.5:
        enc.append('Photographs of vehicle damage')
    if rng.random() < 0.4:
        enc.append('Signed HIPAA authorization')
    if sched:
        enc.insert(0, 'Schedule of Medical Specials (Exhibit A)')
    return tidy(dict(blocks=blocks, enc=enc, sched=sched, fx=fx, fs=rng.choice([12.5, 13, 13.5, 14, 14.5]), date=long_date(d), adj=ins['bi_adjuster'], specials=money(total_specials), wages=money(wages),
                title=rng.choice(['RE: Settlement Demand', 'Re: Demand for Settlement', 'RE: Time-Limited Settlement Demand', 'Re: Bodily Injury Settlement Demand']),
                via=rng.choice(['VIA EMAIL AND CERTIFIED MAIL', 'VIA FEDEX OVERNIGHT', 'Via Facsimile: ' + ins['fax'], 'SENT VIA CERTIFIED MAIL, RRR']),
                initials=f"{a['name'].split()[0][0]}{a['name'].split()[-1][0]}/{fx['paralegal'][0].lower()}{fx['paralegal'].split()[-1][0].lower()}",
                key={'claimant_name': cl['name'], 'claim_number': c['claim_number'], 'demand_amount': money(demand), 'letter_date': long_date(d), 'attorney_name': a['name']}))


RECORDS = {'recorded_statement': recorded_statement, 'medical_records': medical_records, 'repair_estimate': repair_estimate,
           'representation_letter': representation_letter, 'demand_letter': demand_letter}
