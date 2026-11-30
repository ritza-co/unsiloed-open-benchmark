"""python run.py <provider> [doc ids...] [--pilot] [--workers N]
Sends documents to one provider and saves, in results/runs/<provider>/:
    <id>.json           the raw final response (signed query strings cut from download links: they carry credentials)
    <id>.pages.json     the returned text per page, as read by the adapter's pages()
    <id>.attempt.json   the exact configuration sent, the PDF digest, timings and the outcome
Documents that already have a response are skipped, so a run never overwrites earlier results.
With no ids it runs every document (or the pilot documents with --pilot)."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import importlib
import json
from pathlib import Path
import re
from time import monotonic, sleep

from dotenv import load_dotenv
import os
import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
RUNS = ROOT / 'results' / 'runs'
SIGNED_URL = re.compile(r'(https?://[^\s"<>?]+)\?([^\s"<>]+)', re.I)
SIGNATURE = re.compile(r'(?:^|&)(?:x-amz-[\w-]+|x-goog-[\w-]+|awsaccesskeyid|signature|sig|token)=', re.I)
POLL, TIMEOUT = 5, 600
for env in (ROOT / '.env', ROOT.parent / '.env', ROOT.parents[1] / '.env'):  # benchmark, repository, workspace
    load_dotenv(env)


def save(path, value):
    text = json.dumps(value, ensure_ascii=False, indent=1)
    text = SIGNED_URL.sub(lambda m: m[1] if SIGNATURE.search(m[2]) else m[0], text)
    path.write_text(text + '\n')


class Call:
    """Authenticated requests with a deadline; keeps a timing for every request."""

    def __init__(self, session, headers):
        self.session, self.headers, self.events = session, headers, []
        self.start = monotonic()

    def __call__(self, stage, method, url, *, authenticated=True, **kw):
        left = TIMEOUT - (monotonic() - self.start)
        if left <= 0:
            raise TimeoutError('deadline passed')
        event = {'stage': stage, 'at_s': round(monotonic() - self.start, 2)}
        self.events.append(event)
        r = self.session.request(method, url, headers=self.headers if authenticated else {}, timeout=min(90, left), **kw)
        event['http_status'] = r.status_code
        r.raise_for_status()
        return r.json()

    def poll(self, url, done, failed):
        while True:
            sleep(POLL)
            data = self('poll', 'GET', url)
            if data['status'] == done:
                return data
            if data['status'] in failed:
                raise RuntimeError(f"job ended {data['status']}")


def run_one(name, provider, doc, token):
    out = RUNS / name
    pdf = DATA / 'documents' / f"{doc['id']}.pdf"
    digest = sha256(pdf.read_bytes()).hexdigest()
    if digest != doc['sha256']:
        raise SystemExit(f"{doc['id']}: PDF does not match the manifest")
    record = {'provider': name, 'document': doc['id'], 'pdf_sha256': digest, 'configuration': provider.CONFIG,
              'settings_source': provider.SETTINGS_SOURCE, 'started_utc': datetime.now(timezone.utc).isoformat()}
    with requests.Session() as session:
        call = Call(session, provider.headers(token))
        try:
            raw = provider.parse(call, pdf)
            save(out / f"{doc['id']}.json", raw)
            pages = defaultdict(list)
            for page, text in provider.pages(raw):
                if not isinstance(page, int) or not 1 <= page <= doc['pages']:
                    raise ValueError(f'page {page} outside the document')
                if isinstance(text, str) and text.strip():
                    pages[page].append(text)
            save(out / f"{doc['id']}.pages.json", [{'page': p, 'text': '\n\n'.join(pages[p])} for p in sorted(pages)])
            record['outcome'] = 'completed'
        except (requests.Timeout, TimeoutError):
            record['outcome'] = 'timed_out'
        except (ValueError, KeyError, TypeError, RuntimeError, requests.RequestException) as e:
            record.update(outcome='failed', error=f'{type(e).__name__}: {str(e)[:300]}')
        record.update(elapsed_s=round(monotonic() - call.start, 2), events=call.events)
    save(out / f"{doc['id']}.attempt.json", record)
    print(name, doc['id'], record['outcome'], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('provider')
    ap.add_argument('ids', nargs='*')
    ap.add_argument('--pilot', action='store_true')
    ap.add_argument('--workers', type=int, default=3)
    args = ap.parse_args()
    provider = importlib.import_module(f'providers.{args.provider}')
    manifest = {m['id']: m for m in json.loads((DATA / 'manifest.json').read_text())}
    ids = args.ids or [i for i, m in manifest.items() if m['pilot'] or not args.pilot]
    unknown = set(ids) - manifest.keys()
    if unknown:
        raise SystemExit(f'unknown documents: {sorted(unknown)}')
    token = os.getenv(provider.KEY)
    if not token:
        raise SystemExit(f'{provider.KEY} is not set (.env at the repository root)')
    (RUNS / args.provider).mkdir(parents=True, exist_ok=True)
    todo = [manifest[i] for i in ids if not (RUNS / args.provider / f'{i}.json').exists()]
    for i in set(ids) - {d['id'] for d in todo}:
        print(args.provider, i, 'already saved, skipped')
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda d: run_one(args.provider, provider, d, token), todo))


if __name__ == '__main__':
    main()
