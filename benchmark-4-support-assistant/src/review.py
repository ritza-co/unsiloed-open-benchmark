"""python review.py
Writes results/pilot-review/index.html: for each provider, worked examples from the pilot (the damaged page with
the answer boxed, an enlarged crop, the provider's output for that spot, the answer and the outcome), followed by
every reading rule the scorer gained during the pilot. Needs the build's answer boxes (data/generator/_build)."""
import csv
import html
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'data' / 'generator' / '_build'
OUT = ROOT / 'results' / 'pilot-review'
NAMES = {'unsiloed': 'Unsiloed', 'reducto': 'Reducto', 'extend': 'Extend', 'llama': 'LlamaParse'}

EXAMPLES = [
    ('unsiloed', 'mp-43-4d-q03',
     'The cell 1477 carries the mark ¹, which points to the note “¹ 1920 lb when the rivet is driven cold after quenching”. '
     'Unsiloed kept 1477 but dropped its mark, and printed both notes with “*”, so nothing links 1920 lb to this cell.'),
    ('unsiloed', 'naca-r1290-subsonic-q03',
     'The velocity parameter is u = √T<sub>s</sub> / T<sub>t</sub>. Unsiloed kept the fraction and the label but read the '
     'subscript t as i, so the denominator came back as T<sub>i</sub>, a different symbol.'),
    ('unsiloed', 'hb-133-weights-q05',
     'The same footnote Extend misses below, done right. The cell 69 carries †, and the note “† 90 g when the cart has been '
     'repainted” gives the answer. Unsiloed kept † on the cell and on the note line, so the 90 g value is tied to this cell '
     'under its condition, on a page with faded-toner damage.'),
    ('extend', 'naca-r1290-subsonic-q06',
     'This row is on the continued page, which prints no column headings; they are on the page before. Extend read the '
     'last heading there as “pA/PtAc” instead of “pA/PAc”, so the value 0.3704 sits under a heading the table does not have.'),
    ('extend', 'hb-133-weights-q05',
     'The cell 69 carries †, and the note “† 90 g when the cart has been repainted” gives the answer. Extend kept † on '
     'the cell but read the note’s dagger as “+”, so the 90 g note no longer matches the cell’s mark.'),
    ('llama', 'mp-43-4d-q03',
     'The cell 1477 carries ¹ and 1074 carries ²; the notes below give the values that apply. LlamaParse transcribed both '
     'notes correctly but dropped the marks from both cells, so neither note can be tied to its cell.'),
    ('llama', 'naca-r1290-subsonic-q05',
     'Every value in this dense table is correct, but LlamaParse read the column heading “V/ac” as “V/Vc” (and “pA/PAc” as '
     '“ρA/ρAc”), so the question’s column does not exist in its output.'),
    ('reducto', 'mp-43-4d-q14',
     'Reducto scored every pilot question correct. This is one of the hardest: the continued rows print in two '
     'blocks side by side with no headings, under heavy fax damage. Reducto kept both blocks, and the headings come from '
     'the page before.'),
    ('reducto', 'hb-133-weights-q08',
     'A table printed sideways with vertical column headings. Reducto read it the right way up, with each value under its '
     'heading.'),
]

