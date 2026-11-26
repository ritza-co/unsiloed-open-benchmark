"""Extend extract_runs. Signal: reviewAgentScore (1-5, scaled to 0-1), which Extend's docs describe as the
replacement for OCR and logprob confidence. Extend's schema rules are stricter than JSON Schema, so the
schema is converted (no anyOf, nullable primitives, null allowed in enums, unsupported keywords removed)
without changing which fields are requested."""
import copy
import os

import requests

from ._common import poll, walk

NAME = 'Extend'
SIGNAL = '`reviewAgentScore` (1–5, divided by 5)'
BASE = 'https://api.extend.ai'
VERSION = '2026-02-09'
CITATIONS = False  # Benchmark 2 turns this on; nothing else about the request changes
KEEP = ('type', 'properties', 'items', 'required', 'description', 'enum', 'additionalProperties')


def convert(n):
    if isinstance(n, list):
        return [convert(v) for v in n]
    if not isinstance(n, dict):
        return n
    if 'anyOf' in n:
        branches = [b for b in n['anyOf'] if b.get('type') != 'null']
        base = dict(branches[0]) if branches else {'type': 'string'}
        base.update({k: v for k, v in n.items() if k != 'anyOf'})
        n = base
    n = {k: ({pk: convert(pv) for pk, pv in v.items()} if k == 'properties' and isinstance(v, dict) else convert(v))
         for k, v in n.items()}
    if isinstance(n.get('type'), list):  # type unions like ["string", "null"]: keep the non-null type
        n['type'] = next((t for t in n['type'] if t != 'null'), 'string')
    if 'enum' in n and None not in n['enum']:
        n['enum'] = n['enum'] + [None]
    if 'properties' in n and 'type' not in n:
        n['type'] = 'object'
    if 'type' not in n and 'enum' not in n:
        n['type'] = 'string'
    return {k: v for k, v in n.items() if k in KEEP}


def strict(schema):
    """Nullable primitives, every property required, no extra properties."""
    s = copy.deepcopy(schema)

    def go(node, in_array=False):
        if node.get('type') == 'object':
            for v in node.get('properties', {}).values():
                go(v)
            node['required'] = list(node.get('properties', {}))
            node['additionalProperties'] = False
        elif node.get('type') == 'array':
            go(node['items'], in_array=True)
        elif node.get('type') in ('string', 'number', 'integer', 'boolean') and not in_array:  # list items can't be null
            node['type'] = [node['type'], 'null']
    go(s)
    return s


def run(pdf, schema):
    h = {'Authorization': f"Bearer {os.environ['EXTEND_API_KEY']}", 'x-extend-api-version': VERSION}
    with open(pdf, 'rb') as f:
        r = requests.post(f'{BASE}/files/upload', headers=h, files={'file': (pdf.name, f, 'application/pdf')}, timeout=300)
    r.raise_for_status()
    config = {'baseProcessor': 'extraction_operator', 'schema': schema,
              'advancedOptions': {'citationsEnabled': CITATIONS}}  # Benchmark 1 needs no bounding boxes; the review agent score doesn't depend on them
    r = requests.post(f'{BASE}/extract_runs', headers=h, json={'file': {'id': r.json()['id']}, 'config': config}, timeout=300)
    r.raise_for_status()
    rid = r.json()['id']
    return poll(lambda: requests.get(f'{BASE}/extract_runs/{rid}', headers=h, timeout=120).json(),
                lambda d: d.get('status') == 'PROCESSED', lambda d: d.get('status') in ('FAILED', 'CANCELLED'))


def flatten(raw, key='reviewAgentScore'):
    vals = walk((raw.get('output') or {}).get('value') or {}, '', {}, lambda n: None)
    md = (raw.get('output') or {}).get('metadata') or {}
    out = {}
    for p, (v, _) in vals.items():
        s = (md.get(p) or {}).get(key)
        out[p] = (v, None if s is None else (s / 5 if key == 'reviewAgentScore' else s))
    return out


def schema_for(target):
    """Provider-owned configuration: the extraction schema sent for a target table.
    Starting configuration: the benchmark's target schema as-is. Vendors may improve this via a PR."""
    # Return the API-ready schema so run.py records exactly what is sent.
    return strict(convert(target['schema']))


# Review rule a careful user would apply, from the provider's docs: values it doesn't automate go to a person.
REVIEW_RULE = 'Review any review-agent score of 4 or below'
REVIEW_SOURCE = 'docs.extend.ai, Review Agent: "Score <= 4: Consider reviewing if you are extremely sensitive to accuracy"'


def automate(confidence, label=None):  # confidence is reviewAgentScore / 5, so 5 -> 1.0
    return confidence is not None and confidence >= 0.999
