"""Extend: Benchmark 1's extract_runs request (extraction_operator, same converted schema) with citationsEnabled on.
output.metadata[path].citations[] carry page {number, width, height} and a polygon of {x, y} points in those units;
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
        page = c.get('page') or {}  # {number, width, height}
        W, H, pts = page.get('width'), page.get('height'), c.get('polygon') or []
        if not W or not H or not pts:
            continue
        xs, ys = [p['x'] for p in pts], [p['y'] for p in pts]
        out.append((int(page.get('number') or 1), min(xs) / W, min(ys) / H, max(xs) / W, max(ys) / H))
    return out


def flatten(raw):
    vals = b1common.walk((raw.get('output') or {}).get('value') or {}, '', {}, lambda n: None)
    md = (raw.get('output') or {}).get('metadata') or {}
    return {p: (v, _boxes(md.get(p))) for p, (v, _) in vals.items()}
