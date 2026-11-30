"""Reducto: one /split_async call with Deep Split, one section per taxonomy type, partitioned into documents.

Method, and where Reducto's docs say to do it that way:

- Endpoint. Split, not Classify. Split "identifies which pages contain which sections of a document" from
  natural-language `split_description` entries and returns the pages of each (docs.reducto.ai/split). The Classify
  FAQ says "Split works best when you have multi-document packets", while Classify labels one whole document from
  its first 5 pages, 10 at most (docs.reducto.ai/classify/overview, /configs/classify/configuration). Split already
  names each piece with our type, so no Classify call follows.
- Async. `POST /split_async` returns a `job_id`; `GET /job/{job_id}` is polled until `status` is "Completed" or
  "Failed" (docs.reducto.ai/split#async-processing, /workflows/async-overview). The guide says documents over 100
  pages should use async to avoid HTTP timeouts; our packets are 40-80 pages, so async is a safe margin. The file
  goes up first through `POST /upload` (direct upload takes up to 100MB; the packets are 6-23MB,
  docs.reducto.ai/upload/large-files).
- Sections. One `split_description` entry per taxonomy type, `other` and `fax_cover_sheet` included: `name` is the
  type's label and `description` its description. The docs say the description is what the LLM classifies pages
  against (docs.reducto.ai/configs/split/configuration#split_description). segments() maps the label back to the id.
- Repeated types. Several pay stubs or medical records are "the same section type repeating", which the docs
  handle with `partition_key`: "Split extracts the identifier value from the document and groups pages by that
  value", and each partition comes back with its own `name`, `pages` and `conf` (docs.reducto.ai/split, Scenario 2,
  and /configs/split/configuration#partition_key). The key "is semantic, not literal", so every section gets the
  same key describing what tells one document of a type from the next. Every section gets it because the taxonomy
  doesn't say which types repeat, and any of them can. Each partition is scored as one document.
- Deep Split. `settings.deep_split: true` runs an agentic loop that "verifies and corrects its section assignments",
  and the docs name "insurance claim packets" and "loan and mortgage files" among its use cases and say to pair it
  with `partition_key` for repeating sections (docs.reducto.ai/configs/split/deep-split). Default agent version v2
  (docs.reducto.ai/reference/model-versions#deep-split).
- One section per page. A packet page belongs to one document. The default `split_rules` lets sections overlap at
  their first and last page (docs.reducto.ai/split#split_rules), and the API's `settings.allow_page_overlap`
  defaults to true. We set `allow_page_overlap: false` ("each page must belong to exactly one category", OpenAPI
  SplitSettings at platform.reducto.ai/openapi.json) and give `split_rules` the docs' "force exclusive
  classification" wording plus a line of context about the file.
- Parsing. `parsing.settings.model: "r-1"`, as in every Split example. The docs say "r-1 handles scanned documents
  and low-quality PDFs natively" and that legacy OCR settings (`ocr_system`, `extraction_mode`) are ignored on r-1
  (docs.reducto.ai/configs/parse/legacy). Leaving `model` unset means legacy Parse until 2026-12-07, so it's set.
- `table_cutoff` stays at its default, "truncate": the identifiers that tell documents apart sit in headers, not deep
  in table rows (docs.reducto.ai/configs/split/configuration#table_cutoff).

Response (OpenAPI SplitResponse; the job's `result` holds it, so splits are at raw['result']['result']['splits']):
- Standard Split: splits[] = {name, pages: [int], conf: "high"|"low", partitions: [{name, pages: [int], conf}] | null}.
- Deep Split (DeepSplitResult): splits[] = {name, pages: [{page_number, evidence, confidence: "high"|"medium"|"low"}],
  partitions: [{name, pages: [same objects]}] | null}. segments() reads both.
- If the result comes back as a URL ({type: "url", url}), run() fetches it and puts it in place.

Confidence: Reducto gives labels ("high"/"low", or per page "high"/"medium"/"low" under Deep Split), not scores, so
`confidence` is None and the label is kept as `label` (the lowest page label for a Deep Split segment)."""
import os

