"""python score.py
One number per document: the time from the provider's API accepting the document to the result being back.
Upload time is left out, because it depends on the connection, not the provider.

Extraction: the attempts run.py saved in results/runs/ (status checked every second). Accepted is the moment the last
upload or submit request returned. Parsing: Benchmark 4's saved parse run (status checked every 5 seconds). Its runner
waits 5 seconds before each status check, so the job was accepted 5 seconds before the first check. Reducto finished
every parse job before that first check, so its parse times come from a re-run of the same documents with status checked
every second (results/reducto-parse-1s.json).

Writes results/extract.csv, results/parse.csv, results/data.js (for results/index.html) and the tables in README.md."""
import csv
from datetime import date
import json
from pathlib import Path
import re
import statistics

BENCH = Path(__file__).resolve().parents[1]
REPO = BENCH.parent
RESULTS = BENCH / 'results'
SCENARIO = json.loads((BENCH / 'data' / 'scenario.json').read_text())
PROVIDERS = {'extract': {'unsiloed': 'Unsiloed', 'extend': 'Extend', 'llama': 'LlamaExtract', 'reducto': 'Reducto'},
             'parse': {'unsiloed': 'Unsiloed', 'extend': 'Extend', 'llama': 'LlamaParse', 'reducto': 'Reducto'}}
B5_POLL = 5
EXTRACT_POLL = 1
FINE = {'reducto': json.loads((RESULTS / 'reducto-parse-1s.json').read_text())}  # parse re-timed at 1-second checks


def extract_rows():
    rows = []
    for p in PROVIDERS['extract']:
        for doc in SCENARIO['extract']['documents']:
            a = json.loads((RESULTS / 'runs' / p / f'{doc}-r1.attempt.json').read_text())
            posts = [e for e in a['requests'] if e['method'] == 'POST' and 'done_s' in e]
            row = {'provider': p, 'document': doc, 'outcome': a['outcome'], 'started_utc': a['started_utc'][:19],
                   'status_check_s': EXTRACT_POLL}
            if a['outcome'] == 'completed':
                row.update(accepted_s=posts[-1]['done_s'], result_s=a['wait_s'],
                           seconds=round(a['wait_s'] - posts[-1]['done_s'], 1))
            rows.append(row)
    return rows


def parse_rows():
    runs = REPO / SCENARIO['parse']['source'] / SCENARIO['parse']['run']
    rows = []
    for p in PROVIDERS['parse']:
        for doc in SCENARIO['parse']['documents']:
            if p in FINE:
                r = next(x for x in FINE[p] if x['document'] == doc)
                rows.append({'provider': p, 'document': doc, 'outcome': 'completed', 'started_utc': '',
                             'accepted_s': r['accepted_s'], 'result_s': r['result_s'], 'seconds': r['seconds'],
                             'status_check_s': 1})
                continue
            a = json.loads((runs / p / f'{doc}.attempt.json').read_text())
            polls = [e['at_s'] for e in a['events'] if e['stage'] == 'poll']
            row = {'provider': p, 'document': doc, 'outcome': a['outcome'], 'started_utc': a['started_utc'][:19],
                   'status_check_s': B5_POLL}
            if a['outcome'] == 'completed' and polls:
                accepted = polls[0] - B5_POLL
                row.update(accepted_s=round(accepted, 2), result_s=a['elapsed_s'],
                           seconds=round(a['elapsed_s'] - accepted, 1))
            rows.append(row)
    return rows


def s(x):
    return f'{x:.0f}s' if x >= 10 else f'{x:.1f}s'


def table(rows, kind):
    docs = SCENARIO[kind]['documents']
    names = PROVIDERS[kind]
    by = {(r['provider'], r['document']): r for r in rows}
    head = '| Provider | Median | Fastest | Slowest | Failed |\n|---|---|---|---|---|'
    lines, detail = [head], ['| Document | ' + ' | '.join(names.values()) + ' |', '|---' * (len(names) + 1) + '|']
    for p, name in sorted(names.items(), key=lambda kv: statistics.median(
            [by[(kv[0], d)]['seconds'] for d in docs if 'seconds' in by[(kv[0], d)]] or [1e9])):
        xs = [by[(p, d)]['seconds'] for d in docs if 'seconds' in by[(p, d)]]
        failed = len(docs) - len(xs)
        lines.append(f'| {name} | {s(statistics.median(xs))} | {s(min(xs))} | {s(max(xs))} | {failed} of {len(docs)} |'
                     if xs else f'| {name} | – | – | – | {failed} of {len(docs)} |')
    for d in docs:
        cells = [s(by[(p, d)]['seconds']) if 'seconds' in by[(p, d)] else by[(p, d)]['outcome'] for p in names]
        detail.append(f'| {d} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines), '\n'.join(detail)


def page_data(rows, kind):
    """Per provider, fastest median first: the median, range and every document's time, for results/index.html."""
    out = []
    for p, name in PROVIDERS[kind].items():
        mine = [r for r in rows if r['provider'] == p]
        xs = [r['seconds'] for r in mine if 'seconds' in r]
        out.append({'name': name, 'documents': len(mine), 'completed': len(xs),
                    'median_s': statistics.median(xs) if xs else None, 'min_s': min(xs, default=None),
                    'max_s': max(xs, default=None), 'status_check_s': mine[0]['status_check_s'],
                    'times': {r['document']: r.get('seconds') for r in mine}})
    out.sort(key=lambda s: s['median_s'] if s['median_s'] is not None else 1e9)
    manifest = {m['id']: m for m in json.loads((REPO / SCENARIO[kind]['source'] / 'data' / 'manifest.json').read_text())}
    docs = [{'id': d, 'pages': manifest[d]['pages'], 'damage': manifest[d].get('damage') or 'clean',
             'type': manifest[d].get('type')} for d in SCENARIO[kind]['documents']]
    return {'documents': docs, 'providers': out}


def replace_block(text, name, body):
    return re.sub(rf'(<!-- table:{name} -->\n).*?(<!-- /table:{name} -->)', lambda m: m[1] + body + '\n' + m[2], text, flags=re.S)


def main():
    readme = BENCH / 'README.md'
    text = readme.read_text()
    data = {'built': date.today().isoformat()}
    for kind, rows in (('extract', extract_rows()), ('parse', parse_rows())):
        with open(RESULTS / f'{kind}.csv', 'w', newline='') as f:
            w = csv.DictWriter(f, ['provider', 'document', 'outcome', 'started_utc', 'status_check_s', 'accepted_s', 'result_s', 'seconds'])
            w.writeheader()
            w.writerows(rows)
        summary, detail = table(rows, kind)
        text = replace_block(replace_block(text, kind, summary), f'{kind}-documents', detail)
        print(kind, '\n' + summary + '\n' + detail + '\n')
        data[kind] = page_data(rows, kind)
    readme.write_text(text)
    (RESULTS / 'data.js').write_text('window.RESULTS = ' + json.dumps(data, indent=1) + ';\n')


if __name__ == '__main__':
    main()