RULES = [
    ('Equation numbers and condition tags beside a formula are ignored',
     'Formulas came back as <code>$$q=\\frac{p_t-p_s}{p_t}\\quad[\\text{perf}] \\tag{44}$$</code>, or with the number '
     'outside as <code>(1-20)</code>, <code>( 5 - 2 1 )</code> or <code>\\mathrm { [ a d i a b , \\ p e r f ] }</code>. '
     'The formula is right; the trailing tag and number are page furniture.',
     'Before parsing a formula, strip <code>\\tag{…}</code>, <code>\\quad</code>-type spacing, <code>\\text{…}</code>/'
     '<code>\\mathrm{…}</code> wrappers, and a trailing <code>(n)</code>, <code>(n-n)</code> or <code>[letters, commas]</code>.',
     'Only text after the fraction is removed; the numerator, denominator and subscripts are still compared exactly. '
     'Control: “spaced LaTeX with a condition tag and equation number” must be correct, “spaced LaTeX, subscript lost” '
     'must be formula_lost.'),
    ('Spaced LaTeX is read the same as compact LaTeX',
     'One provider writes <code>\\frac { A _ { c u } } { A _ { t } }</code>.',
     'Spaces inside a subscript are removed, so <code>A _ { c u }</code> is <code>A_cu</code>.',
     'It changes spacing only. A lost or different subscript (A_t vs A_i, At vs A_t) still fails.'),
    ('A caption returned as its own small table belongs to the grid after it',
     'Some output puts <code>&lt;caption&gt;TABLE 4-8 …&lt;/caption&gt;</code> in an empty table (or one holding only a '
     'line like “γ = 1.40”) and the data in a second, captionless table.',
     'An empty or one-row, headingless table with a caption hands its caption to the next table, unless that table names a '
     'different table.',
     'The value must still be in the right row and column of the grid. Controls: “caption returned as its own empty '
     'table” correct; the same with a wrong value not correct.'),
    ('A continued table can be named by a heading line above it',
     'On continued pages some output writes “TABLE I.—SUBSONIC FLOW—Continued” as a heading, then a table with no caption.',
     'A headingless table on a continued page borrows the column headings of the named table on the page before when the '
     'page says “continued” or names the table.',
     'Column headings come only from the provider’s own output on the page before; nothing comes from the answer key. '
     'Control: rows under a “Continued” heading are correct; the same rows with the wrong value are not.'),
    ('Continued rows printed in blocks side by side',
     'This is a layout we added when hardening: the continued rows sit in two blocks side by side, and only the first '
     'block carries the caption.',
     'A captionless, headingless block right after a “continued” block is treated as the same table.',
     'Covered by the faithful transcript and its corruptions (columns swapped, table flattened) in both blocks.'),
    ('Empty spacer cells among the row labels are ignored',
     'Two providers inserted an empty cell between the row group (“Countersunk head”) and the row label (“5/32”).',
     'Row labels are read from the cells under the row-heading span, skipping empty ones.',
     'The labels must still match in order. Controls: spacer cell with the right value correct, with a wrong value not.'),
    ('Italic label lines are recognised',
     'One provider wrote the formula label as <code>*Clad fraction*</code>.',
     'A label line may be wrapped in <code>*</code>, <code>**</code>, <code>_</code> or <code>__</code>, as well as # headings.',
     'Control: “italic label line” correct.'),
    ('If the named table has no matching cell, the other grids are searched',
     'When the only table carrying the name is a caption fragment, the data grid is unnamed.',
     'The scorer tries the named tables first and the other grids on the page only if they give no cell.',
     'The row and column must still match; a page with the same labels in two grids and different values is unscoreable.'),
    ('Common misreadings of units: º for °, Ib for lb',
     'Captions came back as “(Btu/hr-ft-ºF)” with the ordinal sign, and “(Ib)” with a capital I.',
     'When checking that the table is in the question’s unit, º counts as ° and Ib counts as lb.',
     'This only affects the unit check that confirms the right table; the value itself must match exactly. Controls: both '
     'misreadings correct.'),
    ('Leader dots after a row label are not part of it',
     'Our borderless tables draw dotted leaders after each row label; one provider transcribed them as “1 grain ...”.',
     'Trailing runs of dots, middle dots, ellipses or underscores are removed from labels.',
     'Controls: leader dots with the right value correct, with a wrong value not.'),
    ('A footnote mark may be a plain digit after a space',
     'One provider returned the cell as “35.2 1” and the note as “1 Increase to 46.1 % when the strand has seven wires.”',
     'A digit 1 or 2 after a space at the end of a cell is read as a mark, but only scores if a note line starting with that '
     'digit gives the answer and condition, in that order, with the unit.',
     'Controls: plain-digit mark with its note correct; with no matching note line wrong_association.'),
]


def esc(s):
    return html.escape(str(s))


def boxes_for(spot):
    out = []
    for key, colour in (('table', (230, 140, 0)), ('notes', (40, 110, 220)), ('label', (230, 140, 0)), ('eq', (230, 140, 0)), ('cell', (220, 20, 20))):
        v = spot.get(key)
        if not v:
            continue
        for b in (v if key == 'notes' else [v]):
            out.append((b, colour, key))
    return out


