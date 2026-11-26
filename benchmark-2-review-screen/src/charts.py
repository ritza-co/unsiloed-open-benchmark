"""python charts.py [--mockup]
Writes results/data.js, the numbers behind results/index.html. Run after score.py (and examples.py for the images).
--mockup gives every provider with an adapter Reducto's results, to see the full page before the other runs exist;
the page labels itself as a mockup."""
import csv
import importlib
import json
import sys
from collections import Counter, defaultdict
from datetime import date

from common import RESULTS, Dataset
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


if __name__ == '__main__':
    main()