import requests

from ._common import poll

NAME = 'Reducto'
METHOD = 'One call: /split_async with Deep Split, one section per type, partition_key per document'
METHOD_SOURCE = ('docs.reducto.ai/split (partition_key for repeating sections, async); '
                 'docs.reducto.ai/configs/split/deep-split (claim packets, loan files); '
                 'docs.reducto.ai/classify/overview ("Split works best when you have multi-document packets")')
BASE = 'https://platform.reducto.ai'

# What tells two documents of the same type apart. Semantic, per the docs, so one wording serves every type.
PARTITION_KEY = 'which single document the page belongs to: who issued it, who it is about, and its date or period'


def config_for(taxonomy):
    sections = [{'name': t['label'], 'description': t['description'], 'partition_key': PARTITION_KEY}
                for t in taxonomy['types']]
    rules = (f"{taxonomy['description']} It is a packet of separate documents scanned one after another. "
             'Each page must belong to exactly one section. Choose the most relevant section for each page. '
             'Each separate document is its own partition.')
    return {'split_description': sections,
            'split_rules': rules,
            'settings': {'deep_split': True, 'allow_page_overlap': False},
            'parsing': {'settings': {'model': 'r-1'}},
            # not sent: how segments() turns a section name back into a type id
            'type_of_name': {t['label']: t['id'] for t in taxonomy['types']}}


def run(pdf_path, config):
    h = {'Authorization': f"Bearer {os.environ['REDUCTO_API_KEY']}"}
    with open(pdf_path, 'rb') as f:
        r = requests.post(f'{BASE}/upload', headers=h, files={'file': (pdf_path.name, f, 'application/pdf')}, timeout=300)
    r.raise_for_status()
    body = {'input': r.json()['file_id'], **{k: config[k] for k in ('split_description', 'split_rules', 'settings', 'parsing')}}
    r = requests.post(f'{BASE}/split_async', headers=h, json=body, timeout=300)
    r.raise_for_status()
    jid = r.json()['job_id']
    d = poll(lambda: requests.get(f'{BASE}/job/{jid}', headers=h, timeout=120).json(),
             lambda d: d.get('status') == 'Completed', lambda d: d.get('status') == 'Failed')
    res = d.get('result')
    if isinstance(res, dict) and isinstance(res.get('result'), dict) and res['result'].get('type') == 'url':
        res['result'] = requests.get(res['result']['url'], timeout=300).json()  # inline a URL result
    d['job_id'] = jid
    return d


_RANK = {'low': 0, 'medium': 1, 'high': 2}


def _pages(items):
    """Page numbers and the lowest label from a pages array: ints (standard) or {page_number, confidence} (Deep Split)."""
    pages, labels = [], []
    for p in items or []:
        if isinstance(p, dict):
            pages.append(int(p['page_number']))
            if p.get('confidence'):
                labels.append(p['confidence'])
        else:
            pages.append(int(p))
    return pages, (min(labels, key=lambda c: _RANK.get(c, 0)) if labels else None)


def segments(raw, config):
    res = raw.get('result', raw)
    res = res.get('result', res) if isinstance(res, dict) else res
    type_of = config.get('type_of_name', {})
    out = []
    for s in res.get('splits') or []:
        tid = type_of.get(s.get('name'))
        pages, label = _pages(s.get('pages'))
        label = s.get('conf') or label
        parts = s.get('partitions') or []
        claimed = set()
        for part in parts:  # one partition = one document
            pp, plabel = _pages(part.get('pages'))
            if pp:
                claimed.update(pp)
                out.append({'pages': sorted(set(pp)), 'type': tid, 'confidence': None,
                            'label': part.get('conf') or plabel, 'partition': part.get('name')})
        rest = sorted(set(pages) - claimed)  # section pages Reducto put in no partition (or no partitions at all)
        if rest:
            out.append({'pages': rest, 'type': tid, 'confidence': None, 'label': label, 'partition': None})
    return out
