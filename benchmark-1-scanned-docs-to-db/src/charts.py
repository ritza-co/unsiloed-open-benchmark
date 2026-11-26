"""python charts.py
Writes results/data.js, the numbers behind results/index.html.
Rerun after score.py whenever results change; the pages themselves never need editing.

Per provider: errors its own documented review rule catches and lets through (REVIEW_RULE in providers/), by error
type; share of values reviewed; accuracy with every value accepted; documents fully correct. zero_error (hindsight
cut-off) is still written but no longer shown.
"""
import csv
import json
from datetime import date

import classify
import importlib

from paths import DATA, RESULTS

NAMES = {'unsiloed': 'Unsiloed', 'reducto': 'Reducto', 'llama': 'LlamaExtract', 'extend': 'Extend'}
# error types shown on the page, least to most harmful; classify.py categories map onto them
TYPES = [
    ('formatting', 'Formatting only', ['formatting']),
    ('extra_text', 'Right value plus nearby text', ['extra_text']),
    ('same_glyph', 'Equivalent character (depends on font)', ['same_glyph']),
    ('blank', 'Left blank', ['blank']),
    ('confusable_id', 'Look-alike character in an ID', ['confusable_id']),
    ('wrong_id', 'Wrong ID', ['wrong_id']),
    ('wrong_value', 'Different value', ['wrong_value', 'invented']),
    ('wrong_text', 'Misspelled text', ['wrong_text']),
    ('wrong_number', 'Wrong digit in a number', ['wrong_number']),
]


def main():
    name = 'business-documents-v1'
    rows = list(csv.DictReader(open(RESULTS / 'results.csv')))
    manifest = json.load(open(DATA / 'manifest.json'))
    conf = lambda r: None if r['confidence'] in ('', 'None') else float(r['confidence'])
    wrong = lambda r: r['correct'] == 'False'
    type_of = {c: key for key, _, cats in TYPES for c in cats}
    providers = []
    for p in dict.fromkeys(r['provider'] for r in rows):
        rs = [r for r in rows if r['provider'] == p]
        errs = [r for r in rs if wrong(r)]
        scored = [conf(r) for r in errs if conf(r) is not None]
        top = max(scored) if scored else None
        above = [r for r in rs if conf(r) is not None and (top is None or conf(r) > top)]
        through = [r for r in errs if r.get('automated') == 'True']  # the provider's own review rule let it through
        mod = importlib.import_module(f'providers.{p}')
        count = lambda group, key: sum(1 for r in group if type_of.get(r['category']) == key)
        providers.append({
            'id': p, 'name': NAMES.get(p, p), 'values': len(rs), 'docs': len({r['doc'] for r in rs}),
            'zero_error': {'automated': len(above), 'pct': 100 * len(above) / len(rs), 'top_mistake': top},
            'accuracy': {'wrong': len(errs), 'pct': 100 * (1 - len(errs) / len(rs))},
            'docs_correct': sum(1 for d in {r['doc'] for r in rs} if not any(wrong(r) for r in rs if r['doc'] == d)),
            'types': {key: count(errs, key) for key, _, _ in TYPES},
            'through': {key: count(through, key) for key, _, _ in TYPES},
            'through_total': len(through),
            'outcomes': {  # every value under the provider's own review rule
                'auto_right': sum(1 for r in rs if r.get('automated') == 'True' and not wrong(r)),
                'auto_wrong': len(through),
                'flag_wrong': len(errs) - len(through),
                'flag_right': sum(1 for r in rs if r.get('automated') != 'True' and not wrong(r)),
            },
            'automated_pct': 100 * sum(r.get('automated') == 'True' for r in rs) / len(rs),
            'review_rule': getattr(mod, 'REVIEW_RULE', ''), 'review_source': getattr(mod, 'REVIEW_SOURCE', ''),
        })
    data = {'dataset': name, 'built': date.today().isoformat(),
            'docs': len({r['doc'] for r in rows}), 'pilot': all(m.get('pilot') for m in manifest if m['id'] in {r['doc'] for r in rows}),
            'types': [{'key': k, 'label': lab, 'weight': classify.CATEGORIES[cats[0]][0], 'meaning': classify.CATEGORIES[cats[0]][1],
                       'harmful': classify.CATEGORIES[cats[0]][0] >= 1}
                      for k, lab, cats in TYPES],
            'examples': examples(rows, type_of),
            'providers': providers}
    out = RESULTS
    (out / 'data.js').write_text('window.RESULTS = ' + json.dumps(data, indent=1) + ';\n')
    print(f'wrote {out / "data.js"}: {len(providers)} providers, {data["docs"]} documents')


def examples(rows, type_of):
    """One real example per error type, for the key (first occurrence, shortest values preferred)."""
    ex = {}
    for r in sorted((r for r in rows if r['correct'] == 'False'), key=lambda r: len(r['truth']) + len(r['value'] or '')):
        k = type_of.get(r['category'])
        if k and k not in ex:
            ex[k] = {'truth': r['truth'], 'value': r['value'] or '(blank)'}
    return ex


if __name__ == '__main__':
    main()
