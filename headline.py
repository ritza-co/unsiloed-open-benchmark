"""python headline.py
Writes the "Results at a glance" table in README.md from each benchmark's results/data.js, so the headline numbers
always match the results pages. Run it after any benchmark's charts.py or score.py."""
import json
from pathlib import Path
import re

REPO = Path(__file__).resolve().parent
ORDER = []  # the table's columns, set in main() from the results: Unsiloed, then every other provider by name
NAME = {'LlamaExtract': 'LlamaIndex', 'LlamaParse': 'LlamaIndex', 'LlamaSplit': 'LlamaIndex'}  # one company, a product per task


def data(folder):
    text = (REPO / folder / 'results' / 'data.js').read_text()
    return json.loads(text.split('=', 1)[1].rstrip().rstrip(';'))


def row(label, note, values, more=''):
    return f"| {label} | {note} | " + ' | '.join(values.get(n, 'not run') for n in ORDER) + f' | {more} |'


def link(folder, anchor, text):
    return f'[**{text} →**]({folder}/README.md#{anchor})'


def seconds(x):
    if x is None:  # not timed
        return 'not run'
    return f'{x:.0f}s' if x >= 10 else f'{x:.1f}s'


def main():
    b1 = {NAME.get(p['name'], p['name']): p for p in data('benchmark-1-scanned-docs-to-db')['providers']}
    b2 = {NAME.get(p['name'], p['name']): p for p in data('benchmark-2-review-screen')['providers']}
    b3 = data('benchmark-3-customer-waiting')
    b4d = data('benchmark-4-support-assistant')
    b4 = {NAME.get(s['name'], s['name']): s for s in b4d['sources'] if not s['reference']}
    speed = lambda kind: {NAME.get(p['name'], p['name']): seconds(p['median_s']) for p in b3[kind]['providers']}
    spread = lambda s, k: (lambda v: f' ({min(v)} to {max(v)})' if len(v) > 1 and min(v) != max(v) else '')([r[k] for r in s['runs']])
    b5d = data('benchmark-5-mixed-packet')
    b5 = {NAME.get(p['name'], p['name']): p for p in b5d['providers']}
    values = next(iter(b1.values()))['values']
    names = set(b1) | set(b2) | set(b4) | set(b5) | set(speed('extract')) | set(speed('parse'))
    ORDER[:] = sorted(names, key=lambda n: (n != 'Unsiloed', n.lower()))
    lines = ['| Benchmark | Headline | ' + ' | '.join(ORDER) + ' | Full results |', '|---|---|' + '---|' * len(ORDER) + '---|',
             row('**1. Confidence scores**',
                 f'Wrong values that reached the database, of {values:,} (fewer is better)',
                 {n: str(p['through_total']) for n, p in b1.items()},
                 link('benchmark-1-scanned-docs-to-db', '1-results', 'Which errors got in, by type, and how each score holds up at the same review workload')),
             row('', "Share of each provider's errors its review setting caught",
                 {n: f"{100 * p['outcomes']['flag_wrong'] / max(1, p['accuracy']['wrong']):.0f}%" for n, p in b1.items()}),
             row('', 'Values sent to a person to review',
                 {n: f"{100 - p['automated_pct']:.1f}%" if p['signal'] and not p['signal'].startswith('none') else 'no confidence score'
                  for n, p in b1.items()}),
             row('**2. Traceability**', 'Values whose highlight shows the value',
                 {n: f"{100 * p['outcomes']['usable'] / p['scored']:.1f}%" for n, p in b2.items()},
                 link('benchmark-2-review-screen', '1-results', 'What the reviewer sees when a highlight misses, with examples')),
             row('**3. Processing speed**', 'Median time to extract a document', speed('extract'),
                 link('benchmark-3-customer-waiting', 'results', 'Fastest, slowest and every document\'s time')),
             row('', 'Median time to parse a document', speed('parse')),
             row('**4. Parsing for AI assistants**',
                 f"Wrong answers, of {b4d['questions']} questions (fewer is better; range over {b4d['reader_runs']} reader runs)",
                 {n: f"{s['answers']['wrong']}{spread(s, 'wrong')}" for n, s in b4.items()},
                 link('benchmark-4-support-assistant', '1-results', 'Which page layouts cause the misses')),
             row('', 'Questions left unanswered (fewer is better)', {n: str(s['answers']['not_answered']) for n, s in b4.items()}),
             row('', 'Questions answered correctly', {n: f"{100 * s['answers']['correct'] / b4d['questions']:.1f}%" for n, s in b4.items()}),
             row('**5. Packet splitting**', f"Pages sent to the right document type, of {b5d['scored_pages']}",
                 {n: f"{100 * (b5d['scored_pages'] - p['wrong_schema']) / b5d['scored_pages']:.1f}%" for n, p in b5.items()},
                 link('benchmark-5-mixed-packet', '1-results', 'Every misrouted page and what made it hard'))]
    readme = REPO / 'README.md'
    text = readme.read_text()
    text = re.sub(r'(<!-- table:headline -->\n).*?(<!-- /table:headline -->)', lambda m: m[1] + '\n'.join(lines) + '\n' + m[2], text, flags=re.S)
    readme.write_text(text)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
