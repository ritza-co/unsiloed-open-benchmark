"""Reducto /extract_async. Signal: citations[0].granular_confidence.extract_confidence, falling back to
parse_confidence where Reducto leaves extract_confidence null (its docs say this happens for array items)."""
import os

import requests

from ._common import poll, walk

NAME = 'Reducto'
SIGNAL = 'citation `confidence` label ("high" or "low")'
BASE = 'https://platform.reducto.ai'


def run(pdf, schema):
    h = {'Authorization': f"Bearer {os.environ['REDUCTO_API_KEY']}"}
    with open(pdf, 'rb') as f:
        r = requests.post(f'{BASE}/upload', headers=h, files={'file': (pdf.name, f, 'application/pdf')}, timeout=300)
    r.raise_for_status()
    body = {'input': r.json()['file_id'], 'parsing': {'settings': {'model': 'r-1'}}, 'instructions': {'schema': schema},
            # citations stay on: Reducto's per-field confidence only exists inside citation objects
            'settings': {'deep_extract': True, 'citations': {'enabled': True, 'numerical_confidence': True}}}
    r = requests.post(f'{BASE}/extract_async', headers=h, json=body, timeout=300)
    r.raise_for_status()
    jid = r.json()['job_id']
    d = poll(lambda: requests.get(f'{BASE}/job/{jid}', headers=h, timeout=120).json(),
             lambda d: d.get('status') == 'Completed', lambda d: d.get('status') == 'Failed')
    res = d.get('result')
    if isinstance(res, dict):  # large results come back as URLs; inline them
        for k in ('result', 'citations'):
            v = res.get(k)
            if isinstance(v, dict) and v.get('type') == 'url':
                res[k] = requests.get(v['url'], timeout=300).json()
    return d


def _leaf(n):
    if isinstance(n, dict) and 'value' in n and 'citations' in n:
        v = n['value']
        if isinstance(v, (dict, list)):
            return v
        g = ((n.get('citations') or [{}])[0].get('granular_confidence') or {})
        # docs: extract_confidence "may be null for array items"; fall back to parse_confidence there
        c = g.get('extract_confidence')
        return v, (c if c is not None else g.get('parse_confidence'))
    return None


def flatten(raw):
    r = raw['result']['result']
    return walk(r[0] if isinstance(r, list) else r, '', {}, _leaf)


def schema_for(target):
    """Provider-owned configuration: the extraction schema sent for a target table.
    Starting configuration: the benchmark's target schema as-is. Vendors may improve this via a PR."""
    return target['schema']


# Review rule a careful user would apply. Reducto documents no extraction threshold, so this uses its own
# per-value label: each citation carries confidence "high" or "low" alongside the numeric scores.
REVIEW_RULE = 'Review anything Reducto labels "low" confidence'
REVIEW_SOURCE = 'docs.reducto.ai, citations: confidence "high" or "low"; no extraction threshold documented'


def automate(confidence, label=None):
    return label == 'high'


def _label_leaf(n):
    if isinstance(n, dict) and 'value' in n and 'citations' in n:
        v = n['value']
        if isinstance(v, (dict, list)):
            return v
        return v, (n.get('citations') or [{}])[0].get('confidence')
    return None


def flatten_labels(raw):
    """Same paths as flatten(), with Reducto's categorical label ('high'/'low') in place of the score."""
    r = raw['result']['result']
    return walk(r[0] if isinstance(r, list) else r, '', {}, _label_leaf)
