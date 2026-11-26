"""Unsiloed: Benchmark 1's /v2/extract request (model gamma, same schema) with enable_citations on.
Each value gets citation {bbox [x0, y0, x1, y1], page, page_width, page_height}."""
from common import b1common, b1provider

B1 = b1provider('unsiloed')
B1.CITATIONS = True
NAME = 'Unsiloed'
BOXES = 'citation.bbox, divided by citation.page_width/page_height'
run, schema_for = B1.run, B1.schema_for


def _box(c):
    if not isinstance(c, dict) or not c.get('bbox') or not c.get('page_width'):
        return []
    x0, y0, x1, y1 = c['bbox']
    w, h = c['page_width'], c['page_height']
    return [(int(c.get('page') or 1), x0 / w, y0 / h, x1 / w, y1 / h)]


def _leaf(n):
    if not isinstance(n, dict):
        return None
    if '__value__' in n:
        return n['__value__']
    if 'value' in n and ('score' in n or 'citation' in n):
        v = n['value']
        return v if isinstance(v, (dict, list)) else (v, _box(n.get('citation')))
    return None


def flatten(raw):
    return b1common.walk(raw.get('result') or {}, '', {}, _leaf)
