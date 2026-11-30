"""Unsiloed /v2/extract. Signal: score.extraction_score per field (returned by default)."""
import json
import os
import time

import requests

from ._common import poll, walk

NAME = 'Unsiloed'
SIGNAL = '`score.extraction_score`'
BASE = 'https://prod.visionapi.unsiloed.ai'
SETTINGS = {'model': 'gamma'}  # citations (bounding boxes) off: not needed here; scores come back without them
CITATIONS = False  # Benchmark 2 turns this on; nothing else about the request changes


def run(pdf, schema):
    h = {'api-key': os.environ['UNSILOED_API_KEY']}
    for attempt in range(6):
        with open(pdf, 'rb') as f:
            r = requests.post(f'{BASE}/v2/extract', headers=h, files={'pdf_file': (pdf.name, f, 'application/pdf')},
                              data={'schema_data': json.dumps(schema), **SETTINGS, **({'enable_citations': 'true'} if CITATIONS else {})}, timeout=300)
        if r.status_code != 429:
            break
        time.sleep(20 * (attempt + 1))
    r.raise_for_status()
    job = r.json()['job_id']
    return poll(lambda: requests.get(f'{BASE}/extract/{job}', headers=h, timeout=120).json(),
                lambda d: d.get('status') == 'completed', lambda d: d.get('status') == 'failed')


def _leaf(n):
    if not isinstance(n, dict):
        return None
    if '__value__' in n:  # array-of-string items are wrapped
        return n['__value__']
    if 'value' in n and ('score' in n or 'citation' in n):
        v = n['value']
        return v if isinstance(v, (dict, list)) else (v, (n.get('score') or {}).get('extraction_score'))
    return None


def flatten(raw):
    return walk(raw.get('result') or {}, '', {}, _leaf)


def schema_for(target):
    """Provider-owned configuration: the extraction schema sent for a target table.
    Starting configuration: the benchmark's target schema as-is. Vendors may improve this via a PR."""
    return target['schema']


# Review rule a careful user would apply, from the provider's docs: values it doesn't automate go to a person.
REVIEW_RULE = 'Review anything scored below 0.90'
REVIEW_SOURCE = 'unsiloed.ai/docs/api-reference/jobs/results, confidence scores: only 0.9-1.0 is "very likely correct"'


def automate(confidence, label=None):
    return confidence is not None and confidence >= 0.9
