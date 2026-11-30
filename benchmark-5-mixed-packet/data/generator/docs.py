"""Render one document of a packet to clean page images.

Two kinds of template:
- Benchmark 5 templates, templates/<type>/<name>.html.j2: given the case `c`, the document's record `r` (from the
  type's function in records_*.py) and its `spec`. See TEMPLATE_GUIDE.md.
- Benchmark 1 templates (W-2s, brokerage statements, CMS-1500 claims, valuations, and the out-of-place documents),
  rendered by Benchmark 1's own renderer with the record patched to the case (b1_reuse.py).

    python docs.py <template> --kind loan|claim [--seed N] [--spec '{"who": "borrower"}']
renders one document into _build/previews/ and checks it."""
import argparse
import importlib
import multiprocessing
import json
import pathlib
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from playwright.sync_api import sync_playwright

import case as cases
from paths import B1_GENERATOR, BUILD, HERE

sys.path.insert(0, str(B1_GENERATOR))
import render as b1render  # noqa: E402

SCALE = 2  # CSS px at 96/in -> 192 dpi, as Benchmark 1
RECORDS = {}
for _mod in sorted(HERE.glob('records_*.py')):
    RECORDS.update(importlib.import_module(_mod.stem).RECORDS)


def meta_of(path):
    m = re.search(r'\{#\s*META\s*(\{.*?\})\s*#\}', pathlib.Path(path).read_text(), re.S)
    if not m:
        raise SystemExit(f'{path}: missing {{# META {{...}} #}} header')
    return json.loads(m.group(1))


def addr(a, upper=False):
    s = f"{a['street']}, {a['town']}, {a['state']} {a['zip']}"
    return s.upper() if upper else s


def addr2(a, upper=False):
    """Two lines: street / town, state zip."""
    lines = [a['street'], f"{a['town']}, {a['state']} {a['zip']}"]
    return [x.upper() for x in lines] if upper else lines


def masked(ssn):
    return f'XXX-XX-{ssn[-4:]}'


HELPERS = dict(money=b1render.money, qty=b1render.qty, dt=b1render.dt, addr=addr, addr2=addr2, masked=masked,
               enumerate=enumerate, zip=zip, len=len, range=range, min=min, max=max, round=round, abs=abs, sum=sum, int=int)

CHECK_JS = """(root) => {
  const pages = [...document.querySelectorAll('.page')];
  const out = {pages: pages.length, sizes: pages.map(p => [p.offsetWidth, p.offsetHeight]), looks: pages.map(p => p.getAttribute('data-look')), overflow: [], titles: [], fields: []};
  pages.forEach((p, k) => {
    const pb = p.getBoundingClientRect();
    for (const el of p.querySelectorAll('*')) {  // text that runs outside its page is cut off when the page is captured
      const r = el.getBoundingClientRect();
      if (el.children.length === 0 && el.textContent.trim() && r.width && (r.right > pb.right + 1 || r.bottom > pb.bottom + 1 || r.left < pb.left - 1))
        out.overflow.push([k + 1, el.textContent.trim().slice(0, 40)]);
    }
    for (const el of p.querySelectorAll('[data-title]')) {
      const r = el.getBoundingClientRect();
      out.titles.push({page: k + 1, text: el.innerText.trim(), box: [r.left - pb.left, r.top - pb.top, r.right - pb.left, r.bottom - pb.top]});
    }
    for (const el of p.querySelectorAll('[data-field]')) {
      const r = el.getBoundingClientRect();
      out.fields.push({field: el.getAttribute('data-field'), page: k + 1, text: el.innerText.trim(),
                       box: [r.left - pb.left, r.top - pb.top, r.right - pb.left, r.bottom - pb.top]});
    }
  });
  return out;
}"""


