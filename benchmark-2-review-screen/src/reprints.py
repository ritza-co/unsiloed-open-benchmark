"""python reprints.py [doc ids...]
Every other place a document prints a field's value: an invoice number repeated on the payment stub, a W-2's
second copy, a quantity printed under both "ordered" and "shipped". A highlight on any of these shows the reviewer
the value just as well as the one the ground truth records.

Found by rendering each document again with one field's value changed: every element whose text changes prints
that field. Only elements whose text includes the recorded value as printed are kept, so an element that merely
depends on the value (a total computed from it) isn't counted. The scorer narrows each one to the words that spell it. The boxes go through the same damage as words.py.

Three things keep a second printing from being missed:
- the value is compared without its formatting, so "$814,892.95" in the summary and "814,892.95" in a table match;
- where the value sits inside a longer run of text (a line of a fixed-width report), the changed words themselves are
  located, not the whole block around them;
- a remittance advice prints a "from" and a "to" date for each claim; when the service lasted one day they are the
  same date, and both count as the service date.
Needs Benchmark 1's generator dependencies. Writes data/reprints/<id>.json: {field: [[page, x0, y0, x1, y1], ...]}
as fractions of the damaged page, origin top left, pages from 1."""
import json
import os
import pathlib
import random
import re
import sys
from datetime import date, timedelta

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image
from playwright.sync_api import sync_playwright

from common import B1_DATA, DATA, b1score

sys.path.insert(0, str(B1_DATA / 'generator'))
import damage  # noqa: E402  (Benchmark 1's generator)
import generate  # noqa: E402
import render  # noqa: E402

TEXTS_JS = """() => [...document.querySelectorAll('.page *')].map((e) =>
  [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').replace(/\\s+/g, ' ').trim())"""
TAG_JS = """(marks) => { const els = [...document.querySelectorAll('.page *')];
  for (const [i, f] of marks) els[i].setAttribute('data-rp', (els[i].getAttribute('data-rp') || '') + '\\n' + f); }"""
NODES_JS = """() => [...document.querySelectorAll('.page *')].map((e) =>
  [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent))"""
RANGES_JS = """([marks, scale]) => { const els = [...document.querySelectorAll('.page *')], pages = [...document.querySelectorAll('.page')];
  return marks.map(([i, j, s, e, f]) => { const node = [...els[i].childNodes].filter((n) => n.nodeType === 3)[j];
    if (!node || node.textContent.length < e) return null;
    const r = document.createRange(); r.setStart(node, s); r.setEnd(node, e);
    const b = r.getBoundingClientRect(), k = pages.findIndex((p) => p.contains(els[i])), pb = pages[k].getBoundingClientRect();
    if (!b.width || !b.height) return null;
    return [[f], k + 1, node.textContent.slice(s, e), [(b.left - pb.x) * scale, (b.top - pb.y) * scale, (b.right - pb.x) * scale, (b.bottom - pb.y) * scale]]; }).filter(Boolean); }"""
BOXES_JS = """(scale) => [...document.querySelectorAll('.page')].flatMap((pg, k) => { const pb = pg.getBoundingClientRect();
  return [...pg.querySelectorAll('[data-rp]')].map((e) => { const r = e.getBoundingClientRect();
    return [e.getAttribute('data-rp').trim().split('\\n'), k + 1, e.textContent.replace(/\\s+/g, ' ').trim(),
            [(r.left - pb.x) * scale, (r.top - pb.y) * scale, (r.right - pb.x) * scale, (r.bottom - pb.y) * scale]]; }); })"""


def leaves(x, path=''):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f'{path}.{k}' if path else k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, f'{path}[{i}]')
    else:
        yield path, x


def put(x, path, value):
    """A copy of x with the leaf at path replaced."""
    import copy
    import re
    x = copy.deepcopy(x)
    keys = [int(k) if k.isdigit() else k for k in re.findall(r'[^.\[\]]+', path)]
    node = x
    for k in keys[:-1]:
        node = node[k]
    node[keys[-1]] = value
    return x


def twins(path, v, extra_leaves):
    """The same value in the extras, which some templates print rows from: the same path (e.claims[2].paid_amount),
    or the same row and field in a differently named list (t.line_items[2].weight as e.lines[2].weight)."""
    row = re.fullmatch(r'[^.\[]+(\[\d+\]\..+)', path)
    same = [k for k, x in extra_leaves.items() if x == v and (k == path or (row and k.endswith(row.group(1))
            and re.fullmatch(r'[^.\[]+' + re.escape(row.group(1)), k)))]
    if path.endswith('.service_date'):  # a one-day service prints the same date as its "to" date
        to = path[:-len('service_date')] + '_to'
        same += [to] if extra_leaves.get(to) == v else []
    return same


def changed_words(a, b):
    """Where text a differs from text b, widened to whole words: (start, end) in a, or None."""
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[len(a) - 1 - j] == b[len(b) - 1 - j]:
        j += 1
    s, e = i, len(a) - j
    while s > 0 and not a[s - 1].isspace():
        s -= 1
    while e < len(a) and not a[e].isspace():
        e += 1
    return (s, e) if e > s else None


