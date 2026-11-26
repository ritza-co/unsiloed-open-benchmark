"""LlamaExtract: Benchmark 1's v2 extract request (agentic_plus, same schema) with cite_sources on.
field_metadata holds citation[] with bounding_boxes {x, y, w, h} in the units of page_dimensions {width, height}."""
from common import b1common, b1provider

B1 = b1provider('llama')
B1.CITATIONS = True
NAME = 'LlamaExtract'
BOXES = 'field_metadata citation[].bounding_boxes, divided by page_dimensions'
run, schema_for = B1.run, B1.schema_for


def _boxes(meta):
    out = []
    for c in (meta or {}).get('citation') or []:
        dims = c.get('page_dimensions') or {}
        W, H = dims.get('width'), dims.get('height')
        if not W or not H:
            continue
        for b in c.get('bounding_boxes') or []:
            out.append((int(c.get('page') or 1), b['x'] / W, b['y'] / H, (b['x'] + b['w']) / W, (b['y'] + b['h']) / H))
    return out


def flatten(raw):
    vals = b1common.walk(raw.get('extract_result') or {}, '', {}, lambda n: None)
    meta = ((raw.get('extract_metadata') or {}).get('field_metadata') or {}).get('document_metadata') or {}
    out = {}
    for p, (v, _) in vals.items():
        m = b1common.get_path(meta, p)
        out[p] = (v, _boxes(m) if isinstance(m, dict) else [])
    return out
