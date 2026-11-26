"""Template for a new provider. Copy it to providers/<name>.py, using the same <name> as your Benchmark 1 adapter,
and check it with `python check_adapter.py <name> <doc id>` before a full run.

Benchmark 2 sends exactly the request your Benchmark 1 adapter sends, with source locations (bounding boxes) turned
on through its CITATIONS switch. Only the reading of the boxes is new here."""
from common import b1common, b1provider

B1 = b1provider('example')   # your Benchmark 1 adapter, benchmark-1-scanned-docs-to-db/src/providers/example.py
B1.CITATIONS = True          # its run() must ask for boxes when this is True
NAME = B1.NAME
BOXES = 'fields[].bbox, divided by page width and height'  # where the boxes come from, for the docs
run, schema_for = B1.run, B1.schema_for
# REUSES_B1_RUNS = True      # set this if your Benchmark 1 request already returns boxes: run.py then copies
#                            # Benchmark 1's responses instead of calling the API again (see reducto.py)


def _boxes(field):
    """Every box for one value as (page, x0, y0, x1, y1): x and y as fractions of the page width and height (0-1),
    origin top left, pages numbered from 1. A value printed across two lines can have two boxes."""
    out = []
    for c in field.get('citations') or []:
        x0, y0, x1, y1 = c['bbox']
        w, h = c['page_width'], c['page_height']
        out.append((int(c['page']), x0 / w, y0 / h, x1 / w, y1 / h))
    return out


def flatten(raw):
    """{path: (value, [box, ...])}, with the same paths as Benchmark 1 (for example 'line_items[2].amount'). Use an
    empty list for a value that came back without a box."""
    def leaf(n):
        if isinstance(n, dict) and 'value' in n and 'citations' in n:
            return n['value'], _boxes(n)
        return None
    return b1common.walk(raw.get('data') or {}, '', {}, leaf)
