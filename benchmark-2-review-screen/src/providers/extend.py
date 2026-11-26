"""Extend: Benchmark 1's extract_runs request (extraction_operator, same converted schema) with citationsEnabled on.
output.metadata[path].citations[] carry a polygon of {x, y} points in the units of the page width and height;
the box is the polygon's bounding rectangle."""
from common import b1common, b1provider

B1 = b1provider('extend')
B1.CITATIONS = True
NAME = 'Extend'
BOXES = 'metadata[path].citations[].polygon, divided by page width/height'
run, schema_for = B1.run, B1.schema_for


def _boxes(meta):
    out = []
    for c in (meta or {}).get('citations') or []:
        W = c.get('pageWidth') or c.get('page_width')
        H = c.get('pageHeight') or c.get('page_height')
        pts = c.get('polygon') or []
        if not W or not H or not pts:
            continue
        xs, ys = [p['x'] for p in pts], [p['y'] for p in pts]
        out.append((int(c.get('page') or 1), min(xs) / W, min(ys) / H, max(xs) / W, max(ys) / H))
    return out


def flatten(raw):
    vals = b1common.walk((raw.get('output') or {}).get('value') or {}, '', {}, lambda n: None)
    md = (raw.get('output') or {}).get('metadata') or {}
    return {p: (v, _boxes(md.get(p))) for p, (v, _) in vals.items()}
