"""LlamaExtract v2. Signal: extract_metadata.field_metadata confidence per field."""
import os

import requests

from ._common import get_path, poll, walk

NAME = 'LlamaExtract'
SIGNAL = '`field_metadata` `confidence`'
BASE = 'https://api.cloud.llamaindex.ai'
KEY_ENV = 'LLAMA_IDEX_API_KEY'
CITATIONS = False  # Benchmark 2 turns this on; nothing else about the request changes


def run(pdf, schema):
    h = {'Authorization': f'Bearer {os.environ[KEY_ENV]}'}
    with open(pdf, 'rb') as f:
        r = requests.post(f'{BASE}/api/v1/beta/files', headers=h, files={'file': (pdf.name, f, 'application/pdf')},
                          data={'purpose': 'extract'}, timeout=300)
    r.raise_for_status()
    config = {'tier': 'agentic_plus', 'parse_tier': 'agentic_plus', 'version': 'latest', 'extraction_target': 'per_doc',
              'data_schema': schema, 'cite_sources': CITATIONS, 'confidence_scores': True}  # Benchmark 1 needs no bounding boxes
    r = requests.post(f'{BASE}/api/v2/extract', headers=h, json={'file_input': r.json()['id'], 'configuration': config}, timeout=300)
    r.raise_for_status()
    jid = r.json()['id']
    params = [('expand', 'extract_metadata'), ('expand', 'configuration'), ('expand', 'usage')]
    return poll(lambda: requests.get(f'{BASE}/api/v2/extract/{jid}', headers=h, params=params, timeout=120).json(),
                lambda d: str(d.get('status', '')).upper() in ('COMPLETED', 'SUCCESS'),
                lambda d: str(d.get('status', '')).upper() in ('FAILED', 'ERROR', 'CANCELLED'))


def flatten(raw):
    vals = walk(raw.get('extract_result') or {}, '', {}, lambda n: None)
    meta = ((raw.get('extract_metadata') or {}).get('field_metadata') or {}).get('document_metadata') or {}
    out = {}
    for p, (v, _) in vals.items():
        m = get_path(meta, p)
        out[p] = (v, m.get('confidence') if isinstance(m, dict) else None)
    return out


def schema_for(target):
    """Provider-owned configuration: the extraction schema sent for a target table.
    Starting configuration: the benchmark's target schema as-is. Vendors may improve this via a PR."""
    return target['schema']


# Review rule a careful user would apply, from the provider's docs: values it doesn't automate go to a person.
REVIEW_RULE = 'Review anything scored below 0.80'
REVIEW_SOURCE = ('developers.llamaindex.ai, Extract extensions, confidence scores: worked example "With a review threshold of 0.8"; '
                 'the docs leave the threshold to the application')


def automate(confidence, label=None):
    return confidence is not None and confidence >= 0.8
