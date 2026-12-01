"""python run_parse.py [providers...] [--docs id ...]
Times parsing: sends each parsing document in data/scenario.json through Benchmark 4's provider adapters, unchanged,
and records how long each takes. Saves, in results/runs/<provider>/:
    <id>-r1.json          the raw final response, as Benchmark 4 saves it
    <id>-r1.attempt.json  start time, outcome, the wait and every request (stage, start, end, status)
It runs the same way as run.py times extraction: one document at a time per provider (providers run side by side, each
working through the documents in the same order), status checked every second, and a hard stop at 600s. Each attempt
uploads a byte-unique copy of the PDF (fresh.py), so no provider can answer from a cache.
Finished attempts are kept, so a run never overwrites earlier results."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import requests

from fresh import fresh_copy

BENCH = Path(__file__).resolve().parents[1]
REPO = BENCH.parent
B4 = REPO / 'benchmark-4-support-assistant'
SCENARIO = json.loads((BENCH / 'data' / 'scenario.json').read_text())
RUNS = BENCH / 'results' / 'runs'
POLL_EVERY = 1

sys.path.insert(0, str(B4 / 'src'))
spec = importlib.util.spec_from_file_location('b4run', B4 / 'src' / 'run.py')
b4run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b4run)  # Benchmark 4's runner: its request wrapper, deadline and .env loading
b4run.POLL = POLL_EVERY


class TimedCall(b4run.Call):
    """Benchmark 4's request wrapper, also recording when each request returned."""

    def __call__(self, stage, method, url, **kw):
        try:
            return super().__call__(stage, method, url, **kw)
        finally:
            self.events[-1]['done_s'] = round(time.monotonic() - self.start, 2)


def run_one(name, provider, doc, token):
    out = RUNS / name
    raw_path, attempt_path = out / f'{doc}-r1.json', out / f'{doc}-r1.attempt.json'
    if attempt_path.exists():
        print(name, doc, 'already saved, skipped', flush=True)
        return
    record = {'kind': 'parse', 'provider': name, 'document': doc, 'configuration': provider.CONFIG,
              'started_utc': datetime.now(timezone.utc).isoformat(), 'poll_every_s': POLL_EVERY}
    pdf, record['upload_nonce'] = fresh_copy(B4 / 'data' / 'documents' / f'{doc}.pdf')  # never a cached upload
    with requests.Session() as session:
        call = TimedCall(session, provider.headers(token))
        try:
            raw = provider.parse(call, pdf)
            b4run.save(raw_path, raw)
            record['outcome'] = 'completed'
        except (requests.Timeout, TimeoutError):
            record['outcome'] = 'timed_out'
        except Exception as e:  # anything else is a failed attempt, counted in the denominator
            record.update(outcome='failed', error=f'{type(e).__name__}: {str(e)[:300]}')
        record.update(wait_s=round(time.monotonic() - call.start, 2), events=call.events)
    attempt_path.write_text(json.dumps(record, indent=1) + '\n')
    print(name, doc, record['outcome'], record['wait_s'], flush=True)


def run_provider(name, docs):
    provider = importlib.import_module(f'providers.{name}')
    if hasattr(provider, 'sleep'):  # an adapter that waits between its own status checks: every second here
        provider.sleep = lambda _seconds: time.sleep(POLL_EVERY)
    token = os.getenv(provider.KEY)
    if not token:
        raise SystemExit(f'{provider.KEY} is not set (.env at the repository root)')
    (RUNS / name).mkdir(parents=True, exist_ok=True)
    for doc in docs:
        run_one(name, provider, doc, token)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('providers', nargs='*', default=sorted(p.stem for p in (B4 / 'src' / 'providers').glob('[!_]*.py')),
                    help='default: every Benchmark 4 adapter')
    ap.add_argument('--docs', nargs='*')
    args = ap.parse_args()
    docs = args.docs or SCENARIO['parse']['documents']
    with ThreadPoolExecutor(max_workers=len(args.providers)) as pool:
        list(pool.map(lambda p: run_provider(p, docs), args.providers))


if __name__ == '__main__':
    main()