class Renderer:
    """Keeps one browser open across documents."""

    def __enter__(self):
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch()
        self.env = Environment(loader=FileSystemLoader(str(HERE / 'templates')), undefined=StrictUndefined, autoescape=True)
        self.env.globals.update(HELPERS)
        # Benchmark 1's renderer opens its own Playwright, which can't run inside this one: it runs in a worker process
        self.pool = ProcessPoolExecutor(1, mp_context=multiprocessing.get_context('spawn'))
        return self

    def __exit__(self, *a):
        self.browser.close()
        self.pw.stop()
        self.pool.shutdown()

    def render(self, template, case, spec, seed, out, stem):
        """Returns (list of page PNG paths, info). info: title (printed text, page, box), fields (key values and their
        boxes), page_text, page sizes, problems (empty when the document is sound)."""
        template = pathlib.Path(template)
        out = pathlib.Path(out)
        out.mkdir(parents=True, exist_ok=True)
        if B1_GENERATOR in template.parents:
            import b1_reuse
            return self.pool.submit(b1_reuse.render, template, case, spec, seed, out, stem).result()
        meta = meta_of(template)
        rng = random.Random(seed)
        r = RECORDS[meta.get('record', meta['type'])](case, rng, spec)
        rel = template.relative_to(HERE / 'templates').as_posix()
        html = self.env.get_template(rel).render(c=case, r=r, spec=spec, meta=meta, seed=seed)
        page = self.browser.new_page(viewport={'width': 1056, 'height': 1056}, device_scale_factor=SCALE)
        page.set_content(html, wait_until='networkidle')
        info = page.evaluate(CHECK_JS)
        pngs, texts = [], []
        for k, el in enumerate(page.query_selector_all('.page'), 1):
            path = out / f'{stem}-p{k}.png'
            el.screenshot(path=str(path))
            pngs.append(path)
            texts.append(el.inner_text())
        page.close()
        problems = check(meta, r, info)
        scale = lambda b: [round(v * SCALE) for v in b]
        return pngs, {'template': rel, 'type': meta['type'], 'title': [{**t, 'box': scale(t['box'])} for t in info['titles']],
                      'fields': [{**f, 'box': scale(f['box'])} for f in info['fields']], 'page_text': texts,
                      'page_sizes': info['sizes'], 'looks': info['looks'], 'problems': problems, 'record': r}


def check(meta, r, info):
    problems = []
    if not info['pages']:
        problems.append('no .page elements')
    for k, (w, h) in enumerate(info['sizes'], 1):
        if (w, h) not in ((816, 1056), (1056, 816)):
            problems.append(f'page {k} is {w}x{h}; pages are 816x1056 (or 1056x816 landscape)')
    first = [t for t in info['titles'] if t['page'] == 1]
    if len(first) != 1:
        problems.append(f'{len(first)} [data-title] elements on page 1; mark exactly one, the printed document title')
    elif r.get('title') and first[0]['text'].replace('\n', ' ') != r['title']:
        problems.append(f"title printed as {first[0]['text']!r}, record says {r['title']!r}")
    printed = {}
    for f in info['fields']:
        printed.setdefault(f['field'], []).append(f['text'])
    for name, value in (r.get('key') or {}).items():
        if value is None:
            continue
        if name not in printed:
            problems.append(f'key value {name} ({value!r}) not marked with data-field')
        elif str(value) not in [t.replace('\n', ' ') for t in printed[name]]:
            problems.append(f'key value {name} printed as {printed[name][0]!r}, record says {value!r}')
    for k, text in info['overflow'][:3]:
        problems.append(f'page {k}: text runs off the page: {text!r}')
    return problems


def make_case(kind, seed):
    return cases.loan_case(seed) if kind == 'loan' else cases.claim_case(seed)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('template')
    ap.add_argument('--kind', choices=['loan', 'claim'], required=True)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--spec', default='{}')
    a = ap.parse_args()
    c = make_case(a.kind, a.seed)
    tpl = pathlib.Path(a.template).resolve()
    with Renderer() as rd:
        pngs, info = rd.render(tpl, c, json.loads(a.spec), a.seed, BUILD / 'previews', f'{tpl.name.split(".")[0]}-{a.kind}{a.seed}')
    print(f'{len(pngs)} page(s):', *[str(p) for p in pngs], sep='\n  ')
    print('title:', [t['text'] for t in info['title']])
    print('PROBLEMS:\n  ' + '\n  '.join(info['problems']) if info['problems'] else 'ok: title marked, key values printed, nothing runs off the page')
