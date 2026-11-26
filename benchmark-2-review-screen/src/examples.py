"""python examples.py [--candidates]
Draws one example of each highlight outcome for the results page: a crop of the damaged page with the printed value
outlined and the provider's highlight shaded, as a reviewer would see it. Writes results/examples/<outcome>.png.
The examples are fixed in PICKS so the page doesn't change on rerun; --candidates draws a spread of options per
outcome into results/examples/candidates/ (not committed) to choose from. Run score.py first."""
import csv
import json
import random
import sys

from PIL import Image, ImageDraw

from common import RESULTS, Dataset

PICKS = {  # outcome: (provider, doc, path)
    'usable': ('reducto', 'account-statement-05', 'holdings[1].cusip'),
    'next_row': ('reducto', 'receipt-01', 'line_items[7].description'),
    'same_line_other_column': ('reducto', 'account-statement-03', 'holdings[2].market_value'),
    'other_copy': ('reducto', 'w2-01', 'medicare_wages'),
    'elsewhere_on_page': ('reducto', 'invoice-02', 'invoice_number'),
    'loose': ('reducto', 'bill-of-lading-04', 'line_items[6].package_type'),
}
SHOWN = ('usable', 'next_row', 'same_line_other_column', 'other_copy', 'elsewhere_on_page', 'loose')
VALUE = (13, 148, 136)        # the page's teal: where the value is printed
HIGHLIGHT = (245, 158, 11)    # amber: the provider's highlight
WIDTH = 640


def px(b, W, H):
    return [b[1] * W, b[2] * H, b[3] * W, b[4] * H]


def crop_box(boxes, W, H):
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    padx, pady = max(0.1 * W, (x1 - x0) * 0.15), max(0.035 * H, (y1 - y0) * 0.4)
    return [max(0, x0 - padx), max(0, y0 - pady), min(W, x1 + padx), min(H, y1 + pady)]


def draw(ds, r):
    """One panel per region: the value with any highlight near it, and a second panel for a highlight far away."""
    g, boxes = json.loads(r['gt_box']), json.loads(r['boxes'])
    im = ds.page_image(r['doc'], g[0]).convert('RGB')
    W, H = im.size
    shade = Image.new('RGBA', im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    hl = [px(b, W, H) for b in boxes if b[0] == g[0]]
    for b in hl:
        sd.rectangle(b, fill=HIGHLIGHT + (56,), outline=HIGHLIGHT + (255,), width=max(3, W // 600))
    im = Image.alpha_composite(im.convert('RGBA'), shade).convert('RGB')
    gb = px(g, W, H)
    ImageDraw.Draw(im).rectangle([gb[0] - 6, gb[1] - 6, gb[2] + 6, gb[3] + 6], outline=VALUE, width=max(3, W // 500))
    near = [b for b in hl if abs((b[1] + b[3]) / 2 - (gb[1] + gb[3]) / 2) < 0.12 * H]
    far = [b for b in hl if b not in near]
    panels = [im.crop([int(v) for v in crop_box([gb] + near, W, H)])]
    if far:
        panels.append(im.crop([int(v) for v in crop_box(far, W, H)]))
    for p in panels:
        p.thumbnail((WIDTH, 300))
    if len(panels) == 1:
        return panels[0]
    gap = 14
    out = Image.new('RGB', (max(p.width for p in panels), sum(p.height for p in panels) + gap), (255, 255, 255))
    y = 0
    for p in panels:
        out.paste(p, (0, y))
        y += p.height + gap
    ImageDraw.Draw(out).line([(0, panels[0].height + gap // 2), (out.width, panels[0].height + gap // 2)], fill=(200, 200, 200), width=1)
    return out


def main():
    ds = Dataset()
    rows = list(csv.DictReader(open(RESULTS / 'results.csv')))
    out = RESULTS / 'examples'
    if '--candidates' in sys.argv:
        out = out / 'candidates'
        out.mkdir(parents=True, exist_ok=True)
        rng = random.Random(3)
        for outcome in SHOWN:
            pool = [r for r in rows if r['outcome'] == outcome]
            for k, r in enumerate(rng.sample(pool, min(8, len(pool)))):
                draw(ds, r).save(out / f'{outcome}-{k}.png')
                print(f"{outcome}-{k}: ('{r['provider']}', '{r['doc']}', '{r['path']}')")
        return
    out.mkdir(exist_ok=True)
    index = {(r['provider'], r['doc'], r['path']): r for r in rows}
    for outcome, key in PICKS.items():
        draw(ds, index[key]).save(out / f'{outcome}.png')
        print(out / f'{outcome}.png')


if __name__ == '__main__':
    main()
