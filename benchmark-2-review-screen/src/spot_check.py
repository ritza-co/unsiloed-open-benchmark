"""python spot_check.py <provider> [--seed N]
A page of sample results to check by eye: mostly misses (wrong place, other copy, loose, no box) plus some usable
ones. Each example shows the damaged page around the value with the value's box (green) and the provider's
highlight (coloured by outcome), and links to the full page. Run score.py first.
Writes results/spot-check/<provider>.html (not committed) with its images beside it."""
import csv
import html
import json
import random
import sys

from PIL import ImageDraw

from common import RESULTS, Dataset

TAKE = {'wrong_place': 24, 'other_copy': 10, 'loose': 10, 'no_box': 6, 'usable': 12}
COLOUR = {'usable': '#d42a2a', 'loose': '#ef8a00', 'other_copy': '#1e6ee6', 'wrong_place': '#9628c8', 'no_box': '#000000'}
TITLE = {'wrong_place': 'Wrong place', 'other_copy': 'Other copy', 'loose': 'Loose', 'no_box': 'No box', 'usable': 'Usable'}
NOTE = {'wrong_place': 'Highlights came back, but none covers the value or another printed copy of it.',
        'other_copy': 'The highlight misses the value but covers the same text printed somewhere else on the page.',
        'loose': 'The highlight covers the value but takes in more than 10 other words.',
        'no_box': 'A value came back with no highlight.',
        'usable': 'The highlight covers the value with at most 10 other words. A sample, to check the passes look right.'}
GREEN = (0, 170, 60)


def spread(rows, n, rng):
    """Up to n rows, spread across document types and documents rather than all from the worst document."""
    rng.shuffle(rows)
    by_type = {}
    for r in rows:
        by_type.setdefault(r['type'], []).append(r)
    out, seen = [], {}
    while len(out) < n and any(by_type.values()):
        for t in list(by_type):
            if by_type[t] and len(out) < n:
                lst = by_type[t]
                k = next((i for i, r in enumerate(lst) if seen.get(r['doc'], 0) < 2), 0)  # at most 2 per document first
                r = lst.pop(k)
                seen[r['doc']] = seen.get(r['doc'], 0) + 1
                out.append(r)
    return out


def px(b, W, H):
    return [b[1] * W, b[2] * H, b[3] * W, b[4] * H]


def crop(im, boxes, W, H, pad=0.05):
    x0 = max(0, min(b[0] for b in boxes) - pad * W)
    y0 = max(0, min(b[1] for b in boxes) - pad * H * 0.6)
    x1 = min(W, max(b[2] for b in boxes) + pad * W)
    y1 = min(H, max(b[3] for b in boxes) + pad * H * 0.6)
    return im.crop((int(x0), int(y0), int(x1), int(y1)))


