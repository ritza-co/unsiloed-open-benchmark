"""python error_review.py [--per 15] [--harmful]
Builds results/error-review/index.html (not committed): a sample of each provider's errors, each with the damaged crop, the
clean crop, the right answer, what the provider returned, its confidence, the error type and whether its review
setting let it through. For checking by eye that every error is a fair one.

The sample per provider covers every error type it made, prefers errors that got into the database, and mixes in
errors only that provider made (those say most about the provider rather than the document).
--harmful writes results/error-review/harmful.html instead: every harmful error (weight 1 or more) that got into the database."""
import collections
import importlib
import csv
import html
import json
import random
import sys

import classify

from PIL import ImageDraw

from paths import DATA, RESULTS, page_image

LABELS = {'formatting': 'Formatting only', 'extra_text': 'Right value plus nearby text', 'same_glyph': 'Equivalent character (depends on font)',
          'blank': 'Left blank', 'confusable_id': 'Look-alike character in an ID', 'wrong_id': 'Wrong ID',
          'wrong_value': 'Different value', 'invented': 'Value where the document is blank', 'wrong_text': 'Misspelled text',
          'wrong_number': 'Wrong digit in a number'}


def crop(page, box, out):
    page = page.convert('RGB')
    x0, y0, x1, y1 = box
    c = page.crop((max(0, x0 - 160), max(0, y0 - 50), min(page.width, x1 + 160), min(page.height, y1 + 50)))
    ImageDraw.Draw(c).rectangle((x0 - max(0, x0 - 160) - 4, y0 - max(0, y0 - 50) - 3, x1 - max(0, x0 - 160) + 4, y1 - max(0, y0 - 50) + 3),
                                outline=(225, 30, 30), width=3)
    if c.width > 900:
        c = c.resize((900, c.height * 900 // c.width))
    c.save(out, quality=82)


def main():
    per = int(sys.argv[sys.argv.index('--per') + 1]) if '--per' in sys.argv else 15
    harmful = '--harmful' in sys.argv
    rows = list(csv.DictReader(open(RESULTS / 'results.csv')))
    errs = [r for r in rows if r['correct'] == 'False']
    who = collections.Counter((r['doc'], r['path']) for r in errs)
    manifest = {m['id']: m for m in json.load(open(DATA / 'manifest.json'))}
    imgdir = RESULTS / 'error-review' / 'crops'
    imgdir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    sections = []
    for p in dict.fromkeys(r['provider'] for r in rows):  # every provider with results
        name = getattr(importlib.import_module(f'providers.{p}'), 'NAME', p)
        mine = [r for r in errs if r['provider'] == p]
        if harmful:
            mine = [r for r in mine if r['automated'] == 'True' and classify.severity(r['category']) >= 1]
            per_p = len(mine)
        else:
            per_p = per
        if not mine:
            continue
        picks, by_cat = [], collections.defaultdict(list)
        for r in mine:
            by_cat[r['category']].append(r)
        for cat, rs in by_cat.items():  # every type at least once: one that got in if there is one
            rs.sort(key=lambda r: (r['automated'] != 'True', who[(r['doc'], r['path'])], rng.random()))
            picks.append(rs[0])
        rest = [r for r in mine if r not in picks]
        rest.sort(key=lambda r: (r['automated'] != 'True', who[(r['doc'], r['path'])] > 1, rng.random()))
        picks += rest[:max(0, per_p - len(picks))]
        cards = []
        for r in picks:
            gt = json.load(open(DATA / 'ground_truth' / f"{r['doc']}.json"))
            box = next((b for b in gt['boxes'] if b['field'] == r['path']), None)
            img = ''
            if box:
                stem = f"{p}-{r['doc']}-{r['path']}".replace('[', '_').replace(']', '').replace('.', '_')
                crop(page_image(r['doc'], box['page']), box['box'], imgdir / f'{stem}.jpg')
                img = f'<img src="crops/{stem}.jpg" alt="damaged page around the value">'
            else:
                img = '<div class="noimg">Blank on the document: no value to show</div>'
            conf = r['confidence'] if r['confidence'] not in ('', 'None') else 'no score'
            others = who[(r['doc'], r['path'])] - 1
            m = manifest[r['doc']]
            cards.append(f'''<article class="err {'in' if r['automated'] == 'True' else 'caught'}">
  {img}
  <div class="meta">
    <div class="tags"><span class="tag t-{r['category']}">{LABELS.get(r['category'], r['category'])}</span>
      <span class="tag {'tin' if r['automated'] == 'True' else 'tcaught'}">{'got in' if r['automated'] == 'True' else 'caught'}</span>
      <span class="tag plain">confidence {html.escape(str(conf)[:5])}</span>
      <span class="tag plain">{'only this provider' if others == 0 else f'{others} other provider' + ('s' if others > 1 else '') + ' too'}</span></div>
    <dl><dt>Right</dt><dd>{html.escape(r['truth'] or '(blank)')}</dd><dt>Read</dt><dd>{html.escape(r['value'] or '(blank)')}</dd></dl>
    <div class="where">{r['doc']} · {html.escape(r['path'])} · {m['damage']}{' · handwritten' if r.get('handwritten') == 'True' else ''}</div>
  </div>
</article>''')
        sections.append(f'<section><h2>{name} <small>{len(picks)} of {len(mine)} errors</small></h2><div class="grid">{"".join(cards)}</div></section>')
    title = 'Harmful errors that got in' if harmful else 'Error review'
    lede = ('Every harmful error (a wrong value that looks right) that each provider let into the database under its recommended '
            'review setting, for checking by eye: the damaged page around the value (outlined in red), the right answer, what '
            'the provider returned, its confidence and the error type. Errors only that provider made come first.') if harmful else (
           "A sample of each provider's errors for checking by eye: the damaged page around the value (outlined in red), the right "
           'answer, what the provider returned, its confidence and the error type. Red top: the review setting let it into the '
           'database; amber: it was flagged. Every error type each provider made is included, with errors that got in and errors '
           'only that provider made shown first.')
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Error Review</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
:root {{ --bg:#eef0f3; --card:#fff; --ink:#0f1720; --muted:#5b6673; --faint:#98a2ae; --rule:#e3e7ec; --red:#e0473c; --amber:#f2b01e;
  --sans:'Inter Tight',Arial,sans-serif; --mono:'JetBrains Mono',Menlo,monospace; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#0b0f14; --card:#121820; --ink:#eef2f6; --muted:#9aa5b1; --faint:#5d6874; --rule:#1f2732; }} }}
body {{ margin:0; background:var(--bg); color:var(--ink); font-family:var(--sans); }}
.page {{ max-width:1200px; margin:0 auto; padding:48px 24px 80px; }}
h1 {{ font-size:34px; letter-spacing:-.02em; margin:0 0 10px; }} .lede {{ color:var(--muted); max-width:70ch; margin:0 0 36px; line-height:1.5; }}
h2 {{ font-size:22px; margin:48px 0 16px; }} h2 small {{ font:400 13px var(--mono); color:var(--faint); margin-left:8px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(360px,1fr)); gap:14px; }}
.err {{ background:var(--card); border:1px solid var(--rule); border-radius:12px; overflow:hidden; border-top:4px solid var(--amber); }}
.err.in {{ border-top-color:var(--red); }}
.err img {{ display:block; width:100%; background:#fff; border-bottom:1px solid var(--rule); }}
.noimg {{ padding:28px 16px; color:var(--faint); font:13px var(--mono); border-bottom:1px solid var(--rule); }}
.meta {{ padding:12px 14px 14px; }}
.tags {{ display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }}
.tag {{ font:500 11.5px/1 var(--mono); padding:5px 7px; border-radius:6px; background:var(--bg); color:var(--muted); }}
.tag.tin {{ background:var(--red); color:#fff; }} .tag.tcaught {{ background:var(--amber); color:#3a2a00; }}
dl {{ display:grid; grid-template-columns:52px 1fr; gap:4px 10px; margin:0 0 8px; font:13px/1.4 var(--mono); }}
dt {{ color:var(--faint); }} dd {{ margin:0; overflow-wrap:anywhere; }}
.where {{ font:12px var(--mono); color:var(--faint); overflow-wrap:anywhere; }}
</style></head><body><div class="page">
<h1>{title}</h1>
<p class="lede">{lede}</p>
{"".join(sections)}
</div></body></html>'''
    out = RESULTS / 'error-review' / ('harmful.html' if harmful else 'index.html')
    out.write_text(page)
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
