"""Render a template with a generated record.
    python render.py templates/<type>/<name>.html.j2 [--seed N] [--out DIR]
Writes <out>/<name>-s<seed>-p<k>.png (one per .page element, 2x scale = 192 dpi) and <name>-s<seed>.json:
the record (ground truth + extras) and every [data-field] element's box per page, in page pixels.
Template contract: see TEMPLATE_GUIDE.md."""
import argparse
import json
import pathlib
import random
import re
from datetime import date

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from playwright.sync_api import sync_playwright

import importlib
import records

# Each area adds its own document types in records_<area>.py as GENERATORS = {type: fn(rng, n) -> (truth, extra)},
# where n is drawn from the template's META "lines" range.
GENERATORS = {}
for _mod in sorted(pathlib.Path(__file__).parent.glob('records_*.py')):
    GENERATORS.update(importlib.import_module(_mod.stem).GENERATORS)

HERE = pathlib.Path(__file__).parent
SCALE = 2  # CSS px at 96/in -> 192 dpi images


def meta_of(path):
    m = re.search(r'\{#\s*META\s*(\{.*?\})\s*#\}', pathlib.Path(path).read_text(), re.S)
    if not m:
        raise SystemExit(f'{path}: missing {{# META {{...}} #}} header')
    return json.loads(m.group(1))


def make_record(meta, seed):
    rng = random.Random(seed)
    t = meta['type']
    lo, hi = meta.get('lines', [3, 8])
    n = rng.randint(lo, hi)
    if t == 'invoice':
        return records.invoice(rng, meta['domain'], n, meta.get('currency', 'USD'), meta.get('tax', True),
                               rng.random() < meta.get('due_rate', 0.85), rng.random() < meta.get('po_rate', 0.8))
    if t == 'purchase_order':
        return records.purchase_order(rng, meta['domain'], n)
    if t == 'utility_bill':
        return records.utility_bill(rng)
    if t == 'receipt':
        return records.receipt(rng, meta['domain'], n)
    if t in GENERATORS:
        return GENERATORS[t](rng, n)
    if t == 'medical_claim':
        return records.medical_claim(rng, n)
    if t == 'remittance_advice':
        return records.remittance(rng, n)
    raise ValueError(t)


# ---- formatting helpers available in templates
def money(v, sign='', thousands=True, neg='minus', decimals=2):
    """money(1234.5) -> '1,234.50'; sign='$' -> '$1,234.50'; neg='parens' -> '(12.00)'; neg='trailing' -> '12.00-'."""
    if v is None:
        return ''
    s = f'{abs(v):,.{decimals}f}' if thousands else f'{abs(v):.{decimals}f}'
    s = sign + s
    if v < 0:
        s = {'minus': '-' + s, 'parens': f'({s})', 'trailing': s + '-', 'cr': s + ' CR'}[neg]
    return s


def qty(v):
    return f'{v:g}' if float(v) != int(v) else f'{int(v)}'


def dt(v, fmt='%m/%d/%Y'):
    return '' if v is None else date.fromisoformat(v).strftime(fmt)


HAND_JS = """([fields, all]) => {
  // Write the chosen values by hand: handwriting font, blue ink, a little jitter per character. Text content is unchanged.
  const rnd = (() => { let x = 1234567; return () => (x = (x * 48271) % 2147483647) / 2147483647; })();
  // all: every filled-in value on the page (templates mark fill-ins with class "v"), not just the scored ones
  const els = all ? document.querySelectorAll('[data-field], .v:not(:has([data-field]))') : document.querySelectorAll('[data-field]');
  for (const el of els) {
    if (el.hasAttribute('data-field') && !fields.includes(el.getAttribute('data-field'))) continue;
    if (all && el.classList.contains('pre')) continue;  // pre-printed on the form (a ticked label), not written in
    const size = parseFloat(getComputedStyle(el).fontSize) * (all ? 1.05 : 1.18);
    const text = el.textContent;
    el.textContent = '';
    Object.assign(el.style, {fontFamily: "'Bradley Hand', 'Noteworthy', 'Marker Felt', cursive", color: '#1d2f86',
                             fontSize: size + 'px', fontWeight: 'normal', whiteSpace: 'nowrap', fontStyle: 'normal'});
    for (const ch of text) {
      const s = document.createElement('span');
      s.textContent = ch;
      s.style.display = 'inline-block';
      s.style.whiteSpace = 'pre';
      s.style.transform = `translateY(${(rnd() - 0.5) * 2.4}px) rotate(${(rnd() - 0.5) * 10}deg)`;
      el.appendChild(s);
    }
  }
}"""


