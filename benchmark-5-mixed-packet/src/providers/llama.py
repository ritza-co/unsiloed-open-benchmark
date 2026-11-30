"""LlamaSplit (LlamaCloud Split API): one call splits the packet and labels each segment with one of our categories.

Method, from the docs (all on developers.llamaindex.ai, read 2026-11-27):
- Split is LlamaCloud's documented tool for this job: it "segments concatenated PDFs into logical sections by content
  category", against user-defined categories with natural-language descriptions, and returns page lists with the
  matched category and a confidence level per segment (/llamaparse/split/). It labels as it splits, so no separate
  Classify call is needed; the docs mention Classify downstream only "when a segment needs a finer label"
  (/llamaparse/split/response-format/, "Using segments downstream"). Split is marked beta in the docs.
- Endpoints: upload with POST /api/v1/beta/files, purpose=split (/llamaparse/split/getting_started/, the same upload
  the Benchmark 1 adapter uses), then POST /api/v1/split/jobs with file_input and an inline configuration
  (/reference/python/resources/split/methods/create/), then poll GET /api/v1/split/jobs/{id} until status is
  completed, failed or cancelled (lowercase; /llamaparse/split/response-format/). We use the /api/v1/split/jobs
  routes rather than /api/v1/beta/split/jobs because only they take parse_tier and echo splitting_strategy
  (response-format page, "Beta endpoint differences"); result.segments is the same on both.
- Repeated documents: segment_boundary defaults to "document", and "adjacent segments can share a category. Three
  invoices in a row come back as three invoice segments" (response-format page; the splitting example shows two
  back-to-back research papers as two segments). We leave segment_boundary at that default ("category" would merge
  them).

Configuration (config_for):
- categories: one per taxonomy type, including other and fax_cover_sheet. name = type id (snake_case, like the docs'
  "research_paper"), description = label + the taxonomy description. Limits: 1-50 categories per job, names <= 200
  chars, descriptions <= 2000 (/llamaparse/general/limitations/); loan has 20 types, claim 17.
- parse_tier = "agentic". The default is "fast", which "runs no AI model over the page" and is for plain-text
  documents; the tiers guide lists "scanned pages" under Agentic (/llamaparse/parse/guides/tiers/). Every packet page
  is an image with no text layer, so a careful customer picks agentic. Cost: split 3 credits/page + parse tier
  (/llamaparse/general/pricing/, Split section).
- splitting_strategy.allow_uncategorized = "forbid": our taxonomy has its own catch-all, `other`, described as
  anything that fits no other type, so every page should land in one of our categories ("forbid: every page must
  match a category"). min_pages_per_split = 1 so one-page documents (fax cover sheets, IDs) are never merged into a
  neighbour ("1 disables merging"). custom_instructions ("guidance on boundary placement", <= 5000 chars) carries the
  taxonomy's description of the kind of file and a note that each document is its own segment.

Limits on 40-80 page packets: Split has no page cap and a 512 MB file cap (/llamaparse/general/limitations/);
target_pages only applies to a parse-job input, so the whole PDF is sent in one job. No split-specific timeout is
documented; _common.poll waits up to an hour.

Response parsed (segments): result.segments[] = {category: a category name or "uncategorized", pages: [1-indexed
page numbers], confidence_category: "high" | "medium" | "low"} (response-format page). Categories map back to type
ids; anything else (including "uncategorized") becomes None. The confidence is a level, not a score, so
`confidence` is None and the level is kept as `confidence_level`.
"""
import os

import requests

from ._common import poll

NAME = 'LlamaSplit'
METHOD = 'One call: Split with our categories (agentic parse tier)'
METHOD_SOURCE = ('developers.llamaindex.ai/llamaparse/split/ (overview), /llamaparse/split/response-format/, '
                 '/reference/python/resources/split/methods/create/, /llamaparse/parse/guides/tiers/ (agentic for scanned pages)')

BASE = 'https://api.cloud.llamaindex.ai'
KEY_ENV = 'LLAMA_PARSE_API_KEY_2'  # the LlamaCloud key with credit


def config_for(taxonomy):
    categories = [{'name': t['id'], 'description': f"{t['label']}: {t['description']}"[:2000]} for t in taxonomy['types']]
    instructions = (f"{taxonomy['description']} Each document in the packet is its own segment: start a new segment "
                    'wherever a new document begins, even when it has the same category as the one before it.')
    return {'categories': categories,
            'parse_tier': 'agentic',
            'splitting_strategy': {'allow_uncategorized': 'forbid', 'min_pages_per_split': 1,
                                   'custom_instructions': instructions[:5000]}}


def run(pdf_path, config):
    h = {'Authorization': f'Bearer {os.environ[KEY_ENV]}'}
    with open(pdf_path, 'rb') as f:
        r = requests.post(f'{BASE}/api/v1/beta/files', headers=h, files={'file': (pdf_path.name, f, 'application/pdf')},
                          data={'purpose': 'split'}, timeout=300)
    r.raise_for_status()
    r = requests.post(f'{BASE}/api/v1/split/jobs', headers=h,
                      json={'file_input': r.json()['id'], 'configuration': config}, timeout=300)
    r.raise_for_status()
    jid = r.json()['id']
    return poll(lambda: requests.get(f'{BASE}/api/v1/split/jobs/{jid}', headers=h, timeout=120).json(),
                lambda d: str(d.get('status', '')).lower() == 'completed',
                lambda d: str(d.get('status', '')).lower() in ('failed', 'cancelled'))


def segments(raw, config):
    known = {c['name'] for c in config['categories']}
    out = []
    for s in ((raw.get('result') or {}).get('segments') or []):
        out.append({'pages': sorted(int(p) for p in s.get('pages') or []),
                    'type': s.get('category') if s.get('category') in known else None,
                    'confidence': None,  # the API gives a level (high/medium/low), not a score
                    'confidence_level': s.get('confidence_category')})
    return out