def changed(v):
    """A different value of the same type, so the template's formatting still applies."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, int):
        return v + 7
    if isinstance(v, float):
        return round(v + 1111.11, 2)
    if isinstance(v, str):
        try:
            return (date.fromisoformat(v) + timedelta(days=403)).isoformat()
        except ValueError:
            return 'QZ' + v
    return None


def main():
    args = sys.argv[1:]
    manifest = json.load(open(B1_DATA / 'manifest.json'))
    out_dir = pathlib.Path(os.environ['REPRINTS_OUT']) if os.environ.get('REPRINTS_OUT') else DATA / 'reprints'
    out_dir.mkdir(parents=True, exist_ok=True)
    counter = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for m in manifest:  # manifest order fixes each type's index (handwriting cycle), as in words.py
            idx = counter.setdefault(m['type'], 0)
            counter[m['type']] += 1
            if args and m['id'] not in args:
                continue
            out = out_dir / f"{m['id']}.json"
            if out.exists():
                continue
            tpl = B1_DATA / 'generator' / 'templates' / f"{m['template']}.html.j2"
            meta = render.meta_of(tpl)
            truth, extra = render.make_record(meta, m['seed'])
            env = Environment(loader=FileSystemLoader(str(tpl.parent)), undefined=StrictUndefined, autoescape=True)
            env.globals.update(money=render.money, qty=render.qty, dt=render.dt, enumerate=enumerate, zip=zip, len=len)
            html = lambda t, e=extra: env.get_template(tpl.name).render(t=t, e=e, meta=meta, seed=m['seed'])
            in_extra = dict(leaves(extra))  # some templates print rows from the extras, which carry the same values
            page = browser.new_page(viewport={'width': 816, 'height': 1056}, device_scale_factor=render.SCALE)
            page.set_content(html(truth), wait_until='networkidle')
            base = page.evaluate(TEXTS_JS)
            base_nodes = page.evaluate(NODES_JS)
            marks, word_marks = [], []
            for path, v in leaves(truth):
                new = changed(v)
                if new is None:
                    continue
                try:
                    e = extra
                    for twin in twins(path, v, in_extra):
                        e = put(e, twin, new)
                    page.set_content(html(put(truth, path, new), e), wait_until='load')
                except Exception:  # the template can't take this value (a lookup key): keep the recorded location only
                    continue
                texts = page.evaluate(TEXTS_JS)
                if len(texts) != len(base):
                    continue
                marks += [[i, path] for i, (a, b) in enumerate(zip(base, texts)) if a != b]
                nodes = page.evaluate(NODES_JS)
                for i, (old, now) in enumerate(zip(base_nodes, nodes)):
                    if len(old) == len(now):
                        for j, (a, b) in enumerate(zip(old, now)):
                            span = changed_words(a, b) if a != b else None
                            if span:
                                word_marks.append([i, j, *span, path])
            # the final layout exactly as the dataset renders it, handwriting included
            page.set_content(html(truth), wait_until='networkidle')
            page.evaluate(TAG_JS, marks)
            hand = generate.hand_for(m['type'], idx, m['template'], m['damage'])
            written = render.hand_fields(page.eval_on_selector_all('[data-field]', 'els => els.map(e => e.getAttribute("data-field"))'), hand)
            if written:
                page.evaluate(render.HAND_JS, [written, '**' in (hand or [])])
            found = page.evaluate(BOXES_JS, render.SCALE)
            words_found = page.evaluate(RANGES_JS, [word_marks, render.SCALE])
            norm = b1score().norm
            gt = json.load(open(B1_DATA / 'ground_truth' / f"{m['id']}.json"))
            printed = {b['field']: b['text'].strip() for b in gt['boxes']}
            rng = random.Random(m['seed'])
            result = {}
            sizes = page.evaluate("(s) => [...document.querySelectorAll('.page')].map((p) => { const r = p.getBoundingClientRect(); return [Math.round(r.width * s), Math.round(r.height * s)]; })", render.SCALE)
            for k in range(1, m['pages'] + 1):
                # the damage transform depends only on the page size and the rng, so a blank page of that size replays it
                clean = Image.new('L', tuple(sizes[k - 1]), 255)
                dmg, f = damage.KINDS[m['damage']](clean, rng)
                W, H = dmg.size
                for exact, (fields, pg, text, box) in [(False, x) for x in found] + [(True, x) for x in words_found]:
                    if pg != k:
                        continue
                    for field in fields:
                        if field not in printed or not norm(printed[field]):
                            continue
                        # prints the value itself, not a figure derived from it: the element holds the value as printed,
                        # or one of its words is the value in another format; changed words must be the value alone
                        value = norm(printed[field])
                        parts = [norm(w) for w in re.split(r'[\s]+|(?<=\d)-(?=\d\d/)', text)]
                        if (value in parts) if exact else (printed[field] in text or value in parts):
                            x0, y0, x1, y1 = damage.box_after(f, [round(v) for v in box])
                            loc = [k, round(x0 / W, 5), round(y0 / H, 5), round(x1 / W, 5), round(y1 / H, 5)]
                            if loc not in result.setdefault(field, []):
                                result[field].append(loc)
            page.close()
            json.dump(result, open(out, 'w'))
            print(f"{m['id']:24} {sum(len(v) for v in result.values()):3} locations for {len(result)} fields", flush=True)
        browser.close()


if __name__ == '__main__':
    main()
