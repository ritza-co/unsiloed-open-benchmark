"""python charts.py
Writes results/data.js, the numbers behind results/index.html, and the parts of README.md and SCORING.md that come
from the results (error kinds with examples, the data appendix, review rules), between their <!-- table:... --> markers.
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

from paths import BENCH, DATA, RESULTS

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
    extras = list(csv.DictReader(open(RESULTS / 'extra_rows.csv')))  # returned rows the database doesn't expect
    extra_docs = {(e['provider'], e['doc']) for e in extras}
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
            'id': p, 'name': getattr(mod, 'NAME', p), 'signal': getattr(mod, 'SIGNAL', ''), 'values': len(rs), 'docs': len({r['doc'] for r in rs}),
            'zero_error': {'automated': len(above), 'pct': 100 * len(above) / len(rs), 'top_mistake': top},
            'accuracy': {'wrong': len(errs), 'pct': 100 * (1 - len(errs) / len(rs))},
            'docs_correct': sum(1 for d in {r['doc'] for r in rs}
                                if not any(wrong(r) for r in rs if r['doc'] == d) and (p, d) not in extra_docs),
            'extra_rows': sum(1 for e in extras if e['provider'] == p),
            'types': {key: count(errs, key) for key, _, _ in TYPES},
            'through': {key: count(through, key) for key, _, _ in TYPES},
            'through_total': len(through),
            'outcomes': {  # every value under the provider's own review rule
                'auto_right': sum(1 for r in rs if r.get('automated') == 'True' and not wrong(r)),
                'auto_wrong': len(through),
                'flag_wrong': len(errs) - len(through),
                'flag_wrong_no_score': sum(1 for r in errs if r.get('automated') != 'True' and conf(r) is None),
                'flag_right': sum(1 for r in rs if r.get('automated') != 'True' and not wrong(r)),
            },
            'automated_pct': 100 * sum(r.get('automated') == 'True' for r in rs) / len(rs),
            'review_rule': getattr(mod, 'REVIEW_RULE', ''), 'review_source': getattr(mod, 'REVIEW_SOURCE', ''),
            'curve': curve(rs, conf, wrong),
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
    write_tables(providers, data)


def curve(rs, conf, wrong):
    """Errors caught as more values are reviewed, lowest confidence first: [[% of values reviewed, % of errors
    caught], ...], one point per distinct score. Values with no score are reviewed first, as the review rules do.
    Values that share a score can't be told apart, so the line between two points is the expected catch when they
    are reviewed in random order."""
    groups = {}
    for r in rs:
        c = conf(r)
        g = groups.setdefault(-1.0 if c is None else c, [0, 0])
        g[0] += 1
        g[1] += wrong(r)
    errors = sum(g[1] for g in groups.values()) or 1
    points, seen, caught = [[0.0, 0.0]], 0, 0
    for score in sorted(groups):
        seen += groups[score][0]
        caught += groups[score][1]
        points.append([round(100 * seen / len(rs), 4), round(100 * caught / errors, 4)])
    # a run of scores that catches nothing is a flat line: keep only its two ends
    return [p for i, p in enumerate(points)
            if i in (0, len(points) - 1) or not points[i - 1][1] == p[1] == points[i + 1][1]]


def fill(path, key, table):
    """Replace the text between <!-- table:key --> and <!-- /table:key --> in a markdown file."""
    s = path.read_text()
    start, end = f'<!-- table:{key} -->', f'<!-- /table:{key} -->'
    i, j = s.index(start) + len(start), s.index(end)
    path.write_text(s[:i] + '\n' + table + '\n' + s[j:])


def write_tables(providers, data):
    """The README's results text that comes from the data (the same blocks as the results page), and the
    review-rule tables in README.md and SCORING.md."""
    types, docs = data['types'], data['docs']
    harmful = {t['key'] for t in types if t['harmful']}
    # fewest harmful errors in the database first, as in the page's appendix
    order = sorted(providers, key=lambda p: sum(v for k, v in p['through'].items() if k in harmful))
    names = [p['name'] for p in order]

    def table(head, rows):
        return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(r) + ' |' for r in rows])

    # the two kinds of error, with one example of each type (as on the page)
    kinds = []
    for harm, title, text in (
            (True, 'Harmful: a wrong value that looks right',
             'The value is valid-looking but points to the wrong record, amount or name. These are the most likely to slip into downstream systems without anything noticing.'),
            (False, 'Basic: wrong, but easy to spot or fix',
             'The value still identifies the right thing, or the gap is visible. A basic set of rule checks in downstream systems will probably catch these.')):
        kinds += [f'**{title}.** {text}', '']
        for t in (t for t in types if t['harmful'] == harm):
            e = data['examples'].get(t['key'])
            kinds.append(f"- {t['label']}" + (f": `{e['truth']}` → `{e['value']}`" if e else ''))
        kinds.append('')
    fill(BENCH / 'README.md', 'kinds', '\n'.join(kinds).rstrip())

    # the data appendix (as on the page)
    caught = lambda p: 100 * p['outcomes']['flag_wrong'] / max(1, p['accuracy']['wrong'])
    outcomes = table(['Outcome', *names], [
        ['Right values written straight in', *[f"{p['outcomes']['auto_right']:,}" for p in order]],
        ['Wrong values written straight in', *[f"{p['outcomes']['auto_wrong']:,}" for p in order]],
        ['Wrong values flagged for review', *[f"{p['outcomes']['flag_wrong']:,}" for p in order]],
        ['↳ of which came back with no score', *[f"{p['outcomes']['flag_wrong_no_score']:,}" for p in order]],
        ['Right values flagged for review', *[f"{p['outcomes']['flag_right']:,}" for p in order]],
        ['Errors caught', *[f'{caught(p):.1f}%' for p in order]],
        ['Values sent to review', *[f"{100 - p['automated_pct']:.1f}%" for p in order]]])
    # one table for errors that got in, one for errors flagged: all errors, then each kind's total with its types under it
    got_in = lambda p, keys: sum(p['through'][k] for k in keys)
    flagged = lambda p, keys: sum(p['types'][k] - p['through'][k] for k in keys)

    def by_type(count):
        rows = [['**All errors**', *[f"**{count(p, [t['key'] for t in types])}**" for p in order]]]
        for harm in (True, False):
            group = [t for t in types if t['harmful'] == harm]
            rows.append([f"**{'Harmful' if harm else 'Basic'}, total**", *[f"**{count(p, [t['key'] for t in group])}**" for p in order]])
            rows += [[f"↳ {t['label']}", *[str(count(p, [t['key']])) for p in order]] for t in group]
        return table(['Error type', *names], rows)
    accuracy = table(['Measure', *names], [
        ['Wrong values', *[str(p['accuracy']['wrong']) for p in order]],
        ['Accuracy', *[f"{p['accuracy']['pct']:.2f}%" for p in order]],
        ['Wrong values per 1,000', *[f"{1000 * p['accuracy']['wrong'] / p['values']:.1f}" for p in order]],
        ['Extra rows returned', *[str(p['extra_rows']) for p in order]],
        ['Documents entirely right', *[f"{p['docs_correct']} / {docs}" for p in order]]])
    sources = '\n'.join(f"- **{p['name']}**: {p['review_rule']}. {p['review_source']}" for p in order)
    fill(BENCH / 'README.md', 'appendix', '\n\n'.join([
        '**Outcomes at each provider\'s review setting**', outcomes,
        '**Errors caught, by type**', by_type(flagged),
        '**Accuracy with every value accepted**', accuracy,
        '**Review setting sources**', sources]))

    rules = ['| Provider | Review rule | Confidence signal |', '|---|---|---|']
    rules += [f"| {p['name']} | {p['review_rule']} | {p['signal']} |" for p in order]
    fill(BENCH / 'README.md', 'review-rules', '\n'.join(rules))
    sources = ['| Provider | Rule | Source |', '|---|---|---|']
    sources += [f"| {p['name']} | {p['review_rule']} | {p['review_source']} |" for p in order]
    fill(BENCH / 'SCORING.md', 'review-rules', '\n'.join(sources))
    print('wrote the results text and tables in README.md, and the review-rule table in SCORING.md')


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