def images(cid, spot, doc):
    page = Image.open(BUILD / 'pages' / f"{doc}-{spot['page']}.png").convert('RGB')
    marked = page.copy()
    d = ImageDraw.Draw(marked)
    regions = boxes_for(spot)
    for b, colour, key in regions:
        d.rectangle([b[0] - 6, b[1] - 6, b[2] + 6, b[3] + 6], outline=colour, width=8 if key == 'cell' else 5)
    thumb = marked.copy()
    thumb.thumbnail((520, 700))
    thumb.save(OUT / 'img' / f'{cid}-page.jpg', quality=85)
    xs = [v for b, _, k in regions if k != 'notes' or True for v in (b[0], b[2])]
    ys = [v for b, _, k in regions for v in (b[1], b[3])]
    if not xs:
        return False
    crop = marked.crop((max(min(xs) - 40, 0), max(min(ys) - 40, 0), min(max(xs) + 40, page.width), min(max(ys) + 40, page.height)))
    if crop.width > 1100:
        crop = crop.resize((1100, round(crop.height * 1100 / crop.width)))
    crop.save(OUT / 'img' / f'{cid}-crop.png')
    return True


def excerpt(provider, c):
    pages = {p['page']: p['text'] for p in json.loads((ROOT / 'results' / 'runs' / provider / f"{c['document']}.pages.json").read_text())}
    text = pages.get(c['page'], '')
    keys = [c.get('base_value') or c['value']] if c['kind'] == 'table' else [c['row'][0]]
    i = next((text.find(k) for k in keys if k in text), -1)
    if c['kind'] == 'table' and i >= 0:
        start = text.rfind('<table', 0, i)
        start = text.rfind('\n\n', 0, i) if start < 0 or i - start > 4000 else start
        end = text.find('</table>', i)
        end = i + 500 if end < 0 or end - i > 3000 else end + 8
        tail = text[end:end + 400]
        snippet = text[max(start - 200, 0):end] + tail
    else:
        snippet = text[max(i - 300, 0):i + 900] if i >= 0 else text[:900]
    snippet = re.sub(r'\n{3,}', '\n\n', snippet)
    out = esc(snippet)
    for k in {c.get('base_value') or '', c['value']} - {''}:
        out = re.sub(r'(?<![\w.])' + re.escape(esc(k)) + r'(?![\w]|\.\d)', lambda m: f'<mark>{m[0]}</mark>', out)
    header = ''
    if c.get('header_page') and c['header_page'] != c['page']:
        h = pages.get(c['header_page'], '')
        j = h.find('<thead')
        j = h.find('<table') if j < 0 else j
        if j >= 0:
            header = esc(h[j:j + 700])
    return out, header


