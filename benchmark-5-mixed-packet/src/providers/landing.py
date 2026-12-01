"""LandingAI ADE: a Parse Job, then one Split call on the parsed Markdown.

Method, and where LandingAI's docs say to do it that way:

- Endpoint. Split, not Classify. Split "separates a parsed document into classified sub-documents, such as each bank
  statement and pay stub in a batch. Use when one file contains several documents" (docs.landing.ai/dpt3/overview).
  Classify labels each page but returns no documents, so two pay stubs in a row would come back as one run of pages.
- Two calls. Split "takes the `markdown` returned by the Parse API", so the packet is parsed first
  (docs.landing.ai/dpt3/split). Parse runs as a Parse Job with DPT-3 Pro, the default model and the one for scanned
  documents (/dpt3/parse-models), on the `standard` tier, the default for jobs (/dpt3/sync-async). The Markdown is
  passed on exactly as returned: Split "finds page boundaries from the `<!-- PAGE BREAK -->` markers".
- Split Types. One per taxonomy type: `name` is the type's label, `description` its description. Split takes "up
  to 19 Split Types in one API call". A claim file has 17 types, so all are sent, `other` included. A loan file has
  20, one too many, so `other` is left out there: Split has its own catch-all, "If the API cannot determine which
  Split Type a page belongs to, it classifies the page as `uncategorized`". segments() maps `uncategorized` to
  `other` for both.
- Identifier on every type. "When your document contains multiple instances of the same Split Type, use an
  Identifier to specify what makes each instance unique... The API creates a separate split for each unique value".
  The taxonomy doesn't say which types repeat, and any can, so every type gets the same identifier.
- Limits. "Each request accepts up to 4 MiB of Markdown and up to 400 pages"; the packets are 28 to 34 pages.

Response (docs.landing.ai/dpt3/split-response): `splits[]`, each {classification, identifier, pages (0-indexed),
markdowns}. Each split is scored as one document. Split returns no confidence, so `confidence` is None."""
import json
import os
import time

import requests

from ._common import poll

NAME = 'LandingAI'
METHOD = 'Two calls: a Parse Job, then Split on its Markdown, one Split Type per type with an identifier'
METHOD_SOURCE = ('docs.landing.ai/dpt3/split (Split Rules, identifiers, 19 Split Types, `uncategorized`); '
                 'docs.landing.ai/dpt3/overview ("Use when one file contains several documents")')
BASE = 'https://api.ade.landing.ai'
PARSE = {'model': 'dpt-3-pro-latest', 'service_tier': 'standard'}
MAX_TYPES = 19  # "up to 19 Split Types in one API call"

IDENTIFIER = ('What tells this document apart from another of the same type next to it: the date, period or tax year '
              'it covers, its account, policy, claim or report number, and the person or company it is about')


def config_for(taxonomy):
    types = taxonomy['types']
    if len(types) > MAX_TYPES:  # one too many: leave out our catch-all and rely on Split's own, `uncategorized`
        types = [t for t in types if t['id'] != 'other']
    return {'parse': PARSE,
            'split_class': [{'name': t['label'], 'description': t['description'], 'identifier': IDENTIFIER} for t in types],
            # not sent: how segments() turns a Split Type name back into a type id
            'type_of_name': {**{t['label']: t['id'] for t in types}, 'uncategorized': 'other'}}


def _send(method, url, **kw):
    """One request. A 429 (rate limit) is retried with a growing wait, as the rate-limits page says to."""
    for wait in (5, 10, 20, 40, 80, None):
        for f in (kw.get('files') or {}).values():
            if hasattr(f[1], 'seek'):
                f[1].seek(0)
        r = getattr(requests, method)(url, **kw)
        if r.status_code != 429 or wait is None:
            break
        time.sleep(wait)
    if r.status_code >= 400:
        raise RuntimeError(f'HTTP {r.status_code} from {url}: {r.text[:300]}')
    return r.json()


def run(pdf_path, config):
    h = {'Authorization': f"Bearer {os.environ['LANDING_AI_API_KEY']}"}
    with open(pdf_path, 'rb') as f:
        jid = _send('post', f'{BASE}/v2/parse/jobs', headers=h, files={'document': (pdf_path.name, f, 'application/pdf')},
                    data=config['parse'], timeout=300)['job_id']
    job = poll(lambda: _send('get', f'{BASE}/v2/parse/jobs/{jid}', headers=h, timeout=120),
               lambda d: d.get('status') == 'completed', lambda d: d.get('status') in ('failed', 'cancelled'))
    split = _send('post', f'{BASE}/v1/split', headers=h, timeout=600,
                  files={'markdown': ('packet.md', job['result']['markdown'].encode(), 'text/markdown')},
                  data={'split_class': json.dumps(config['split_class'])})
    return {'parse': job, 'split': split}


def segments(raw, config):
    type_of = config['type_of_name']
    return [{'pages': [int(p) + 1 for p in s['pages']], 'type': type_of.get(s['classification']), 'confidence': None,
             'identifier': s.get('identifier')}
            for s in raw['split']['splits'] if s.get('pages')]
