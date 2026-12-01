"""python score.py
One number per document: the time from the provider's API accepting the document to the result being back.
Upload time is left out, because it depends on the connection, not the provider.

Extraction: the attempts run.py saved in results/runs/. Parsing: the attempts run_parse.py saved there. Both run one
document at a time per provider and check status every second. Accepted is the moment the last upload or submit
request returned, before the first status check.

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


def providers(kind):
    """{id: display name} for every provider with a folder in results/runs/ and an adapter in the benchmark this kind
    of run goes through. The name is the adapter's NAME."""
    adapters = REPO / SCENARIO[kind]['source'] / 'src' / 'providers'
    return {p.name: re.search(r"^NAME = '(.+)'", (adapters / f'{p.name}.py').read_text(), re.M)[1]
            for p in sorted((RESULTS / 'runs').iterdir()) if (adapters / f'{p.name}.py').exists()}


PROVIDERS = {kind: providers(kind) for kind in ('extract', 'parse')}
POLL = 1

def extract_rows():
    rows = []
    for p in PROVIDERS['extract']:
        for doc in SCENARIO['extract']['documents']:
            path = RESULTS / 'runs' / p / f'{doc}-r1.attempt.json'
            if not path.exists():  # not timed (our account for this provider ran out of credit): left out, not a failure
                rows.append({'provider': p, 'document': doc, 'outcome': 'not_run', 'started_utc': '', 'status_check_s': POLL})
                continue
            a = json.loads(path.read_text())
            # accepted: the last upload or submit request before the first status check. A provider whose method takes
            # more calls after that (a second job, a follow-up request) has them counted in the wait.
            first_check = next((i for i, e in enumerate(a['requests']) if e['method'] == 'GET'), len(a['requests']))
            posts = [e for e in a['requests'][:first_check] if e['method'] == 'POST' and 'done_s' in e]
            row = {'provider': p, 'document': doc, 'outcome': a['outcome'], 'started_utc': a['started_utc'][:19],
                   'status_check_s': POLL}
            if a['outcome'] == 'completed':
                row.update(accepted_s=posts[-1]['done_s'], result_s=a['wait_s'],
                           seconds=round(a['wait_s'] - posts[-1]['done_s'], 1))
            rows.append(row)
    return rows


def parse_rows():
    rows = []
    for p in PROVIDERS['parse']:
        for doc in SCENARIO['parse']['documents']:
            path = RESULTS / 'runs' / p / f'{doc}-r1.attempt.json'
            if not path.exists():  # not timed (our account for this provider ran out of credit): left out, not a failure
                rows.append({'provider': p, 'document': doc, 'outcome': 'not_run', 'started_utc': '', 'status_check_s': POLL})
                continue
            a = json.loads(path.read_text())
            sent = [e for e in a['events'] if e['stage'] in ('upload', 'submit') and 'done_s' in e]
            row = {'provider': p, 'document': doc, 'outcome': a['outcome'], 'started_utc': a['started_utc'][:19],
                   'status_check_s': POLL}
            if a['outcome'] == 'completed':
                row.update(accepted_s=sent[-1]['done_s'], result_s=a['wait_s'],
                           seconds=round(a['wait_s'] - sent[-1]['done_s'], 1))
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
        timed = [d for d in docs if by[(p, d)]['outcome'] != 'not_run']
        failed = len(timed) - len(xs)
        lines.append(f'| {name} | {s(statistics.median(xs))} | {s(min(xs))} | {s(max(xs))} | {failed} of {len(timed)} |'
                     if xs else f'| {name} | – | – | – | {failed} of {len(timed)} |')
    for d in docs:
        cells = [s(by[(p, d)]['seconds']) if 'seconds' in by[(p, d)] else by[(p, d)]['outcome'].replace('_', ' ') for p in names]
        detail.append(f'| {d} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines), '\n'.join(detail)


def page_data(rows, kind):
    """Per provider, fastest median first: the median, range and every document's time, for results/index.html."""
    out = []
    for p, name in PROVIDERS[kind].items():
        mine = [r for r in rows if r['provider'] == p]
        xs = [r['seconds'] for r in mine if 'seconds' in r]
        out.append({'name': name, 'documents': sum(r['outcome'] != 'not_run' for r in mine), 'completed': len(xs),
                    'not_run': [r['document'] for r in mine if r['outcome'] == 'not_run'],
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