def main():
    (OUT / 'img').mkdir(parents=True, exist_ok=True)
    questions = {q['id']: q for q in json.loads((ROOT / 'data' / 'questions.json').read_text())}
    spots = json.loads((BUILD / 'spots.json').read_text())
    manifest = {m['id']: m for m in json.loads((ROOT / 'data' / 'manifest.json').read_text())}
    totals = {}
    outcomes = {}
    for p in NAMES:
        rows = list(csv.DictReader(open(ROOT / 'results' / 'runs' / p / 'results.csv')))
        totals[p] = (sum(r['outcome'] == 'correct' for r in rows), len(rows))
        outcomes.update({(p, r['id']): r for r in rows})
    cards = []
    for provider, cid, why in EXAMPLES:
        c = questions[cid]
        r = outcomes[(provider, cid)]
        images(cid, spots[cid], c['document'])
        snippet, header = excerpt(provider, c)
        m = manifest[c['document']]
        answer = (f"{esc(c['value'])} {esc(c['unit'])}".strip() if c['kind'] != 'formula' else esc(c['value']))
        where = (f"row {esc(' › '.join(c['row']))}, column {esc(' › '.join(c['column']))}" if c['kind'] == 'table'
                 else f"{esc(c['column'][0])} of “{esc(c['row'][0])}”")
        extra = (f"<p class='meta'>Marked cell {esc(c['base_value'])}{esc(c['marker'])}; the note gives the answer "
                 f"when {esc(c['qualifier'])}.</p>" if c.get('qualifier') else '')
        head_html = (f"<h4>Its column headings, from page {c['header_page']} of the {NAMES[provider]} output</h4><pre>{header}</pre>"
                     if header else '')
        cards.append(f"""
<section class="card">
  <div class="top"><span class="prov {provider}">{NAMES[provider]}</span><span class="fam">{esc(c['family'])}</span>
    <span class="out {esc(r['outcome'])}">{esc(r['outcome'])}</span></div>
  <h3>{esc(c['question'])}</h3>
  <p class="meta">{esc(c['document'])} · page {c['page']} · {esc(m['damage'] or 'clean raster')} · answer
    <b>{answer}</b> at {where}</p>{extra}
  <p class="why">{why}</p>
  <div class="imgs"><figure><img src="img/{cid}-page.jpg" alt="Page {c['page']} of {esc(c['document'])} with the answer boxed">
    <figcaption>The page as sent (red: answer cell or formula; orange: its table or label; blue: notes)</figcaption></figure>
    <figure><img src="img/{cid}-crop.png" alt="Enlarged crop around the answer"><figcaption>Enlarged</figcaption></figure></div>
  <h4>{NAMES[provider]} output for this spot (answer highlighted)</h4><pre>{snippet}</pre>{head_html}
</section>""")
    rules = ''.join(f"""<section class="rule"><h3>{i}. {t}</h3><dl><dt>What we saw</dt><dd>{saw}</dd><dt>Rule</dt><dd>{rule}</dd>
<dt>Why it can’t pass a wrong answer</dt><dd>{guard}</dd></dl></section>""" for i, (t, saw, rule, guard) in enumerate(RULES, 1))
    score_line = ' · '.join(f'{NAMES[p]} {a}/{b}' for p, (a, b) in totals.items())
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Benchmark 4 pilot review</title><style>
:root{{--ink:#1d232a;--muted:#5b6672;--line:#d9dee3;--bg:#f6f7f9;--card:#fff}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,system-ui,Segoe UI,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:28px 16px 80px}} h1{{font-size:28px;margin:0 0 6px}} h2{{margin:44px 0 10px;font-size:22px}}
.lead{{color:var(--muted);max-width:820px}} .card,.rule{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin:18px 0}}
.top{{display:flex;gap:8px;align-items:center;font-size:13px}} .prov{{font-weight:700}} .fam{{color:var(--muted)}}
.out{{margin-left:auto;padding:2px 8px;border-radius:12px;background:#fde8e8;color:#9b1c1c;font-weight:600}} .out.correct{{background:#e3f6e8;color:#17663a}}
h3{{font-size:17px;margin:8px 0 4px}} h4{{font-size:14px;margin:14px 0 6px;color:var(--muted)}} .meta{{color:var(--muted);margin:2px 0;font-size:14px}}
.why{{margin:10px 0}} .imgs{{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:16px;align-items:start}}
figure{{margin:0}} img{{max-width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}} figcaption{{font-size:12px;color:var(--muted)}}
pre{{background:#0f1720;color:#e6edf3;padding:12px;border-radius:8px;overflow:auto;max-height:340px;font-size:12px;white-space:pre-wrap;word-break:break-word}}
mark{{background:#ffd54a;color:#111;padding:0 2px;border-radius:2px}} dl{{margin:6px 0 0}} dt{{font-weight:600;margin-top:8px}} dd{{margin:2px 0 0}}
code{{background:#eef1f4;padding:1px 4px;border-radius:4px;font-size:13px}}
@media (max-width:760px){{.imgs{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>Benchmark 4 pilot review</h1>
<p class="lead">5 documents, 17 pages, 51 questions per provider. Final pilot scores: {score_line}. Each example shows the
page exactly as sent (an image-only PDF), where the answer is printed, what the provider returned for that spot, and why the
scorer gave the outcome it did.</p>
<h2>How a question is scored</h2>
<p class="lead">Every question has one answer printed on one page, stored with its row and column path (or footnote mark and
condition, step order, or formula structure). The scorer reads only the provider’s text for that page (plus the page before,
for a continued table) and gives one outcome: <b>correct</b> if the value is in the right cell under the full heading path;
<b>value_missing</b> if the value isn’t in the text; <b>wrong_association</b> if it is there but tied to the wrong row,
column, note or label; <b>reading_order</b> for steps out of order; <b>formula_lost</b> when a formula’s terms are there but
its structure isn’t; <b>unscoreable</b> for output it can’t read, which goes to a person.</p>
<h2>Examples by provider</h2>{''.join(cards)}
<h2>What the scorer learned during the pilot</h2>
<p class="lead">The first pilot runs flagged many answers as wrong that were right, just written in a form the scorer
didn’t read. Each case was checked by hand against the provider output and fixed in the scorer, never in the documents or
the answers. Every rule below has a control that must pass before any provider is scored: the format must score
<b>correct</b>, and the same output with a wrong value must not. All 757 controls pass, and the faithful transcript scores
255 of 255.</p>{rules}
</main></body></html>"""
    (OUT / 'index.html').write_text(page)
    print(OUT / 'index.html')


if __name__ == '__main__':
    main()
