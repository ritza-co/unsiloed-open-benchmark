"""LandingAI Agentic Document Extraction (ADE Gen2): Parse, then Extract, then Ground.

Method, and where LandingAI's docs say to do it that way:

- Three calls. Extract "works on a Markdown string" and "works best on Parse output", so the PDF is parsed first and
  the returned `markdown` is sent to Extract with the schema (docs.landing.ai/dpt3/overview, /dpt3/extract).
  Bounding boxes come from a third call: Ground "maps each extracted field back to the blocks it was quoted from"
  using Extract's `extraction_metadata` and Parse's `structure` (docs.landing.ai/dpt3/ground).
- Parse model. `dpt-3-pro-latest`, the default: "Use it for scanned or handwritten documents" (/dpt3/parse-models).
  DPT-3 Verity is ruled out by the same table: "Scanned documents and handwriting: No".
- Jobs on the standard tier. Parse and Extract each run as a job (`POST /v2/parse/jobs`, `POST /v2/extract/jobs`,
  each polled at `GET .../jobs/{id}`) on the `standard` tier, the default for jobs and the tier the docs' own
  quickstart and request examples use (/dpt3/quickstart, /dpt3/extract-input). The tier changes turnaround and
  credits, not the output (/dpt3/sync-async). Default models: `dpt-3-pro-latest` and `extract-latest`.
- Ground is called every time: it is free, takes about a tenth of a second, and Extract's range grounding is on by
  default. So Benchmark 2 reuses these responses (REUSES_B1_RUNS there).

Confidence. Extract returns no confidence score: `extraction_metadata` leaves are `{value, ranges}`
(/dpt3/extract-response). Parse returns a per-word `confidence` only on DPT-3 Verity; "DPT-3 Pro does not include
confidence scores" (/dpt3/parse-response#word-confidence-scores-dpt-3-verity). So every value comes back with
confidence None. With no score nothing is flagged for review, so every value is written straight in (SCORING.md,
section 4)."""
import json
import os
import time

import requests

from ._common import poll

NAME = 'LandingAI'
SIGNAL = 'none: Extract returns no confidence, and DPT-3 Pro returns none on parsing'
BASE = 'https://api.ade.landing.ai'
PARSE_MODEL = 'dpt-3-pro-latest'
SERVICE_TIER = 'standard'
CITATIONS = True  # always on: the Ground call is free, and Benchmark 2 reuses these responses


def schema_for(target):
    """The benchmark's target schema as-is."""
    return target['schema']


def _send(method, url, **kw):
    """One request. A 429 (rate limit) is retried with a growing wait, as the rate-limits page says to."""
    for wait in (5, 10, 20, 40, 80, None):
        for f in (kw.get('files') or {}).values():
            f[1].seek(0)
        r = getattr(requests, method)(url, **kw)
        if r.status_code != 429 or wait is None:
            break
        time.sleep(wait)
    if r.status_code >= 400:
        raise RuntimeError(f'HTTP {r.status_code} from {url}: {r.text[:300]}')
    return r.json()


def _job(h, kind, **post):
    """Create a Parse or Extract job and poll it to its result."""
    jid = _send('post', f'{BASE}/v2/{kind}/jobs', headers=h, timeout=300, **post)['job_id']
    job = poll(lambda: _send('get', f'{BASE}/v2/{kind}/jobs/{jid}', headers=h, timeout=120),
               lambda d: d.get('status') == 'completed', lambda d: d.get('status') in ('failed', 'cancelled'))
    return {k: v for k, v in job.items() if k != 'result'}, job['result']


def run(pdf, schema):
    h = {'Authorization': f"Bearer {os.environ['LANDING_AI_API_KEY']}"}
    with open(pdf, 'rb') as f:
        parse_job, parsed = _job(h, 'parse', files={'document': (pdf.name, f, 'application/pdf')},
                                 data={'model': PARSE_MODEL, 'service_tier': SERVICE_TIER})
    extract_job, extracted = _job(h, 'extract', data={'markdown': parsed['markdown'], 'schema': json.dumps(schema),
                                                      'service_tier': SERVICE_TIER})
    ground = _send('post', f'{BASE}/v2/ground', headers=h, timeout=300,
                   json={'extraction_metadata': extracted['extraction_metadata'], 'structure': parsed['structure']})
    return {'parse_job': parse_job, 'parse': parsed, 'extract_job': extract_job, 'extract': extracted, 'ground': ground}


def flatten(raw):
    """{path: (value, None)} from Extract's `extraction`. There is no confidence to attach."""
    out = {}

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f'{path}.{k}' if path else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f'{path}[{i}]')
        else:
            out[path] = (node, None)
    walk(raw['extract'].get('extraction') or {}, '')
    return out


# LandingAI documents no confidence score for extraction from scanned documents, so there is no review rule to take
# from its docs: nothing separates the values to trust from the values to check, and nothing is flagged.
REVIEW_RULE = 'No review step: no confidence score is returned, so every value is written straight in'
REVIEW_SOURCE = ('docs.landing.ai/dpt3/extract-response (leaves are {value, ranges}); '
                 'docs.landing.ai/dpt3/parse-response: "DPT-3 Pro does not include confidence scores"')


def automate(confidence, label=None):
    return True
