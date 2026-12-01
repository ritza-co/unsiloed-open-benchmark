"""python run.py [providers...] [--docs id ...] [--repeat N]
Times the application form: sends each signup document in data/scenario.json through Benchmark 1's provider adapters,
unchanged, the way the form would, and records how long the customer waits. Saves, in results/runs/<provider>/:
    <id>-r<n>.json          the raw final response, as Benchmark 1 saves it
    <id>-r<n>.attempt.json  start time, outcome, the customer's wait and every HTTP request (stage, time, status)

The scenario fixes how it runs (README, "How it runs"): one customer at a time per provider (providers run side by side,
each working through the documents one after another, in the same order), status checked every second, and a hard stop
at 600s. Retries an adapter makes itself, such as Unsiloed's on HTTP 429, are in the request log and in the wait.
Each attempt uploads a byte-unique copy of the PDF (fresh.py), so no provider can answer from a cache.
Finished attempts are kept, so a run never overwrites earlier results."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import functools
import importlib
import json
from pathlib import Path
import sys
from time import monotonic

from dotenv import load_dotenv
import requests

from fresh import fresh_copy

BENCH = Path(__file__).resolve().parents[1]
REPO = BENCH.parent
B1 = REPO / 'benchmark-1-scanned-docs-to-db'
SCENARIO = json.loads((BENCH / 'data' / 'scenario.json').read_text())
RUNS = BENCH / 'results' / 'runs'
POLL_EVERY, HARD_STOP = 1, 600
sys.path.insert(0, str(B1 / 'src'))
for env in (BENCH / '.env', REPO / '.env', REPO.parent / '.env'):
    load_dotenv(env)


class TimedRequests:
    """Stands in for the requests module inside one adapter and logs every call against the attempt's clock."""

    def __init__(self):
        self.events, self.start = [], monotonic()

    def __getattr__(self, name):
        return getattr(requests, name)  # exceptions and anything else the adapter uses

    def _call(self, method, url, **kw):
        event = {'method': method.upper(), 'url': url.split('?')[0], 'at_s': round(monotonic() - self.start, 2)}
        self.events.append(event)
        left = HARD_STOP - (monotonic() - self.start)
        if left <= 0:
            raise TimeoutError('hard stop passed')
        kw['timeout'] = min(kw.get('timeout', left), left)
        try:
            r = requests.request(method, url, **kw)
        except requests.RequestException as e:
            event['error'] = type(e).__name__
            raise
        event.update(http_status=r.status_code, done_s=round(monotonic() - self.start, 2))
        return r

    def post(self, url, **kw):
        return self._call('post', url, **kw)

    def get(self, url, **kw):
        return self._call('get', url, **kw)


def run_one(name, mod, doc, schema, n):
    out = RUNS / name
    raw_path, attempt_path = out / f'{doc}-r{n}.json', out / f'{doc}-r{n}.attempt.json'
    if attempt_path.exists():
        print(name, doc, f'r{n}', 'already saved, skipped', flush=True)
        return
    timed = TimedRequests()
    mod.requests = timed  # the adapter's own module-level name
    record = {'provider': name, 'document': doc, 'repeat': n, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'poll_every_s': POLL_EVERY}
    pdf, record['upload_nonce'] = fresh_copy(B1 / 'data' / 'documents' / f'{doc}.pdf')  # never a cached upload
    timed.start = monotonic()  # the clock starts when the customer's upload does
    try:
        raw = mod.run(pdf, schema)
        raw_path.write_text(json.dumps(raw, indent=1, default=str))
        record['outcome'] = 'completed'
    except (requests.Timeout, TimeoutError):
        record['outcome'] = 'timed_out'
    except Exception as e:  # anything else is a failed attempt, counted in the denominator
        record.update(outcome='failed', error=f'{type(e).__name__}: {str(e)[:300]}')
    record.update(wait_s=round(monotonic() - timed.start, 2), requests=timed.events)
    attempt_path.write_text(json.dumps(record, indent=1) + '\n')
    print(name, doc, f'r{n}', record['outcome'], record['wait_s'], flush=True)


def run_provider(name, docs, repeat):
    mod = importlib.import_module(f'providers.{name}')
    common = importlib.import_module('providers._common')
    mod.poll = functools.partial(common.poll, every=POLL_EVERY)
    schemas = {p.stem: json.loads(p.read_text()) for p in (B1 / 'data' / 'schemas').glob('*.json')}
    manifest = {m['id']: m for m in json.loads((B1 / 'data' / 'manifest.json').read_text())}
    (RUNS / name).mkdir(parents=True, exist_ok=True)
    for n in range(1, repeat + 1):
        for doc in docs:
            target = {'type': manifest[doc]['type'], 'schema': schemas[manifest[doc]['type']]}
            run_one(name, mod, doc, mod.schema_for(target), n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('providers', nargs='*', default=sorted(p.stem for p in (B1 / 'src' / 'providers').glob('[!_]*.py')),
                    help='default: every Benchmark 1 adapter')
    ap.add_argument('--docs', nargs='*')
    ap.add_argument('--repeat', type=int, default=1)
    args = ap.parse_args()
    docs = args.docs or SCENARIO['extract']['documents']
    with ThreadPoolExecutor(max_workers=len(args.providers)) as pool:
        list(pool.map(lambda p: run_provider(p, docs, args.repeat), args.providers))


if __name__ == '__main__':
    main()
