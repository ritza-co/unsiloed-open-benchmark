"""python charts.py [--mockup]
Writes results/data.js, the numbers behind results/index.html, and the parts of README.md that come from the results
(the kinds of miss with their examples and the data appendix), between their <!-- table:... --> markers.
Run after score.py (and examples.py for the images).
--mockup gives every provider with an adapter Reducto's results, to see the full page before the other runs exist;
the page labels itself as a mockup."""
import csv
import importlib
import json
import sys
from collections import Counter, defaultdict
from datetime import date

from common import BENCH, RESULTS, Dataset
from score import LOOSE_WORDS, OUTCOMES

ORDER = ('unsiloed', 'extend', 'llama', 'reducto')  # display order when providers tie
MEANING = {
    'usable': f'The highlight covers the value and shows at most {LOOSE_WORDS} other words.',
    'next_row': 'The highlight is on the same field in the row above or below.',
    'same_line_other_column': 'The highlight is on other text along the value\'s line.',
    'other_copy': 'The highlight is on the same text printed for another field or row.',
    'elsewhere_on_page': 'The highlight is somewhere else on the value\'s page.',
    'another_page': 'Every highlight is on a different page.',
    'no_box': 'The value came back with no highlight.',
    'loose': f'The highlight covers the value but takes in more than {LOOSE_WORDS} other words.',
    'not_returned': 'No value or highlight came back.',
}


def main():
    mockup = '--mockup' in sys.argv
    by_provider = defaultdict(list)
    for row in csv.DictReader(open(RESULTS / 'results.csv', newline='')):
        by_provider[row['provider']].append(row)
    if mockup:
        ids = [p for p in ORDER if (RESULTS.parent / 'src' / 'providers' / f'{p}.py').exists()]
        by_provider = {p: by_provider['reducto'] for p in ids}
    total = len(Dataset().docs)
    providers = []
    for pid in sorted(by_provider, key=lambda p: ORDER.index(p) if p in ORDER else len(ORDER)):
        rows = by_provider[pid]
        counts = Counter(r['outcome'] for r in rows)
        mod = importlib.import_module(f'providers.{pid}')
        providers.append({
            'id': pid, 'name': mod.NAME, 'boxes': getattr(mod, 'BOXES', ''),
            'docs': len({r['doc'] for r in rows}),
            'incomplete': len({r['doc'] for r in rows}) < total,  # run not finished: shown as incomplete on the page
            'values': len(rows), 'scored': len(rows) - counts['not_returned'],
            'outcomes': {o: counts[o] for o in OUTCOMES},
        })
    examples = {o: f'examples/{o}.png' for o in OUTCOMES if (RESULTS / 'examples' / f'{o}.png').exists()}
    data = {
        'built': date.today().isoformat(), 'mockup': mockup,
        'docs': total,
        'outcomes': [{'key': o, 'label': label, 'group': group, 'meaning': MEANING[o], 'example': examples.get(o)}
                     for o, (label, group) in OUTCOMES.items()],
        'providers': providers,
    }
    (RESULTS / 'data.js').write_text('window.RESULTS = ' + json.dumps(data, indent=1) + ';\n')
    print(f"wrote {RESULTS / 'data.js'}: {len(providers)} providers{' (mockup: all Reducto)' if mockup else ''}")
    if not mockup:
        write_readme(data)


def fill(path, key, text):
    """Replace the text between <!-- table:key --> and <!-- /table:key --> in a markdown file."""
    s = path.read_text()
    start, end = f'<!-- table:{key} -->', f'<!-- /table:{key} -->'
    i, j = s.index(start) + len(start), s.index(end)
    path.write_text(s[:i] + '\n' + text + '\n' + s[j:])


# the two kinds of miss, worded as on the results page
KINDS = (('misleading', 'Misleading: the highlight is on a different value',
          'The highlight lands on something that looks like the answer. A reviewer checking quickly may confirm the wrong value.'),
         ('slow', 'Slow: the reviewer has to go looking',
          "The highlight is vague, far away or missing. The reviewer isn't misled, but has to find the value themselves."))


def write_readme(data):
    """The README's results blocks, the same as on the results page."""
    outs, P = data['outcomes'], data['providers']
    keys = lambda g: [o['key'] for o in outs if o['group'] == g]
    total = lambda p, ks: sum(p['outcomes'][k] for k in ks)
    MIS, SLOW = keys('misleading'), keys('slow')

    # the kinds of miss, each type with its example crop where one exists
    lines = []
    for group, title, text in KINDS:
        lines += [f'**{title}.** {text}', '']
        for o in (o for o in outs if o['group'] == group):
            if o['example']:
                lines += [f"![{o['label']}: {o['meaning']}](results/{o['example']})", '']
            lines += [f"**{o['label']}.** {o['meaning']}", '']
    fill(BENCH / 'README.md', 'kinds', '\n'.join(lines).rstrip())

    # the data appendix: best usable share first, as on the page
    order = sorted(P, key=lambda p: -p['outcomes']['usable'] / max(1, p['scored']))
    # each group's total first, its types indented under it
    head = ['Outcome', *(p['name'] for p in order)]
    rows = []
    cell = lambda p, ks: f"{total(p, ks):,} ({100 * total(p, ks) / max(1, p['scored']):.1f}%)"
    rows.append(['**Usable**', *(f'**{cell(p, ["usable"])}**' for p in order)])
    for label, ks in (('Misleading', MIS), ('Slow', SLOW)):
        rows.append([f'**{label}, total**', *(f'**{cell(p, ks)}**' for p in order)])
        rows += [[f"↳ {o['label']}", *(cell(p, [o['key']]) for p in order)] for o in outs if o['key'] in ks]
    rows.append(['Values scored', *(f"{p['scored']:,}" for p in order)])
    rows.append(['Not returned', *(f"{p['outcomes']['not_returned']:,}" for p in order)])
    table = '\n'.join(['| ' + ' | '.join(r) + ' |' for r in [head]] + ['|' + '---|' * len(head)]
                      + ['| ' + ' | '.join(r) + ' |' for r in rows])
    sources = '\n'.join(f"- **{p['name']}**: `{p['boxes']}`" for p in order)
    fill(BENCH / 'README.md', 'appendix', '\n\n'.join([
        f"business-documents-v1 · results compiled {data['built']} · {data['docs']} documents",
        '**Outcomes.** Each cell shows the number of values and its share of the values scored.', table,
        "**Where each provider's boxes come from**", sources]))
    print('wrote the results blocks in README.md')


if __name__ == '__main__':
    main()
