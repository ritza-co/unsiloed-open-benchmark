"""Score a provider's split of a packet against the ground truth.

A provider's answer is a list of segments, each {'pages': [1-based page numbers], 'type': a type id from
taxonomy.json or None}. The adapter builds it from the raw response (providers/<name>.py, segments()).

What the business needs is every page sent to the right schema: each type in taxonomy.json is one schema (and one
team's queue). So each page is scored on the type of the segment holding it:
    right      the segment's type is the page's document type
    wrong      another type, or no type the taxonomy knows
    missing    the page is in no segment
A page held by two segments of different types is wrong. Blank pages (the back of a single-sided page) aren't
scored. The headline is **pages sent to the wrong schema** (wrong + missing), with the documents they belong to.
The same count is broken down by each page's challenge in the ground truth (look_alike, inside_page, near_miss,
weak_title, cover_sheet, easy), so the result shows which kind of page a provider gets wrong.

Where the boundaries fall doesn't count against a provider as long as the type is right: two pay stubs returned as
one pay-stub segment still reach the pay-stub schema, and a list schema extracts both. For information only:
    not separated   documents that share a segment with a neighbour of the same type
    split           documents spread over two or more segments of their own type

    python score.py [provider ...] [--pilot]     scores saved runs in results/runs/<provider>/
"""
import importlib
import json
import sys

import packets
from paths import PACKETS, PILOT, RUNS


def score(gt, segments):
    known = {t['id'] for t in packets.taxonomy(gt['kind'])['types']}
    blank = {p['page'] for p in gt['page_list'] if p['blank']}
    owner = {p['page']: p['document'] for p in gt['page_list']}
    challenge = {p['page']: p.get('challenge') for p in gt['page_list']}
    true_type = {d['document']: d['type'] for d in gt['documents']}
    segs = [{'pages': sorted({p for p in s['pages'] if p in owner}), 'type': s.get('type') if s.get('type') in known else None}
            for s in segments]
    held = {}  # page -> indexes of the segments holding it
    for i, s in enumerate(segs):
        for p in s['pages']:
            held.setdefault(p, []).append(i)
    pages = []
    for p in sorted(owner):
        if p in blank:
            continue
        want = true_type[owner[p]]
        got = sorted({segs[i]['type'] or '(none)' for i in held.get(p, [])})
        outcome = 'missing' if not got else 'right' if got == [want] else 'wrong'
        pages.append({'page': p, 'document': owner[p], 'type': want, 'challenge': challenge[p], 'predicted': got, 'outcome': outcome})
    by_doc = {}
    for x in pages:
        by_doc.setdefault(x['document'], []).append(x)
    docs = []
    for d in gt['documents']:
        mine = by_doc.get(d['document'])
        if not mine:
            continue
        idx = sorted({i for x in mine for i in held.get(x['page'], [])})
        shares = any(owner[q] != d['document'] and q not in blank for i in idx for q in segs[i]['pages'])
        own_type = [i for i in idx if segs[i]['type'] == d['type']]
        docs.append({'document': d['document'], 'type': d['type'], 'team': d['team'], 'pages': [d['start'], d['end']],
                     'pages_wrong': sum(x['outcome'] != 'right' for x in mine), 'pages_scored': len(mine),
                     'predicted': sorted({t for x in mine for t in x['predicted']}),
                     'not_separated': shares and all(x['outcome'] == 'right' for x in mine)
                                      and all(true_type[owner[q]] == d['type'] for i in idx for q in segs[i]['pages'] if q not in blank),
                     'split': len(own_type) > 1})
    summary = {'pages': len(pages), 'pages_wrong_schema': sum(x['outcome'] != 'right' for x in pages),
               'pages_wrong': sum(x['outcome'] == 'wrong' for x in pages), 'pages_missing': sum(x['outcome'] == 'missing' for x in pages),
               'documents': len(docs), 'documents_with_a_page_on_the_wrong_schema': sum(d['pages_wrong'] > 0 for d in docs),
               'not_separated': sum(d['not_separated'] for d in docs), 'split': sum(d['split'] for d in docs), 'segments': len(segs)}
    by_challenge = {}
    for x in pages:
        b = by_challenge.setdefault(x['challenge'], {'pages': 0, 'wrong_schema': 0})
        b['pages'] += 1
        b['wrong_schema'] += x['outcome'] != 'right'
    summary['by_challenge'] = by_challenge
    return {'summary': summary, 'documents': docs, 'pages': pages}


def main():
    args = sys.argv[1:]
    pilot = '--pilot' in args
    names = [a for a in args if not a.startswith('--')] or sorted(p.name for p in RUNS.iterdir() if p.is_dir() and not p.name.startswith('_'))
    targets = [packets.pilot(PILOT)] if pilot else [packets.full(p) for p in PACKETS]
    for name in names:
        mod = importlib.import_module(f'providers.{name}')
        for run_id, _, gt in targets:
            raw_path = RUNS / name / f'{run_id}.json'
            if not raw_path.exists():
                print(f'{name:10} {run_id:18} no saved run')
                continue
            raw = json.load(open(raw_path))
            config = json.load(open(raw_path.with_suffix('.config.json')))
            result = score(gt, mod.segments(raw, config))
            (RUNS / name / f'{run_id}.score.json').write_text(json.dumps(result, indent=1))
            s = result['summary']
            print(f"{name:10} {run_id:18} pages on the wrong schema {s['pages_wrong_schema']}/{s['pages']} "
                  f"(wrong {s['pages_wrong']}, missing {s['pages_missing']}), in {s['documents_with_a_page_on_the_wrong_schema']}/{s['documents']} documents; "
                  f"not separated {s['not_separated']}, split {s['split']}")
            print(' ' * 30 + '  '.join(f"{k} {v['wrong_schema']}/{v['pages']}" for k, v in sorted(s['by_challenge'].items(), key=lambda kv: str(kv[0]))))


if __name__ == '__main__':
    main()
