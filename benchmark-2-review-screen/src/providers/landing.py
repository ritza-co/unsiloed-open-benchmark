"""LandingAI: Benchmark 1's request unchanged. It already ends with the Ground call, which is free, so Benchmark 1's
raw responses are reused.

Ground returns, for each value, the blocks its Markdown ranges fall inside (docs.landing.ai/dpt3/ground). The box
used for a highlight is the tightest one the response gives, following that page:
- a text block's matching `atomic_grounding` entries (one per visual line on DPT-3 Pro), "each with its own, tighter
  box"; when a block matched but none of its entries did, "highlight the block's own box instead";
- a table cell's own box: "a value inside a table matches both the table and the table_cell that contains it, so you
  can highlight the whole table or just the cell". The cell is used and its enclosing table is dropped.
Boxes are already fractions of the page width and height, origin top left, pages from 1."""
from common import b1provider

B1 = b1provider('landing')
NAME = B1.NAME
BOXES = 'Ground API: matching atomic_grounding[].box, else the block or table cell grounding.box (page fractions)'
REUSES_B1_RUNS = True
run, schema_for = B1.run, B1.schema_for


def _box(g):
    b = g['box']
    return (int(g['page']), b['xmin'], b['ymin'], b['xmax'], b['ymax'])


def _boxes(blocks):
    """Boxes for one value from Ground's list of matched blocks (None: nothing was quoted; []: no block matched)."""
    blocks = blocks or []
    cell_parents = {b.get('parent_id') for b in blocks if b.get('type') == 'table_cell'}
    out = []
    for b in blocks:
        if b.get('type') == 'table' and b.get('block_id') in cell_parents:
            continue  # the cell inside it is the tighter highlight
        atoms = b.get('atomic_grounding') or []
        out.extend(_box(a) for a in atoms) if atoms else out.append(_box(b['grounding']))
    return list(dict.fromkeys(out))


def flatten(raw):
    out = {}

    def walk(value, ground, path):
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, ground.get(k) if isinstance(ground, dict) else None, f'{path}.{k}' if path else k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                g = ground[i] if isinstance(ground, list) and i < len(ground) else None
                walk(v, g, f'{path}[{i}]')
        else:
            out[path] = (value, _boxes(ground if isinstance(ground, list) else None))
    walk(raw['extract'].get('extraction') or {}, raw['ground'].get('grounding') or {}, '')
    return out
