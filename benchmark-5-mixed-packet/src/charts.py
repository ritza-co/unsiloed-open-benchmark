"""python charts.py
Writes results/results.csv (one row per provider and page), results/data.js (the numbers behind results/index.html)
and the results tables in README.md, from the scores score.py saved in results/runs/. Run it after score.py."""
import csv
from datetime import date
import importlib
import json
import re

import packets
from paths import BENCH, DATA, PACKETS, RESULTS, RUNS

CHALLENGES = [  # as in data/README.md, hardest to place first
    ('near_miss', 'Near-miss', 'A document that matches no type but resembles one, such as a 1099 beside the W-2s. It should go to intake review'),
    ('inside_page', 'Inside page', 'A page inside a document that looks like a different document on its own, such as the pay history attached to a verification of employment'),
    ('weak_title', 'Weak title', 'A first page whose title is covered by a sticky note or stamp, cut off by the fax, or printed as a plain "Statement"'),
    ('cover_sheet', 'Fax cover sheet', 'A cover sheet that lists the documents that follow it'),
    ('look_alike', 'Look-alike', 'A document next to a different type it can be mistaken for, such as a Loan Estimate beside a Closing Disclosure'),
    ('easy', 'Plain', 'None of the above'),
]


def what(doc, page, labels):
    """A page in plain words: what the document is, and what makes this page of it unusual."""
    name = doc['printed_title'].capitalize() if doc['type'] == 'other' and doc.get('printed_title') else doc['label']
    name = name.replace('Alta ', 'ALTA ')
    extra = []
    if page.get('looks_like'):
        extra.append(f"a page that looks like a {labels.get(page['looks_like'], page['looks_like']).lower()} on its own")
    if page.get('rotated'):
        extra.append('fed upside down')
    return name + (': ' + ', '.join(extra) if extra else '')


def main():
    names = sorted(p.name for p in RUNS.iterdir() if p.is_dir() and not p.name.startswith('_'))
    gts = {p: packets.load(p) for p in PACKETS}
    rows, providers = [], []
    for name in names:
        mod = importlib.import_module(f'providers.{name}')
        total = {'pages': 0, 'wrong': 0, 'missing': 0, 'documents': 0, 'documents_wrong': 0, 'not_separated': 0, 'split': 0}
        by = {k: {'pages': 0, 'wrong': 0} for k, _, _ in CHALLENGES}
        by_packet, errors = {}, []
        for pk in PACKETS:
            path = RUNS / name / f'{pk}.score.json'
            if not path.exists():
                break
            score, gt = json.loads(path.read_text()), gts[pk]
            labels = {t['id']: t['label'] for t in packets.taxonomy(gt['kind'])['types']}
            doc = {d['document']: d for d in gt['documents']}
            page = {p['page']: p for p in gt['page_list']}
            s = score['summary']
            total['pages'] += s['pages']; total['wrong'] += s['pages_wrong']; total['missing'] += s['pages_missing']
            total['documents'] += s['documents']; total['documents_wrong'] += s['documents_with_a_page_on_the_wrong_schema']
            total['not_separated'] += s['not_separated']; total['split'] += s['split']
            by_packet[pk] = {'pages': s['pages'], 'wrong': s['pages_wrong_schema']}
            for x in score['pages']:
                by[x['challenge']]['pages'] += 1
                by[x['challenge']]['wrong'] += x['outcome'] != 'right'
                filed = ', '.join(labels.get(t, 'No type the rules know') for t in x['predicted']) or 'In no piece'
                rows.append({'provider': name, 'packet': pk, 'page': x['page'], 'document': x['document'], 'type': x['type'],
                             'challenge': x['challenge'], 'filed_as': ';'.join(x['predicted']), 'outcome': x['outcome']})
                if x['outcome'] != 'right':
                    errors.append({'packet': pk, 'page': x['page'], 'what': what(doc[x['document']], page[x['page']], labels),
                                   'filed_as': filed, 'should_be': labels[x['type']], 'challenge': x['challenge']})
        else:
            providers.append({'id': name, 'name': mod.NAME, 'method': mod.METHOD, 'method_source': mod.METHOD_SOURCE, **total,
                              'wrong_schema': total['wrong'] + total['missing'], 'by_challenge': by, 'by_packet': by_packet, 'errors': errors})
    providers.sort(key=lambda p: (p['wrong_schema'], p['name']))
    with open(RESULTS / 'results.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    manifest = json.loads((DATA / 'manifest.json').read_text())
    data = {'built': date.today().isoformat(), 'dataset': 'mixed-packets-v1', 'packets': len(PACKETS),
            'pages': sum(m['pages'] for m in manifest), 'documents': sum(m['documents'] for m in manifest),
            'scored_pages': providers[0]['pages'], 'types': {k: len(packets.taxonomy(k)['types']) for k in ('loan', 'claim')},
            'challenges': [{'key': k, 'label': lab, 'meaning': m} for k, lab, m in CHALLENGES],
            'packet_list': [{'id': m['id'], 'kind': m['kind'], 'pages': m['pages'], 'documents': m['documents']} for m in manifest],
            'providers': providers}
    (RESULTS / 'data.js').write_text('window.RESULTS = ' + json.dumps(data, indent=1, ensure_ascii=False) + ';\n')
    write_readme(data)
    print(f"wrote results.csv, data.js and the README tables: {len(providers)} providers, {len(rows)} page rows")


def table(head, rows):
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(r) + ' |' for r in rows])


def fill(text, key, body):
    return re.sub(rf'(<!-- table:{key} -->\n).*?(<!-- /table:{key} -->)', lambda m: m[1] + body + '\n' + m[2], text, flags=re.S)


def write_readme(data):
    P = data['providers']
    names = [p['name'] for p in P]
    n = data['scored_pages']
    headline = table(['', *names], [
        ['Pages sent to the right type', *[f"**{100 * (n - p['wrong_schema']) / n:.1f}%**" for p in P]],
        [f'Pages sent to the right type, of {n}', *[str(n - p['wrong_schema']) for p in P]],
        [f"Documents with every page right, of {data['documents']}", *[str(p['documents'] - p['documents_wrong']) for p in P]]])
    hard = table(['What makes the page hard', 'Pages', *names],
                 [[c['label'], str(P[0]['by_challenge'][c['key']]['pages']), *[str(p['by_challenge'][c['key']]['wrong']) for p in P]]
                  for c in data['challenges']])
    lines = []
    for p in P:
        if p['errors']:
            lines += [f"**{p['name']}**", '', table(['Packet', 'Page', 'What it is', 'Filed as', 'Should be'],
                      [[e['packet'], str(e['page']), e['what'], e['filed_as'], e['should_be']] for e in p['errors']]), '']
    clean = [p['name'] for p in P if not p['errors']]
    if clean:
        lines.append(f"{' and '.join(clean)} sent every page to the right type.")
    bounds = table(['', *names], [
        ['Documents sharing a piece with a neighbour of the same type', *[str(p['not_separated']) for p in P]],
        ['Documents spread over several pieces of their own type', *[str(p['split']) for p in P]]])
    methods = '\n'.join(f"- **{p['name']}**: {p['method']}. {p['method_source']}" for p in P)
    readme = BENCH / 'README.md'
    text = readme.read_text()
    for key, body in (('headline', headline), ('challenges', hard), ('errors', '\n'.join(lines).rstrip()), ('boundaries', bounds), ('methods', methods)):
        text = fill(text, key, body)
    readme.write_text(text)


if __name__ == '__main__':
    main()