def main():
    args, name = sys.argv[1:], 'business-documents-v1'
    seed = int(args[args.index('--seed') + 1]) if '--seed' in args else 7
    prov = args[0]
    ds = Dataset()
    rows = [r for r in csv.DictReader(open(RESULTS / 'results.csv')) if r['provider'] == prov]
    out = RESULTS / 'spot-check'
    img_dir = out / prov
    img_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    counts = {o: sum(r['outcome'] == o for r in rows) for o in TAKE}
    scored = sum(r['outcome'] != 'not_returned' for r in rows)
    sections = []
    for outcome, n in TAKE.items():
        picked = spread([r for r in rows if r['outcome'] == outcome], n, rng)
        if not picked:
            continue
        cards = []
        for k, r in enumerate(picked):
            g = json.loads(r['gt_box'])
            boxes = json.loads(r['boxes'])
            im = ds.page_image(r['doc'], g[0]).convert('RGB')
            W, H = im.size
            d = ImageDraw.Draw(im)
            col = COLOUR[outcome]
            d.rectangle([v + o for v, o in zip(px(g, W, H), (-4, -4, 4, 4))], outline=GREEN, width=4)
            same_page = [px(b, W, H) for b in boxes if b[0] == g[0]]
            for b in same_page:
                d.rectangle(b, outline=col, width=4)
            stem = f"{outcome}-{k:02d}"
            full = im.copy()
            full.thumbnail((1400, 1800))
            full.save(img_dir / f'{stem}-page.jpg', quality=82)
            gb = px(g, W, H)
            near = [b for b in same_page if abs((b[1] + b[3]) / 2 - (gb[1] + gb[3]) / 2) < 0.18 * H]
            far = [b for b in same_page if b not in near]
            views = [crop(im, [gb] + near, W, H)]
            if far:  # highlight far from the value: show it separately rather than a whole-page crop
                views.append(crop(im, far, W, H))
            other_pages = sorted({b[0] for b in boxes if b[0] != g[0]})
            imgs = []
            for j, v in enumerate(views):
                v.thumbnail((900, 520))
                v.save(img_dir / f'{stem}-{j}.png')
                cap = 'Value and nearby highlight' if j == 0 else 'Highlight elsewhere on the page'
                imgs.append(f'<figure><img src="{prov}/{stem}-{j}.png" alt=""><figcaption>{cap}</figcaption></figure>')
            facts = [('Document', f"{r['doc']} · {r['type'].replace('_', ' ')} · {r['damage'].replace('_', ' ')}"),
                     ('Field', r['path']), ('Printed', r['truth']),
                     (prov.capitalize() + ' value', f"{r['value']} {'✓' if r['correct'] == 'True' else '✗ wrong value'}")]
            if r['coverage']:
                facts.append(('Width covered', f"{float(r['coverage']):.0%}"))
            if r['other_words']:
                facts.append(('Other words shown', r['other_words']))
            if other_pages:
                facts.append(('Also highlights page', ', '.join(map(str, other_pages))))
            dl = ''.join(f'<dt>{html.escape(a)}</dt><dd>{html.escape(str(b))}</dd>' for a, b in facts)
            cards.append(f'<article class="card"><div class="views">{"".join(imgs)}</div><dl>{dl}</dl>'
                         f'<a class="full" href="{prov}/{stem}-page.jpg" target="_blank">Full page {g[0]}</a></article>')
        share = counts[outcome] / max(scored, 1)
        sections.append(f'<section><h2><span class="sw" style="border-color:{COLOUR[outcome]}"></span>{TITLE[outcome]}'
                        f'<span class="n">{counts[outcome]:,} values · {share:.1%} · showing {len(picked)}</span></h2>'
                        f'<p class="note">{NOTE[outcome]}</p><div class="grid">{"".join(cards)}</div></section>')
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{prov.capitalize()} highlight spot check</title><style>
:root{{--bg:#f6f5f2;--card:#fff;--ink:#1c1c1c;--muted:#666;--line:#e3e1dc}}
@media (prefers-color-scheme: dark){{:root{{--bg:#16171a;--card:#202226;--ink:#ececec;--muted:#9a9a9a;--line:#33363b}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,system-ui,sans-serif}}
main{{max-width:1240px;margin:0 auto;padding:32px 16px 80px}}h1{{font-size:28px;margin:0 0 6px}}
.lede{{color:var(--muted);max-width:760px;margin:0 0 18px}}
.legend{{display:flex;flex-wrap:wrap;gap:16px;font-size:13px;color:var(--muted);margin-bottom:28px}}
.legend span{{display:inline-flex;align-items:center;gap:6px}}
.sw{{display:inline-block;width:16px;height:12px;border:3px solid;border-radius:2px;margin-right:8px}}
h2{{font-size:20px;display:flex;align-items:center;flex-wrap:wrap;margin:40px 0 4px}}
h2 .n{{font-size:13px;font-weight:400;color:var(--muted);margin-left:12px}}
.note{{color:var(--muted);margin:0 0 14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:14px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;display:flex;flex-direction:column;gap:10px}}
.views{{display:flex;flex-direction:column;gap:8px}}figure{{margin:0}}
figure img{{display:block;max-width:100%;max-height:300px;margin:0 auto;border-radius:4px;background:#fff}}
figcaption{{font-size:11px;color:var(--muted);margin-top:3px;text-align:center}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;margin:0;font-size:13px}}
dt{{color:var(--muted)}}dd{{margin:0;word-break:break-word;font-family:ui-monospace,Menlo,monospace;font-size:12.5px}}
.full{{font-size:13px;color:inherit;opacity:.75}}
@media (max-width:420px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>{prov.capitalize()} highlight spot check</h1>
<p class="lede">Sample results from Benchmark 2 on {name}: {scored:,} values with a value returned. Mostly misses, plus some usable ones, spread across document types. Green is where the value is printed; the other colour is {prov.capitalize()}'s highlight.</p>
<div class="legend"><span><i class="sw" style="border-color:rgb{GREEN}"></i>Printed value</span>
{''.join(f'<span><i class="sw" style="border-color:{c}"></i>{TITLE[o]}</span>' for o, c in COLOUR.items() if o != 'no_box')}</div>
{''.join(sections)}
</main></body></html>"""
    (out / f'{prov}.html').write_text(page)
    print(out / f'{prov}.html')


if __name__ == '__main__':
    main()
