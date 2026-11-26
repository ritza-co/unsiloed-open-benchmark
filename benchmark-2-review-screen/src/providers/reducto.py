"""Reducto: Benchmark 1's request unchanged. It already has citations on, because Reducto's confidence only
exists inside citation objects, so Benchmark 1's raw responses are reused. citations[].bbox is in page fractions."""
from common import b1common, b1provider

B1 = b1provider('reducto')
NAME = 'Reducto'
BOXES = 'citations[].bbox (page fractions)'
REUSES_B1_RUNS = True
run, schema_for = B1.run, B1.schema_for


def _boxes(cits):
    out = []
    for c in cits or []:
        b = (c or {}).get('bbox') or {}
        if 'left' in b:
            out.append((int(b.get('page') or 1), b['left'], b['top'], b['left'] + b['width'], b['top'] + b['height']))
    return out


def _leaf(n):
    if isinstance(n, dict) and 'value' in n and 'citations' in n:
        v = n['value']
        return v if isinstance(v, (dict, list)) else (v, _boxes(n['citations']))
    return None


def flatten(raw):
    r = raw['result']['result']
    return b1common.walk(r[0] if isinstance(r, list) else r, '', {}, _leaf)