WORDS_JS = """(page) => {
  // Every printed word on the page as [x0, y0, x1, y1, text] in CSS px relative to the page. Characters are joined
  // into a word until whitespace, or until the next character isn't directly beside the last one (another cell).
  const pb = page.getBoundingClientRect(), out = [], range = document.createRange();
  const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
  let cur = null;
  const flush = () => { if (cur) out.push([cur.x0 - pb.x, cur.y0 - pb.y, cur.x1 - pb.x, cur.y1 - pb.y, cur.t]); cur = null; };
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const st = getComputedStyle(n.parentElement);
    if (st.visibility === 'hidden' || st.display === 'none') { flush(); continue; }
    const s = n.textContent;
    for (let i = 0; i < s.length; i++) {
      if (/\\s/.test(s[i])) { flush(); continue; }
      range.setStart(n, i); range.setEnd(n, i + 1);
      const r = range.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      if (cur) {
        const h = Math.min(r.height, cur.y1 - cur.y0);
        const sameLine = Math.min(r.bottom, cur.y1) - Math.max(r.top, cur.y0) > 0.4 * h;
        const beside = r.left - cur.x1 < 0.35 * h && r.left - cur.x1 > -0.35 * h;
        if (!(sameLine && beside)) flush();
      }
      if (!cur) cur = {x0: r.left, y0: r.top, x1: r.right, y1: r.bottom, t: ''};
      cur.x0 = Math.min(cur.x0, r.left); cur.y0 = Math.min(cur.y0, r.top);
      cur.x1 = Math.max(cur.x1, r.right); cur.y1 = Math.max(cur.y1, r.bottom); cur.t += s[i];
    }
  }
  flush();
  return out;
}"""


def hand_fields(fields, patterns):
    """Field paths matching any pattern; '*' in a pattern matches any index or name (e.g. 'line_items[*].quantity')."""
    if '**' in (patterns or []):  # the whole document written by hand
        return list(fields)
    rx = [re.compile('^' + re.escape(p).replace(r'\*', r'[^.]*') + '$') for p in patterns or []]
    return [f for f in fields if any(r.match(f) for r in rx)]


def render(template, seed, out, hand=None, words=False):
    """words=True also records every printed word's box per page (info['words']), for Benchmark 2's highlight scoring."""
    tpl_path = pathlib.Path(template)
    meta = meta_of(tpl_path)
    truth, extra = make_record(meta, seed)
    env = Environment(loader=FileSystemLoader(str(tpl_path.parent)), undefined=StrictUndefined, autoescape=True)
    env.globals.update(money=money, qty=qty, dt=dt, enumerate=enumerate, zip=zip, len=len)
    html = env.get_template(tpl_path.name).render(t=truth, e=extra, meta=meta, seed=seed)
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stem = f'{tpl_path.name.split(".")[0]}-s{seed}'
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 816, 'height': 1056}, device_scale_factor=SCALE)
        page.set_content(html, wait_until='networkidle')
        handwritten = hand_fields(page.eval_on_selector_all('[data-field]', 'els => els.map(e => e.getAttribute("data-field"))'), hand)
        if handwritten:
            page.evaluate(HAND_JS, [handwritten, '**' in (hand or [])])
        pages = page.query_selector_all('.page')
        boxes, alternates, page_text, page_words = [], {}, [], []
        for k, el in enumerate(pages, 1):
            el.screenshot(path=str(out / f'{stem}-p{k}.png'))
            page_text.append(el.inner_text())
            if words:
                page_words += [{'page': k, 'text': w[4], 'box': [round(v * SCALE) for v in w[:4]]} for w in el.evaluate(WORDS_JS)]
            pb = el.bounding_box()
            for f in el.query_selector_all('[data-field]'):
                fb = f.bounding_box()
                if fb:
                    boxes.append({'field': f.get_attribute('data-field'), 'page': k, 'text': f.inner_text(),
                                  'box': [round((fb['x'] - pb['x']) * SCALE), round((fb['y'] - pb['y']) * SCALE),
                                          round((fb['x'] - pb['x'] + fb['width']) * SCALE), round((fb['y'] - pb['y'] + fb['height']) * SCALE)]})
            for f in el.query_selector_all('[data-alt]'):  # another printed value the document labels as this field
                alternates.setdefault(f.get_attribute('data-alt'), [])
                if f.inner_text().strip() not in alternates[f.get_attribute('data-alt')]:
                    alternates[f.get_attribute('data-alt')].append(f.inner_text().strip())
        b.close()
    for path, alts in (extra.get('alternates') or {}).items():  # equivalent spellings the record itself declares
        alternates.setdefault(path, []).extend(a for a in alts if a not in alternates.get(path, []))
    json.dump({'template': tpl_path.name, 'type': meta['type'], 'seed': seed, 'pages': len(pages), 'truth': truth, 'extra': extra,
               'boxes': boxes, 'alternates': alternates, 'handwritten': handwritten, 'page_text': page_text},
              open(out / f'{stem}.json', 'w'), indent=1, default=str)
    info = {'alternates': alternates, 'handwritten': handwritten, 'page_text': page_text}
    if words:
        info['words'] = page_words
    return stem, truth, boxes, len(pages), info


def check(truth, boxes):
    """Every non-null ground-truth leaf must be printed in exactly the marked element (problems listed)."""
    def leaves(o, p=''):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from leaves(v, f'{p}.{k}' if p else k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from leaves(v, f'{p}[{i}]')
        else:
            yield p, o
    marked = {b['field'] for b in boxes}
    return [f'missing data-field for {p} ({v!r})' for p, v in leaves(truth) if v is not None and p not in marked]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('template')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--out', default=str(HERE / '_build' / 'previews'))
    ap.add_argument('--hand', nargs='*', help="field patterns to write by hand, e.g. 'line_items[*].quantity'")
    a = ap.parse_args()
    stem, truth, boxes, n, _ = render(a.template, a.seed, a.out, a.hand)
    probs = check(truth, boxes)
    print(f'{stem}: {n} page(s), {len(boxes)} marked values', '; PROBLEMS: ' + '; '.join(probs[:8]) if probs else '; all ground-truth values marked')
