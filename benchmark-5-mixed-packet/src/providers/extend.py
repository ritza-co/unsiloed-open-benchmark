"""Extend split_runs: one async split run that cuts the packet into typed sub-documents.

Method. Extend's Splitting product "takes a single file that bundles many documents and breaks it into separate,
typed sub-documents", naming "loan packages, claim files" as the use case (docs.extend.ai/splitting/overview). The
splitter assigns each sub-document one of the `splitClassifications` it is given, so the split and the label come
from the same call; no separate classify step is needed. Docs pages read (API version 2026-02-09, the current one):
    https://docs.extend.ai/splitting/overview
    https://docs.extend.ai/splitting/configuration
    https://docs.extend.ai/splitting/response-format
    https://docs.extend.ai/api-reference/endpoints/split/create-split-run   (POST /split_runs)
    https://docs.extend.ai/api-reference/endpoints/split/get-split-run      (GET /split_runs/{id})
    https://docs.extend.ai/general/async-processing
    https://docs.extend.ai/model-versioning/splitting/splitting-performance

Calls. POST /files/upload (multipart), then POST /split_runs with {'file': {'id'}, 'config'}, then GET
/split_runs/{id} until status is PROCESSED (or FAILED / CANCELLED). The async endpoint, not sync POST /split,
because sync has a 5-minute hard timeout and the docs say "for production workloads, always use async endpoints"
and that multi-page PDFs often exceed it (general/async-processing). Same base URL, version header and polling as
Benchmark 1's Extend adapter.

Configuration (an inline `config`, identical to a saved splitter per splitting/configuration):
- `splitClassifications`: one per taxonomy type, `id` and `type` both the type id (the docs' own examples use the
  same snake_case value for both), `description` "<label>: <description>" ("the description on each is your
  biggest lever on accuracy"). The taxonomy already has an `other` type, which satisfies the rule that "at least one
  classification must have the type "other""; `fax_cover_sheet` is sent like any other type.
- `identifierKey` on every classification, and `advancedOptions.strictIdentifierModeEnabled: true`. Strict
  identifier mode merges "adjacent candidate sub-documents that share the same type and the same extracted
  identifier", and is on by default from splitting_performance 1.6.2. Without an identifierKey the splitter makes up
  "a short descriptive identifier" itself, and the docs say to "define identifierKey on any classification you
  intend to merge by, so the identifier is a stable document-level value rather than a description". These packets
  often hold consecutive documents of one type (two pay stubs, three W-2s, monthly bank statements), so the key
  asks for the value that tells one such document from the next (period, tax year, account, person). Pages of
  one document then share an identifier and merge; separate documents of one type keep different identifiers and
  stay apart. Setting the mode explicitly pins the behaviour if the default version changes.
- `baseProcessor: splitting_performance`, the documented default ("highest accuracy"); `baseVersion` left out so
  the latest stable version is used. Parse options left at defaults: parse_performance "always use[s] OCR", which
  these image-only scans need.
- `pageOverlapEnabled` left at its default (false): a page in two splits would count against both documents.
- No `splitRules`: the taxonomy descriptions carry the business's rules; nothing is tuned to a packet.

Response (splitting/response-format): `output.splits[]`, in document order, each {id, classificationId, type,
startPage, endPage (1-based, inclusive), identifier, observation, fileId, name}. segments() reads
`classificationId` (the docs say to branch on it: "it's stable, unlike type") and expands startPage..endPage.
If a human reviewed the run, `output` is already the reviewed result.

Confidence. The splitter returns none: no per-split score appears in the response format or the API reference.
Extend's classifier does return `output.confidence` (classification/response-format), but running it on each
split's fileId would be a second labelling step the splitting docs don't prescribe, and its label could
disagree with the splitter's. Confidence is None.

Limits. No page or file-size limit is documented for splitting or upload (general/supported-file-types,
api-reference/endpoints/file/upload-file). Rate limits are per organisation (general/rate-limits); one run per
packet is far below them. The 5-minute sync timeout is avoided by using split_runs; _common.poll waits up to an
hour."""
import os

import requests

from ._common import poll

NAME = 'Extend'
METHOD = 'One async split run: split and classify with splitClassifications'
METHOD_SOURCE = ('docs.extend.ai/splitting/overview ("loan packages, claim files"); '
                 'docs.extend.ai/api-reference/endpoints/split/create-split-run')
BASE = 'https://api.extend.ai'
VERSION = '2026-02-09'

IDENTIFIER_KEY = ('The value that tells this document apart from another document of the same type next to it: '
                  'the period, statement date or tax year it covers, the account, policy, claim or report number, '
                  'and the person or company it is about.')


def config_for(taxonomy):
    classifications = [{'id': t['id'], 'type': t['id'], 'description': f"{t['label']}: {t['description']}",
                        'identifierKey': IDENTIFIER_KEY} for t in taxonomy['types']]
    return {'baseProcessor': 'splitting_performance',
            'splitClassifications': classifications,
            'advancedOptions': {'strictIdentifierModeEnabled': True}}


def run(pdf_path, config):
    h = {'Authorization': f"Bearer {os.environ['EXTEND_API_KEY']}", 'x-extend-api-version': VERSION}
    with open(pdf_path, 'rb') as f:
        r = requests.post(f'{BASE}/files/upload', headers=h, files={'file': (pdf_path.name, f, 'application/pdf')},
                          timeout=300)
    r.raise_for_status()
    r = requests.post(f'{BASE}/split_runs', headers=h, json={'file': {'id': r.json()['id']}, 'config': config},
                      timeout=300)
    r.raise_for_status()
    rid = r.json()['id']
    return poll(lambda: requests.get(f'{BASE}/split_runs/{rid}', headers=h, timeout=120).json(),
                lambda d: d.get('status') == 'PROCESSED', lambda d: d.get('status') in ('FAILED', 'CANCELLED'))


def segments(raw, config):
    known = {c['id'] for c in config['splitClassifications']}
    by_type = {c['type']: c['id'] for c in config['splitClassifications']}
    out = []
    for s in (raw.get('output') or {}).get('splits') or []:
        cid = s.get('classificationId')
        t = cid if cid in known else by_type.get(s.get('type'))
        start, end = s.get('startPage'), s.get('endPage')
        if start is None:
            continue
        out.append({'pages': list(range(int(start), int(end if end is not None else start) + 1)),
                    'type': t, 'confidence': None})
    return out
