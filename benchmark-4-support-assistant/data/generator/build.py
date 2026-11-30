"""python build.py [--only DOC_ID] [--set hard-1]
Builds Benchmark 4's documents into data/:
    documents/<id>.pdf        image-only PDF sent to providers (one 192 dpi page image per page, no text layer)
    questions.json            every question with the answer the scorer needs (value, row and column path, ...)
    reference-pages.json      a faithful transcript of every page, used for the scorer controls
    manifest.json             every document: house style, recreated public source, damage, pages, digest
Working files (clean and damaged page images, value crops for the readability check) go to generator/_build/.
Every page layout recreates a page of a public-domain US government document (sources/sources.json). Labels and
value ranges come from subjects.py; values are drawn from a seeded generator, and every printed value is read back
from the rendered page and compared with the record before the page is rasterized.

--set hard-1 builds only the hard-layouts set (subjects_hard.py) and adds it to the manifest, the questions and the
reference transcript, leaving every base document and its entries as they are."""
import argparse
import hashlib
import html
import io
import json
import math
import random
import re
import sys
from pathlib import Path

import pymupdf
from PIL import Image
from playwright.sync_api import sync_playwright

import subjects as S
import subjects_hard as SH

# The hard-layouts set shares the base set's formula and symbol tables; a symbol may not change meaning between them.
assert not set(SH.FORMULAS) & set(S.FORMULAS)
assert all(S.MEANING.get(k, v) == v for k, v in SH.MEANING.items())
S.FORMULAS.update(SH.FORMULAS)
S.MEANING.update(SH.MEANING)

HERE = Path(__file__).resolve().parent
DATA = HERE.parent
BUILD = HERE / '_build'
sys.path.insert(0, str(HERE.parents[2] / 'benchmark-1-scanned-docs-to-db' / 'data' / 'generator'))
import damage  # noqa: E402  (Benchmark 1's damage generator)

W, H, SCALE = 816, 1056, 2
STYLE = (HERE / 'style.css').read_text()
PROSE = json.loads((HERE / 'sources' / 'prose.json').read_text())
MATHJAX = 'https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js'
# A quarter of documents stay clean rasters; the rest take Benchmark 1's damage kinds in turn. Small print gets the
# milder version of each heavy kind, as in Benchmark 1, so every value stays readable.
CYCLE = [None, 'fax_hard', 'copy3', 'photo_blur', 'fax', 'phone', 'faded', 'copy3', 'fax_hard', 'lowres']
MILDER = {'fax_hard': 'fax', 'photo_blur': 'phone', 'copy3': 'scan', 'lowres': 'scan'}
SOURCE = {
    'faa': ('FAA Advisory Circular AC 43.13-1B, Acceptable Methods, Techniques, and Practices: Aircraft Inspection and Repair',
            'https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf'),
    'hb44': ('NIST Handbook 44 (2023), Specifications, Tolerances, and Other Technical Requirements for Weighing and Measuring Devices',
             'https://nvlpubs.nist.gov/nistpubs/hb/2023/NIST.HB.44-2023.pdf'),
    'nbs': ('NBS Handbook 100 (1966), Copper Wire Tables', 'https://nvlpubs.nist.gov/nistpubs/Legacy/hb/nbshandbook100.pdf'),
    'naca': ('NACA Report 1135 (1953), Equations, Tables, and Charts for Compressible Flow',
             'https://ntrs.nasa.gov/api/citations/19930091059/downloads/19930091059.pdf'),
    'doe': ('DOE-HDBK-1012/1-92, Thermodynamics, Heat Transfer, and Fluid Flow',
            'https://www.discountpdh.com/wp-content/themes/discountpdh/pdf-course/thermodynamics-heat-transfer-fluid-flow.pdf'),
}
# The pilot: one document per house style, chosen before any provider run so that together they cover all eight
# layout families, one clean raster and four damage kinds.
PILOT = {'mp-43-4d', 'hb-133-weights', 'nbs-121-steel', 'naca-r1290-subsonic', 'doe-1012-conduction'}
NUM = r'(?<![\w.]){}(?![\w]|\.\d)'
USED = set()
TAILS = set()  # the last 80 characters of every passage printed so far
SPOTS = {}  # claim id -> answer boxes on the damaged page, for the review page


def esc(value):
    return html.escape(str(value))


def fmt(value, dec):
    return f'{value:.{dec}f}'


def tex(e):
    if isinstance(e, str):
        return re.sub(r'_(\w+)', r'_{\1}', e)
    op, *args = e
    if op == 'fraction':
        return r'\frac{' + tex(args[0]) + '}{' + tex(args[1]) + '}'
    if op == 'sqrt':
        return r'\sqrt{' + tex(args[0]) + '}'
    return ' - '.join(tex(a) for a in args)


def plain_math(e):
    """The answer string recorded for a formula operand, in the pilot scorer's notation."""
    if isinstance(e, str):
        return e
    op, *args = e
    if op == 'fraction':
        return r'\frac{' + plain_math(args[0]) + '}{' + plain_math(args[1]) + '}'
    if op == 'sqrt':
        return r'\sqrt{' + plain_math(args[0]) + '}'
    return ' - '.join(plain_math(a) for a in args)


def symbols(e):
    return [e] if isinstance(e, str) else [s for a in e[1:] for s in symbols(a)]


# ---------------------------------------------------------------- tables

class Table:
    """A printed table: row labels (optionally in groups), column paths, values, footnote marks."""

    def __init__(self, doc, number, title, unit, rows, cols, values, *, groups=None, row_head='', marks=None,
                 notes=None, band=None, caution=None, caption=None, cont_caption=None, vertical=False):
        self.doc, self.number, self.title, self.unit = doc, number, title, unit
        self.rows, self.cols, self.values = rows, [c if isinstance(c, tuple) else (c,) for c in cols], values
        self.groups, self.row_head, self.marks, self.notes = groups, row_head, marks or {}, notes or []
        self.band, self.caution = band, caution
        self.caption, self.cont_caption = caption, cont_caption
        self.vertical = vertical  # data column headings printed sideways
        self.key = f't{len(doc.tables)}'
        doc.tables.append(self)

    def group_of(self, r):
        if not self.groups:
            return None
        start = 0
        for label, count in self.groups:
            if r < start + count:
                return label, start, count
            start += count

    def row_path(self, r):
        g = self.group_of(r)
        return [g[0], self.rows[r]] if g else [self.rows[r]]

    def head(self, ref=False):
        depth = max(len(c) for c in self.cols)
        label_cols = 2 if self.groups else 1
        out = []
        for level in range(depth):
            cells = []
            if level == 0:
                cells.append(f'<th rowspan="{depth}" colspan="{label_cols}">{esc(self.row_head)}</th>')
            i = 0
            while i < len(self.cols):
                path = self.cols[i]
                if len(path) <= level:
                    i += 1
                    continue
                j = i
                while j + 1 < len(self.cols) and len(self.cols[j + 1]) > level and self.cols[j + 1][:level + 1] == path[:level + 1]:
                    j += 1
                rowspan = depth - level if level == len(path) - 1 else 1
                attrs = (f' colspan="{j - i + 1}"' if j > i else '') + (f' rowspan="{rowspan}"' if rowspan > 1 else '')
                label = f'<span class="vh">{esc(path[level])}</span>' if self.vertical and not ref and level == len(path) - 1 else esc(path[level])
                cells.append(f'<th{attrs}>{label}</th>')
                i = j + 1
            out.append('<tr>' + ''.join(cells) + '</tr>')
        return '<thead>' + ''.join(out) + '</thead>'

    def body(self, r0, r1, ref=False):
        out = []
        if self.caution and not ref:
            out.append(f'<tr class="band"><td colspan="{len(self.cols) + 1}">{esc(self.caution)}</td></tr>')
        for r in range(r0, r1):
            cells = []
            g = self.group_of(r)
            if g and (r == g[1] or r == r0):
                span = min(g[1] + g[2], r1) - r
                cells.append(f'<th rowspan="{span}">{esc(g[0])}</th>')
            cells.append(f'<th>{esc(self.rows[r])}</th>' if ref else f'<th><span class="lbl">{esc(self.rows[r])}</span></th>')
            for c, value in enumerate(self.values[r]):
                mark = self.marks.get((r, c), '')
                sup = f'<sup>{mark}</sup>' if mark else ''
                key = f'{self.key}-{r}-{c}'
                self.doc.printed[key] = value + mark
                attr = '' if ref else f' data-v="{key}"'
                cells.append(f'<td{attr}>{esc(value)}{sup}</td>')
            out.append('<tr>' + ''.join(cells) + '</tr>')
        return '<tbody>' + ''.join(out) + '</tbody>'

    def html(self, r0=0, r1=None, *, head=True, continued=False, ref=False, cls='', bare=False):
        r1 = len(self.rows) if r1 is None else r1
        caption = '' if bare else self.cont_caption if continued else self.caption
        attrs = '' if ref else f' class="{cls}" data-ref="table" data-tid="{self.key}:{r0}:{r1}:{int(head)}:{int(continued)}:{int(bare)}"'
        return (f'<table{attrs}>' + (f'<caption>{caption}</caption>' if caption else '') + (self.head(ref) if head else '') +
                self.body(r0, r1, ref) + '</table>')

    def notes_html(self):
        if not self.notes:
            return ''
        def mark_first(n):  # the leading mark prints bold at near digit height, like the marks in the cells
            mark, rest = n.split(' ', 1)
            return f'<span class="nm">{esc(mark)}</span> {esc(rest)}'
        return '<div class="notes">' + ''.join(f'<p data-ref="text" data-note="{self.key}-{i}">{mark_first(n)}</p>'
                                               for i, n in enumerate(self.notes)) + '</div>'


def grid(rng, nrows, ncols, lo, hi, dec):
    """Values that rise down the rows (sizes get bigger) with each column its own share of the row's level."""
    share = [rng.uniform(0.62, 1.0) for _ in range(ncols)]
    if rng.random() < 0.5:
        share.sort()
    values = []
    for r in range(nrows):
        level = lo + (hi - lo) * ((r + rng.uniform(0.15, 0.85)) / nrows) ** 1.35
        row = []
        for c in range(ncols):
            v = max(level * share[c] * rng.uniform(0.94, 1.06), lo * 0.6)
            row.append(fmt(v, dec))
        values.append(row)
    return values


def blank_out(rng, values, share=0.08):
    """Leave some cells empty (printed as a dash), as real lookup tables do."""
    for row in values:
        for c in range(len(row)):
            if rng.random() < share:
                row[c] = '—'
    return values


def irregular(cols, top='Rated values'):
    """Uneven headings that follow whole column groups: a top heading over every group but the last, or (for tables
    that already have three levels) the last group printed without its middle level. A group is never split, and
    every column keeps its full meaning."""
    cols = [c if isinstance(c, tuple) else (c,) for c in cols]
    last = cols[-1][0]
    if len({len(c) for c in cols}) == 1 and len(cols[0]) >= 3:
        tail = cols[-1][:2]
        if len({c[0] for c in cols}) > 1:  # several top groups: the last one prints without its middle level
            return [c[:1] + c[2:] if c[0] == last else c for c in cols]
        return [c[1:] if c[:2] == tail else c for c in cols]  # one umbrella heading: the last band sits outside it
    return [(top, *c) if c[0] != last else c for c in cols]


def unique_cells(table, page_text, rows=None, cols=None):
    """Cells whose value is printed nowhere else on the page, so a lost cell can't be found by luck."""
    labels = [x for t in table.doc.tables for x in (*t.rows, *(y for c in t.cols for y in c), *(g for g, _ in t.groups or []), t.title, t.number)]
    labels += [v for t in table.doc.tables if t is not table for row in t.values for v in row]  # other tables' values too
    page_text = page_text + ' ' + ' '.join(map(str, labels))  # an answer must not hide inside a label such as 1/16
    counts = {'—': 99}
    for row in table.values:
        for v in row:
            counts[v] = counts.get(v, 0) + 1
    out = []
    for r in rows if rows is not None else range(len(table.rows)):
        for c in cols if cols is not None else range(len(table.cols)):
            v = table.values[r][c]
            if v == '—':
                continue
            enough = sum(ch.isdigit() for ch in v) >= 2  # a lone digit turns up in step and clause numbers
            if enough and counts[v] == 1 and not re.search(NUM.format(re.escape(v)), page_text) and float(v) != 0:
                out.append((r, c))
    return out


def neighbour(table, r, c):
    for dc in (1, -1, 2, -2):
        if 0 <= c + dc < len(table.cols) and table.values[r][c + dc] not in (table.values[r][c], '—'):
            return table.values[r][c + dc]
    return table.values[r - 1 if r else r + 1][c]


# ---------------------------------------------------------------- questions

def lower(s):
    """Sentence-case a label for use mid-sentence; leave Title Case names and acronyms alone."""
    if not s or s[:2].isupper() or sum(w[:1].isupper() for w in s.split()) > 1:
        return s
    return s[0].lower() + s[1:]


TABLE_Q = [
    'What is the {col} for {row} in the {title} table of the {subject}?',
    'In the {subject} table of {title}, what {col} is listed for {row}?',
    '{Title} in the {subject}: what value is given for {row} under {col}?',
    'For {row}, what does the {subject} table of {title} give as the {col}?',
    'Look up {row} in the {subject} table of {title}. What is the {col}?',
    'Which {col} value applies to {row} in the {title} table of the {subject}?',
]  # every question names its table: a page can hold two tables with the same row or column labels
NOTE_Q = [
    'What is the {col} for {row} in the {title} table when {qualifier}, according to the {subject}?',
    'If {qualifier}, what {col} applies to {row} in the {subject} table of {title}?',
    'In the {subject} table of {title}, what is the {col} for {row} if {qualifier}?',
    'For {row} where {qualifier}, which {col} does the {subject} table of {title} give?',
]
ORDER_Q = [
    'During {stage} in the {subject}, what is the step right after "{before}"?',
    'In the {subject} {stage} procedure, what do I do once I {before}?',
    'What follows "{before}" in the {stage} steps of the {subject}?',
    'For {stage} ({subject}), which step comes next after I {before}?',
]
FORMULA_Q = {
    'numerator': ['In the {subject}, what is the numerator of the {label} formula?',
                  'What gets divided in the {label} expression in the {subject}?'],
    'denominator': ['What is the denominator of the {label} formula in the {subject}?',
                    'In the {subject}, what is the {label} expression divided by?'],
    'subtrahend': ['In the {label} formula of the {subject}, what is subtracted in the numerator?',
                   'Which term is taken away in the numerator of the {label} expression in the {subject}?'],
}


def phrase(rng, used, pool, **kw):
    kw = {**kw, 'Title': kw.get('title', '')[:1].upper() + kw.get('title', '')[1:]}
    for _ in range(40):
        q = rng.choice(pool).format(**kw)
        if q not in used:
            used.add(q)
            return q
    raise ValueError('ran out of question phrasings')


def col_words(table, c):
    path = [re.sub(r'\s*\([^)]*\)$', '', x) for x in table.cols[c]]  # drop "(Btu/lbm)" from the spoken name
    return ', '.join(lower(x) for x in path)


def row_words(table, r):
    label = table.rows[r]
    if re.fullmatch(r'[-\d.]+', label) and table.row_head:  # a bare number needs its heading: "gage 21", "M = 0.83"
        head = table.row_head
        label = f'{head} = {label}' if len(head) <= 2 else f'{lower(head)} {label}'
    g = table.group_of(r)
    return f'{label} ({g[0].lower()})' if g else label


# ---------------------------------------------------------------- documents

class Doc:
    def __init__(self, style, spec, index, title, subject):
        self.style, self.spec, self.index, self.id, self.title, self.subject = style, spec, index, spec['id'], title, subject
        self.rng = random.Random(int(hashlib.sha1(self.id.encode()).hexdigest(), 16) % 10 ** 8)
        self.pages, self.claims, self.tables, self.printed, self.used_q = [], [], [], {}, set()
        pool = PROSE.get(style, {})
        topic = spec.get('topic', next(iter(pool), None))
        own = list(pool[topic]['passages']) if pool else []
        rest = [x for t, v in pool.items() if t != topic for x in v['passages']]
        self.rng.shuffle(own)
        self.rng.shuffle(rest)
        self.prose = own + rest  # the document's own topic first, then the rest of its source
        if style == 'nbs':  # the wire-table handbook has little running text; borrow the AC 43.13 wiring chapter
            extra = list(PROSE['faa']['wiring']['passages']) + list(PROSE['faa']['general']['passages'])
            self.rng.shuffle(extra)
            self.prose += extra
        self.formula = {}

    def page(self, body, *, fill=None, landscape=False, header=('', ''), footer=('', '')):
        """fill: number of prose slots on the page (marked <div data-slot> in body)."""
        self.pages.append(dict(body=body, landscape=landscape, header=header, footer=footer))
        return len(self.pages)

    def claim(self, page, family, kind, question, value, *, unit='', row=(), column=(), table=None, **extra):
        q = {'id': f'{self.id}-q{len(self.claims) + 1:02d}', 'document': self.id, 'page': page, 'family': family,
             'question': question, 'kind': kind, 'value': value, 'unit': unit, 'row': list(row), 'column': list(column),
             'qualifier': extra.pop('qualifier', ''), 'table_id': table.number if table else extra.pop('table_id', ''),
             'table_title': table.title if table else extra.pop('table_title', ''), **extra}
        self.claims.append(q)

    def table_claims(self, page, family, table, n, page_text, rows=None, cols=None):
        cells = unique_cells(table, page_text, rows, cols)
        if family == 'dense':  # ask where a neighbouring cell differs by under 3%, so a one-column slip still looks right
            close = [(r, c) for r, c in cells if abs(float(neighbour(table, r, c)) - float(table.values[r][c])) < 0.03 * abs(float(table.values[r][c]))]
            cells = close if len(close) >= n else cells
        if len(cells) < n:
            raise ValueError(f'{self.id}: only {len(cells)} unique cells in {table.title}')
        self.rng.shuffle(cells)
        picked = []
        for strict in (True, False):  # spread over different rows and columns where the table allows it
            for r, c in cells:
                if len(picked) < n and (r, c) not in picked and not (strict and any(r == pr or c == pc for pr, pc in picked)):
                    picked.append((r, c))
        for r, c in picked:
            # the answer's column path as printed, minus a unit written into a heading: "Enthalpy (Btu/lbm)" -> "Enthalpy"
            column = [re.sub(r'\s*\(' + re.escape(table.unit) + r'\)$', '', x) for x in table.cols[c]] if table.unit else list(table.cols[c])
            q = phrase(self.rng, self.used_q, TABLE_Q, col=col_words(table, c), row=row_words(table, r),
                       title=lower(table.title), subject=self.subject)
            extra = {'header_page': page - 1} if family == 'continuation' else {}
            self.claim(page, family, 'table', q, table.values[r][c], unit=table.unit, row=table.row_path(r),
                       column=column, table=table, decoy=neighbour(table, r, c), **extra)

    def note_claims(self, page, table, conditions, marks, page_text):
        """Mark two cells; each note gives the value that applies to its cell under one shared condition. Both notes
        name the same condition, so only the mark tells a reader which note belongs to which cell."""
        conditions = [conditions[0]] * len(conditions)
        cells = unique_cells(table, page_text)
        self.rng.shuffle(cells)
        chosen = []
        for r, c in cells:
            if all(r != pr and c != pc for pr, pc in chosen):
                chosen.append((r, c))
            if len(chosen) == len(conditions):
                break
        first = next(v for row in table.values for v in row if v != '—')
        dec = len(first.split('.')[1]) if '.' in first else 0
        # a note value must not appear anywhere else in the document's tables
        page_text = page_text + ' ' + ' '.join(v for t in self.tables for row in t.values for v in row)
        page_text += ' ' + ' '.join(x for t in self.tables for x in (*t.rows, *(y for c in t.cols for y in c), *(g for g, _ in t.groups or [])))
        notes = []
        for (r, c), cond, mark in zip(chosen, conditions, marks):
            base = float(table.values[r][c])
            step = 10 ** -dec
            for attempt in range(400):
                factor = self.rng.choice([0.72, 0.8, 0.86, 1.15, 1.22, 1.3]) + attempt * 0.01
                v = fmt(max(base * factor, base + step if factor > 1 else step), dec)
                if v != table.values[r][c] and not any(v in row for row in table.values) and not re.search(NUM.format(re.escape(v)), page_text) and sum(ch.isdigit() for ch in v) >= 2 \
                        and v not in (n[1] for n in notes):
                    break
            else:
                raise ValueError(f'{self.id}: no free value for a note in {table.title}')
            table.marks[(r, c)] = mark
            notes.append((mark, v, cond, r, c))
        phrasing = ['{m} {v} {u} when {c}.', '{m} Use {v} {u} if {c}.', '{m} Reduce to {v} {u} when {c}.',
                    '{m} {v} {u} applies if {c}.']
        for mark, v, cond, r, c in notes:
            text = self.rng.choice(phrasing).format(m=mark, v=v, u=table.unit, c=cond)
            if 'Reduce' in text and float(v) > float(table.values[r][c]):
                text = text.replace('Reduce to', 'Increase to')
            table.notes.append(text)
            q = phrase(self.rng, self.used_q, NOTE_Q, col=col_words(table, c), row=row_words(table, r),
                       qualifier=cond, title=lower(table.title), subject=self.subject)
            other = next(n for n in notes if n[0] != mark)[1] if len(notes) > 1 else table.values[r][c]
            self.claim(page, 'footnote', 'table', q, v, unit=table.unit, row=table.row_path(r), column=table.cols[c],
                       table=table, qualifier=cond, base_value=table.values[r][c], marker=mark, decoy=other)

    def order_claims(self, page, procedures, per_stage):
        headings = [p[0] for p in procedures]
        for stage, steps in procedures:
            targets = self.rng.sample(range(2, len(steps)), per_stage)
            for k in sorted(targets):
                target, before, lead = steps[k], steps[k - 1], steps[k - 2]
                others = [s for i, s in enumerate(steps) if i not in (k, k - 1, k - 2)]
                q = phrase(self.rng, self.used_q, ORDER_Q, stage=lower(stage), subject=self.subject, before=lower(before))
                self.claim(page, 'columns', 'order', q, target, row=[stage], column=['next step'], lead=lead, before=before,
                           headings=headings, other_actions=others, decoy=steps[k + 1] if k + 1 < len(steps) else steps[k - 3],
                           table_id='', table_title=stage)

    def formula_claims(self, page, formulas):
        headings = [f[0] for f in formulas]
        for label, lhs, e in formulas:
            num, den = e[1], e[2]
            if not isinstance(num, str) and num[0] == '-':
                role = self.rng.choice(['numerator', 'subtrahend'])
            else:
                role = 'denominator'
            value = {'numerator': plain_math(num), 'denominator': plain_math(den),
                     'subtrahend': plain_math(num[2]) if role == 'subtrahend' else ''}[role]
            decoy = plain_math(den if role != 'denominator' else num)
            q = phrase(self.rng, self.used_q, FORMULA_Q[role], label=lower(label), subject=self.subject)
            self.claim(page, 'equation', 'formula', q, value, row=[label], column=[role], expression=e, headings=headings,
                       decoy=decoy, table_id='', table_title=label)


FIGURE = ('<svg viewBox="0 0 220 90" width="100%" height="80"><g fill="none" stroke="#222" stroke-width="2">'
          '<rect x="20" y="30" width="120" height="26"/><path d="M140 43h50M190 30v26M10 43h10"/>'
          '<circle cx="60" cy="43" r="7"/><circle cx="100" cy="43" r="7"/><path d="M60 30v-14h40v14"/></g></svg>')


def slot(n=1):
    return ''.join('<div data-slot></div>' for _ in range(n))


def equation_html(label, lhs, e, number=None, tag=None):
    latex = f'{lhs} = {tex(e)}'
    num = f'<span class="num">({number})</span>' if number else ''
    tg = f'<span class="tag">[{tag}]</span>' if tag else ''
    return (f'<p class="eqlabel" data-ref="text">{esc(label)}</p>'
            f'<div class="eq" data-ref="eq" data-latex="{esc(latex)}">\\[{esc(latex)}\\]{tg}{num}</div>')


def where_html(e):
    names = list(dict.fromkeys(symbols(e)))
    items = ''.join(f'<p>\\({tex(s)}\\) = {esc(S.MEANING.get(s, "measured value"))}</p>' for s in names)
    plain = 'where:\n' + '\n'.join(f'{s} = {S.MEANING.get(s, "measured value")}' for s in names)
    return f'<div class="where" data-ref="text" data-plain="{esc(plain)}"><p>where:</p>{items}</div>'


# ---------------------------------------------------------------- house styles

def faa(spec, index):
    d = Doc('faa', spec, index, spec['title'], f"{spec['number']} {lower(spec['title'])} practices")
    ch, n = spec['chapter'], index + 2
    head = lambda p: (spec['date'], spec['number'])
    foot = lambda p: (f'Par {ch}-{40 + 3 * p}', f'Page {ch}-{8 + p}')
    tno = iter(range(n, 99))

    def caption(title, unit, num):
        return f'TABLE {ch}-{num}. {esc(title)} ({esc(unit)})'

    # page 1: numbered paragraphs, lookup table set into the columns
    s = spec['lookup']
    num = next(tno)
    t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
              blank_out(d.rng, grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec'])), row_head='Size',
              caution=s.get('caution'), caption=caption(s['title'], s['unit'], num))
    p = d.page(f'<h2 data-ref="text">{esc(spec["section"])}</h2><div class="cols">{slot(2)}{t.html(cls="plain")}{slot(2)}</div>',
               header=head(1), footer=foot(1))
    d.table_claims(p, 'lookup', t, 2, ' '.join(head(1) + foot(1)))

    # page 2: a procedure whose steps run across the column break, and a table with qualifying notes
    s = spec['footnote']
    num = next(tno)
    t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
              grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), row_head='Size',
              caption=caption(s['title'], s['unit'], num))
    d.note_claims(3 - 1, t, s['notes'], ['¹', '²'], ' '.join(head(2) + foot(2)))
    caution = next((x['text'] for x in d.prose if x['text'].startswith(('CAUTION', 'NOTE'))), 'CAUTION: Do not reuse parts that show damage.')
    caution = re.sub(r'^(?:CAUTION|NOTE)[:.]?\s*', '', caution).split('. ')[0].rstrip('.') + '.'
    def steps_html(k, steps):
        out = ''
        for i, step in enumerate(steps, 1):
            out += f'<p class="step" data-ref="text">({i}) {esc(step)}.</p>'
            if k == 0 and i == 3:  # a boxed caution and a figure interrupt the first procedure
                out += (f'<div class="caution" data-ref="text">CAUTION: {esc(caution)}</div>'
                        f'<figure class="fig">{FIGURE}<figcaption data-ref="text">Figure {ch}-{n + 1}. Typical installation</figcaption></figure>')
        return out
    proc = ''.join(f'<p class="stage" data-ref="text">{esc(stage)}</p>' + steps_html(k, steps)
                   for k, (stage, steps) in enumerate(spec['procedures']))
    p = d.page(f'<div class="cols">{slot(1)}{proc}{slot(1)}{t.html()}{t.notes_html()}{slot(2)}</div>', header=head(2), footer=foot(2))
    d.order_claims(p, spec['procedures'], 2)

    # page 3: grouped headers across the full width
    s = spec['hierarchy']
    num = next(tno)
    t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
              grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), groups=s['groups'], row_head='Size',
              caption=caption(s['title'], s['unit'], num))
    t.cols = irregular(t.cols, 'Rated values')
    p = d.page(f'<div class="cols">{slot(2)}<div class="span">{t.html()}</div>{slot(4)}</div>', header=head(3), footer=foot(3))
    d.table_claims(p, 'hierarchy', t, 3, ' '.join(head(3) + foot(3)))

    if 'continuation' in spec:  # pages 4-5: a long table that breaks across the page without repeating its headers
        s = spec['continuation']
        num = next(tno)
        t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
                  grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), row_head='Part',
                  caption=caption(s['title'], s['unit'], num), cont_caption=f'TABLE {ch}-{num}. (CONTINUED)')
        split = len(s['rows']) // 2
        p4 = d.page(f'<div class="cols">{slot(4)}<div class="span">{t.html(0, split)}</div></div>', header=head(4), footer=foot(4))
        mid = split + (len(s['rows']) - split + 1) // 2  # the continued rows print as two blocks side by side
        pair = f'<div class="pair">{t.html(split, mid, head=False, continued=True)}{t.html(mid, None, head=False, continued=True, bare=True)}</div>'
        p5 = d.page(f'<div class="cols"><div class="span">{pair}</div>{slot(4)}</div>', header=head(5), footer=foot(5))
        d.table_claims(p4, 'lookup', t, 1, ' '.join(head(4) + foot(4)), rows=range(split))
        d.table_claims(p5, 'continuation', t, 3, ' '.join(head(5) + foot(5)), rows=range(split, len(s['rows'])))
    else:  # page 4: a chart printed sideways
        s = spec['rotation']
        num = next(tno)
        t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
                  grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), row_head='Item',
                  caption=caption(s['title'], s['unit'], num), vertical=True)
        h, f = head(4), foot(4)
        body = (f'<header data-ref="text"><span>{h[0]}</span><span>{h[1]}</span></header>'
                f'<div class="inner">{t.html()}</div><footer data-ref="text"><span>{f[0]}</span><span>{f[1]}</span></footer>')
        p = d.page(body, landscape='cw' if index % 2 else 'ccw')
        d.table_claims(p, 'rotation', t, 4, ' '.join(h + f))
    return d


def hb44(spec, index):
    d = Doc('hb44', spec, index, f"Handbook 133 – {spec['title']}", f"Handbook 133 {spec['subject'].lower()} code")
    sec = spec['number']
    head = lambda p: ('Handbook 133 – 2024', f"{sec}. {spec['subject']}")
    foot = lambda p: (f'{sec[0]}-{60 + 7 * index + p}', '')
    numbers = iter(range(1, 9))

    def table(s, **kw):
        num = next(numbers)
        return Table(d, f'Table {num}', s['title'], s['unit'], s['rows'], s['cols'],
                     grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']),
                     caption=f'Table {num}.<br> {esc(s["title"])} ({esc(s["unit"])})',
                     cont_caption=f'Table {num}. {esc(s["title"])} ({esc(s["unit"])}) – Continued', **kw)

    t = table(spec['hierarchy'], groups=spec['hierarchy']['groups'], row_head='Nominal value')
    t.cols = irregular(t.cols)
    p = d.page(f'{slot(3)}{t.html()}<p class="added" data-ref="text">(Amended {2004 + index}) (Amended {2015 + index})</p>{slot(3)}',
               header=head(1), footer=foot(1))
    d.table_claims(p, 'hierarchy', t, 3, ' '.join(head(1) + foot(1)))

    t1 = table(spec['footnote'], row_head='Device')
    t2 = table(spec['lookup'], row_head='Nominal value')
    t2.values = blank_out(d.rng, t2.values, 0.12)
    d.note_claims(2, t1, spec['footnote']['notes'], ['*', '†'], ' '.join(head(2) + foot(2)))
    p = d.page(f'{slot(2)}{t1.html()}{t1.notes_html()}{slot(2)}{t2.html(cls="plain")}{slot(2)}', header=head(2), footer=foot(2))
    d.table_claims(p, 'lookup', t2, 2, ' '.join(head(2) + foot(2)) + ' ' + ' '.join(t1.notes))

    if 'rotation' in spec:
        t = table(spec['rotation'], row_head='Type of device', vertical=True)
        h, f = head(3), foot(3)
        body = (f'<header data-ref="text"><span>{h[0]}</span><span>{h[1]}</span></header>'
                f'<div class="inner">{t.html()}<p class="added" data-ref="text">(Table Added {1990 + index}) (Amended {2012 + index})</p></div>'
                f'<footer data-ref="text"><span>{f[0]}</span><span></span></footer>')
        p = d.page(body, landscape='cw' if index % 2 else 'ccw')
        d.table_claims(p, 'rotation', t, 4, ' '.join(h + f))
    else:
        s = spec['continuation']
        t = table(s, row_head='Device')
        split = len(s['rows']) // 2
        p3 = d.page(f'{slot(4)}{t.html(0, split)}', header=head(3), footer=foot(3))
        mid = split + (len(s['rows']) - split + 1) // 2
        pair = f'<div class="pair">{t.html(split, mid, head=False, continued=True)}{t.html(mid, None, head=False, continued=True, bare=True)}</div>'
        p4 = d.page(f'{pair}{slot(4)}', header=head(4), footer=foot(4))
        d.table_claims(p3, 'lookup', t, 1, ' '.join(head(3) + foot(3)), rows=range(split))
        d.table_claims(p4, 'continuation', t, 3, ' '.join(head(4) + foot(4)), rows=range(split, len(s['rows'])))
    return d


AWG_ALL = ['0000', '000', '00', '0'] + [str(n) for n in range(1, 31)]


def awg_diameter(g):
    n = -(len(g) - 1) if set(g) == {'0'} else int(g)
    return 5 * 92 ** ((36 - n) / 39)


def nbs(spec, index):
    d = Doc('nbs', spec, index, spec['title'], spec['title'].lower())
    head = lambda p: (spec['title'].upper(), '')
    foot = lambda p: (str(10 + 3 * index + p), '')

    # page 1: two columns of text with labelled formulas
    forms = S.FORMULAS[spec['id']]
    blocks = ''.join(equation_html(*f) + where_html(f[2]) + slot(1) for f in forms)
    p = d.page(f'<div class="cols">{slot(2)}{blocks}{slot(1)}</div>', header=head(1), footer=foot(1))
    d.formula_claims(p, forms)

    # page 2: the wire table, small print with grouped headers
    s = spec['dense']
    start = 4 + index % 5  # the hard set's documents reuse the same five gage ranges
    gauges = AWG_ALL[start:start + 26]
    temps = s['temps']
    cols = [(name, unit) for name, unit in s['extra']] + [(s['head'], t) for t in temps]
    rng = d.rng
    k = rng.uniform(0.8, 1.25)
    values = []
    for g in gauges:
        dia = awg_diameter(g) * rng.uniform(0.985, 1.015)
        area = dia ** 2
        r20 = s['lo'] + (s['hi'] - s['lo']) * 0 + 10370 * k / area * (s['hi'] / 16.0)
        row = [fmt(dia, 1), fmt(area, 0), fmt(area * 0.003027 * k, 3 if area < 4000 else 1), fmt(1000 / max(area * 0.003027 * k, 1e-9), 1)]
        for i, _ in enumerate(temps):
            row.append(f'{r20 * (0.93 + 0.031 * i * rng.uniform(0.97, 1.03)):.5g}')
        values.append(row)
    for row in values:
        for i, v in enumerate(row):
            if 'e' in v:
                row[i] = fmt(float(v), 4)
    t = Table(d, f'TABLE {3 + index}', s['title'], s['unit'], gauges, cols, values, row_head='Gage',
              caption=f'TABLE {3 + index}. {esc(s["title"])}')
    p = d.page(f'{t.html()}<div class="notes" data-ref="text"><p>Resistance in ohms at the temperatures shown; values are for the nominal diameter.</p></div>{slot(1)}',
               header=head(2), footer=foot(2))
    d.table_claims(p, 'dense', t, 3, ' '.join(head(2) + foot(2)), cols=range(len(s['extra']), len(cols)))

    # page 3: a table with numbered qualifying notes, then text
    s = spec['footnote']
    t = Table(d, f'TABLE {9 + index}', s['title'], s['unit'], s['rows'], s['cols'],
              grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), row_head='Material',
              caption=f'TABLE {9 + index}. {esc(s["title"])} ({esc(s["unit"])})')
    d.note_claims(3, t, s['notes'], ['¹', '²'], ' '.join(head(3) + foot(3)))
    p = d.page(f'<div class="cols">{slot(2)}<div class="span">{t.html()}{t.notes_html()}</div>{slot(4)}</div>', header=head(3), footer=foot(3))
    return d


def flow(gamma, kind, m):
    g = gamma
    f = 1 + (g - 1) / 2 * m * m
    if kind == 'shock':
        m2 = math.sqrt((1 + (g - 1) / 2 * m * m) / (g * m * m - (g - 1) / 2))
        p21 = 1 + 2 * g / (g + 1) * (m * m - 1)
        r21 = (g + 1) * m * m / ((g - 1) * m * m + 2)
        t21 = p21 / r21
        pt = r21 ** (g / (g - 1)) * (1 / p21) ** (1 / (g - 1))
        return [m2, p21, r21, t21, pt, pt * (1 + (g - 1) / 2 * m2 * m2) ** (g / (g - 1)) / f ** (g / (g - 1)), m2 / m, 1 / p21]
    p = f ** (-g / (g - 1))
    rho = f ** (-1 / (g - 1))
    t = 1 / f
    beta = math.sqrt(abs(m * m - 1))
    q = g / 2 * m * m * p
    area = (1 / m) * ((2 / (g + 1)) * f) ** ((g + 1) / (2 * (g - 1)))
    va = m * math.sqrt(((g + 1) / 2) / f)
    return [p, rho, t, beta, q, area, va, p * area]


def naca(spec, index):
    d = Doc('naca', spec, index, spec['title'], f"{spec['title'].lower()} ({spec['gas']}, γ = {spec['gamma']})")
    g = float(spec['gamma'])
    head = lambda p: (f"Equations, tables, and charts for {spec['gas']}", str(600 + 5 * index + p))
    foot = lambda p: ('', '')

    # page 1: two columns of numbered equations; three carry a label and are asked about
    forms = S.FORMULAS[spec['id']]
    extra = [r'\frac{p}{p_t}=\left(1+\frac{\gamma-1}{2}M^2\right)^{-\frac{\gamma}{\gamma-1}}',
             r'\frac{\rho}{\rho_t}=\left(1+\frac{\gamma-1}{2}M^2\right)^{-\frac{1}{\gamma-1}}',
             r'\frac{T}{T_t}=\left(1+\frac{\gamma-1}{2}M^2\right)^{-1}', r'\frac{q}{p}=\frac{\gamma}{2}M^2',
             r'\frac{A}{A_c}=\frac{1}{M}\left[\frac{2}{\gamma+1}\left(1+\frac{\gamma-1}{2}M^2\right)\right]^{\frac{\gamma+1}{2(\gamma-1)}}',
             r'\beta=\sqrt{M^2-1}', r'\frac{V}{a_c}=M\sqrt{\frac{\gamma+1}{2}\left(1+\frac{\gamma-1}{2}M^2\right)^{-1}}',
             r'\frac{p_2}{p_1}=\frac{2\gamma M^2-(\gamma-1)}{\gamma+1}', r'\frac{\rho_2}{\rho_1}=\frac{(\gamma+1)M^2}{(\gamma-1)M^2+2}',
             r'M_2^2=\frac{(\gamma-1)M^2+2}{2\gamma M^2-(\gamma-1)}']
    tags = ['isen, perf', 'adiab, perf', 'isen, perf', 'perf', 'isen, perf', '', 'adiab, perf', 'perf', 'perf', 'adiab, perf']
    order = list(range(len(extra)))
    d.rng.shuffle(order)
    parts, n = [], 40 + 11 * index
    for i, j in enumerate(order):
        n += 1
        parts.append(f'<div class="eq" data-ref="eq" data-latex="{esc(extra[j])}">\\[{esc(extra[j])}\\]'
                     f'<span class="tag">{"[" + tags[j] + "]" if tags[j] else ""}</span><span class="num">({n})</span></div>')
        if i in (2, 5, 8):
            f = forms[(i - 2) // 3]
            n += 1
            parts.append(equation_html(*f, number=n, tag='perf'))
    p = d.page(f'<div class="eqs">{"".join(parts)}</div>', header=head(1), footer=foot(1))
    d.formula_claims(p, forms)

    # pages 2-3: the flow table; the second page carries on without the column headings
    kind = 'shock' if spec['regime'] == 'NORMAL SHOCK' else 'isen'
    if kind == 'shock':
        cols = ['M2', 'p2/p1', 'ρ2/ρ1', 'T2/T1', 'pt2/pt1', 'p1/pt2', 'M2/M1', 'p1/p2']
    else:
        cols = ['p/P', 'ρ/ρt', 'T/Tt', 'β', 'q/P', 'A/Ac', 'V/ac', 'pA/PAc']
    step = 0.01 if spec['hi'] - spec['lo'] <= 1.0 else 0.02
    start = spec['lo'] + (0.30 if kind == 'isen' and spec['lo'] == 0 else step)
    machs = [round(start + i * step, 2) for i in range(116)]
    values = [[f'{v:.4f}' if v < 10 else f'{v:.3f}' for v in flow(g, kind, m)] for m in machs]
    roman = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'][index]
    t = Table(d, f'TABLE {roman}', spec['regime'].lower(), '', [f'{m:.2f}' for m in machs], cols, values, row_head='M1' if kind == 'shock' else 'M',
              caption=f'TABLE {roman}.—{spec["regime"]}<br> <small>γ = {spec["gamma"]}</small>',
              cont_caption=f'TABLE {roman}.—{spec["regime"]}—Continued<br> <small>γ = {spec["gamma"]}</small>')
    t.title = f'{spec["regime"].lower()}'
    p2 = d.page(t.html(0, 58), header=head(2), footer=foot(2))
    p3 = d.page(t.html(58, None, head=False, continued=True), header=head(3), footer=foot(3))
    d.table_claims(p2, 'dense', t, 2, ' '.join(head(2)), rows=range(0, 58))
    d.table_claims(p3, 'continuation', t, 3, ' '.join(head(3)), rows=range(58, 116))
    return d


def steam(rng, kind, rows):
    """Plausible property values for the DOE handbook's steam-table excerpts."""
    out = []
    for key in rows:
        x = float(key)
        if kind == 'press':
            temp = 212 + 115 * math.log(x / 14.7) ** 1.0 * rng.uniform(0.99, 1.01) if x > 14.7 else 212.0
            press = x
        else:
            temp = x
            press = 14.696 * math.exp(13.5 * (1 - 671.67 / (temp + 459.67))) * rng.uniform(0.995, 1.005)
        vf = 0.01602 + (temp - 32) * 1.2e-5
        vg = 0.5956 * (temp + 459.67) / max(press, 0.08) * 0.98
        hf = (temp - 32) * 1.0 * rng.uniform(0.998, 1.002)
        hfg = 1094.0 - 0.58 * (temp - 32)
        sf = math.log((temp + 459.67) / 491.67)
        sfg = hfg / (temp + 459.67)
        first = f'{temp:.2f}' if kind == 'press' else f'{press:.4g}'
        out.append([first, f'{vf:.5f}', f'{vg - vf:.4g}', f'{vg:.4g}', f'{hf:.1f}', f'{hfg:.1f}', f'{hf + hfg:.1f}',
                    f'{sf:.4f}', f'{sfg:.4f}', f'{sf + sfg:.4f}'])
    return out


def doe(spec, index):
    d = Doc('doe', spec, index, spec['title'], f"{spec['module']} handbook section on {lower(spec['title'])}")
    head = lambda p: (spec['module'], spec['chapter'])
    foot = lambda p: ('Rev. 0', f'Page {20 + 9 * index + p}', spec['code'])
    footer_text = lambda p: ' '.join(foot(p))
    forms = S.FORMULAS[spec['id']]
    chapter_no = index + 1

    # page 1: running text with three numbered equations and their symbol lists
    blocks = ''.join(slot(1) + equation_html(*f, number=f'{chapter_no}-{20 + i}') + where_html(f[2]) for i, f in enumerate(forms))
    p = d.page(f'{blocks}{slot(1)}', header=head(1), footer=foot(1))
    d.formula_claims(p, forms)

    # page 2: property table with grouped headings
    s = spec['table']
    kind = 'press' if 'pressure' in s['title'] else 'temp'
    values = steam(d.rng, kind, s['rows'])
    first = ('Temp °F',) if kind == 'press' else ('Abs press psia',)
    cols = [first, ('Specific volume (ft3/lbm)', 'Sat. liquid'), ('Specific volume (ft3/lbm)', 'Evap.'), ('Specific volume (ft3/lbm)', 'Sat. vapor'),
            ('Enthalpy (Btu/lbm)', 'Sat. liquid'), ('Enthalpy (Btu/lbm)', 'Evap.'), ('Enthalpy (Btu/lbm)', 'Sat. vapor'),
            ('Entropy (Btu/lbm-°R)', 'Sat. liquid'), ('Entropy (Btu/lbm-°R)', 'Evap.'), ('Entropy (Btu/lbm-°R)', 'Sat. vapor')]
    t = Table(d, f'Table A-{chapter_no}', s['title'], s['unit'], s['rows'], cols, values, row_head=s['key'],
              caption=f'Table A-{chapter_no}: {esc(s["title"])}')
    p = d.page(f'{slot(2)}{t.html()}{slot(2)}', header=head(2), footer=foot(2))
    d.table_claims(p, 'hierarchy', t, 3, ' '.join(head(2)) + ' ' + footer_text(2), cols=range(4, 7))

    # page 3: text and a short lookup table
    s = spec['lookup']
    t = Table(d, f'Table {chapter_no + 4}', s['title'], s['unit'], s['rows'], s['cols'],
              blank_out(d.rng, grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), 0.1), row_head='',
              caption=f'Table {chapter_no + 4}: {esc(s["title"])} ({esc(s["unit"])})')
    p = d.page(f'{slot(3)}{t.html(cls="plain")}{slot(3)}', header=head(3), footer=foot(3))
    d.table_claims(p, 'lookup', t, 3, ' '.join(head(3)) + ' ' + footer_text(3))
    return d


def faa_hard(spec, index):
    """Three pages in the maintenance-practices style: a footnoted table set among procedure steps, then a long table
    that breaks across the page without repeating its headings."""
    d = Doc('faa', spec, index, spec['title'], f"{spec['number']} {lower(spec['title'])} practices")
    ch, n = spec['chapter'], index + 3
    head = lambda p: (spec['date'], spec['number'])
    foot = lambda p: (f'Par {ch}-{52 + 3 * p}', f'Page {ch}-{14 + p}')
    tno = iter(range(n, 99))

    def caption(title, unit, num):
        return f'TABLE {ch}-{num}. {esc(title)} ({esc(unit)})'

    s = spec['footnote']
    num = next(tno)
    t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
              grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), row_head='Item',
              caption=caption(s['title'], s['unit'], num))
    d.note_claims(1, t, s['notes'], ['¹', '²'], ' '.join(head(1) + foot(1)))
    proc = ''.join(f'<p class="stage" data-ref="text">{esc(stage)}</p>'
                   + ''.join(f'<p class="step" data-ref="text">({i}) {esc(step)}.</p>' for i, step in enumerate(steps, 1))
                   for stage, steps in spec['procedures'])
    d.page(f'<div class="cols">{slot(1)}{proc}{slot(1)}{t.html()}{t.notes_html()}{slot(2)}</div>', header=head(1), footer=foot(1))

    s = spec['continuation']
    num = next(tno)
    t = Table(d, f'TABLE {ch}-{num}', s['title'], s['unit'], s['rows'], s['cols'],
              grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']), row_head='Part',
              caption=caption(s['title'], s['unit'], num), cont_caption=f'TABLE {ch}-{num}. (CONTINUED)')
    split = len(s['rows']) // 2
    p2 = d.page(f'<div class="cols">{slot(4)}<div class="span">{t.html(0, split)}</div></div>', header=head(2), footer=foot(2))
    mid = split + (len(s['rows']) - split + 1) // 2  # the continued rows print as two blocks side by side
    pair = f'<div class="pair">{t.html(split, mid, head=False, continued=True)}{t.html(mid, None, head=False, continued=True, bare=True)}</div>'
    p3 = d.page(f'<div class="cols"><div class="span">{pair}</div>{slot(4)}</div>', header=head(3), footer=foot(3))
    d.table_claims(p2, 'lookup', t, 1, ' '.join(head(2) + foot(2)), rows=range(split))
    d.table_claims(p3, 'continuation', t, 3, ' '.join(head(3) + foot(3)), rows=range(split, len(s['rows'])))
    return d


def hb44_hard(spec, index):
    """Three pages in the weights-and-measures code style: a footnoted table with a plain one, then a continued table."""
    d = Doc('hb44', spec, index, f"Handbook 134 – {spec['title']}", f"Handbook 134 {spec['subject'].lower()} code")
    sec = spec['number']
    head = lambda p: ('Handbook 134 – 2024', f"{sec}. {spec['subject']}")
    foot = lambda p: (f'{sec[0]}-{40 + 9 * index + p}', '')
    numbers = iter(range(1, 9))

    def table(s, **kw):
        num = next(numbers)
        return Table(d, f'Table {num}', s['title'], s['unit'], s['rows'], s['cols'],
                     grid(d.rng, len(s['rows']), len(s['cols']), s['lo'], s['hi'], s['dec']),
                     caption=f'Table {num}.<br> {esc(s["title"])} ({esc(s["unit"])})',
                     cont_caption=f'Table {num}. {esc(s["title"])} ({esc(s["unit"])}) – Continued', **kw)

    t1 = table(spec['footnote'], row_head='Device')
    t2 = table(spec['lookup'], row_head='Device')
    t2.values = blank_out(d.rng, t2.values, 0.12)
    d.note_claims(1, t1, spec['footnote']['notes'], ['*', '†'], ' '.join(head(1) + foot(1)))
    p = d.page(f'{slot(2)}{t1.html()}{t1.notes_html()}{slot(2)}{t2.html(cls="plain")}{slot(2)}', header=head(1), footer=foot(1))
    d.table_claims(p, 'lookup', t2, 2, ' '.join(head(1) + foot(1)) + ' ' + ' '.join(t1.notes))

    s = spec['continuation']
    t = table(s, row_head='Device')
    split = len(s['rows']) // 2
    p2 = d.page(f'{slot(4)}{t.html(0, split)}', header=head(2), footer=foot(2))
    mid = split + (len(s['rows']) - split + 1) // 2
    pair = f'<div class="pair">{t.html(split, mid, head=False, continued=True)}{t.html(mid, None, head=False, continued=True, bare=True)}</div>'
    p3 = d.page(f'{pair}{slot(4)}', header=head(3), footer=foot(3))
    d.table_claims(p2, 'lookup', t, 1, ' '.join(head(2) + foot(2)), rows=range(split))
    d.table_claims(p3, 'continuation', t, 3, ' '.join(head(3) + foot(3)), rows=range(split, len(s['rows'])))
    return d


def documents():
    docs = [faa(s, i) for i, s in enumerate(S.FAA)] + [hb44(s, i) for i, s in enumerate(S.HB44)]
    docs += [nbs(s, i) for i, s in enumerate(S.NBS)] + [naca(s, i) for i, s in enumerate(S.NACA)]
    docs += [doe(s, i) for i, s in enumerate(S.DOE)]
    # the hard-layouts set comes after the base set, so the base documents keep their damage kinds and their text
    hard = [nbs(s, 5 + i) for i, s in enumerate(SH.NBS)] + [naca(s, 5 + i) for i, s in enumerate(SH.NACA)]
    hard += [faa_hard(s, i) for i, s in enumerate(SH.FAA)] + [hb44_hard(s, i) for i, s in enumerate(SH.HB44)]
    for d in hard:
        d.set = 'hard-1'
    docs += hard
    small = {'nbs', 'naca'}  # small print: the milder kind keeps every digit readable
    for i, d in enumerate(docs):
        kind = CYCLE[(7 * i + i // 5) % len(CYCLE)]  # a step of 7 gives each house style a mix of kinds
        d.damage = MILDER.get(kind, kind) if d.style in small else kind
        if d.id in STEPPED_DOWN:
            d.damage = MILDER[d.damage]
    return docs


# Questions removed after the LLM reader run. Each formula's label is also the standard name of a different, real
# formula printed on the same NACA page, so a careful reader can fairly pick the real one. The rule is applied to the
# label, not to how the question scored. The formulas still print; nobody is asked about them.
DROPPED = {'naca-r1290-subsonic-q01',    # "Parameter V/a", beside the real V/a_c formula
           'naca-r1290-subsonic-q02',    # "Area ratio", beside the real A/A_c formula
           'naca-r1290-subsonic-q03',    # "Velocity parameter", beside the real V/a_c formula
           'naca-r1290-supersonic-q01',  # "Mach angle parameter", beside the real beta = sqrt(M^2 - 1)
           'naca-r1291-helium-q01',      # "Density ratio", beside the real rho_2/rho_1 formula
           'naca-r1291-co2-q03',         # "Throat ratio", beside the real A/A_c (A_c is the throat area)
           'naca-r1292-shock-q01'}       # "Static pressure jump", beside the real p_2/p_1 shock formula

# Questions removed from the hard-layouts set after the reader runs, by one rule that looks only at the faithful
# transcript: the reader declined or missed the question on the transcript itself in two or more of four runs, so a
# miss there says nothing about a parser. The pages still print the values; nobody is asked about them.
DROPPED |= {'mp-43-10c-q01',          # the notes print straight after the procedure steps; the reader won't tie them to the table (4 of 4 runs)
            'hb-134-taximeters-q06',  # continued rows: the reader won't carry the headings over from the page before (3 of 4)
            'hb-134-taximeters-q07',  # the same table (2 of 4)
            'hb-134-taximeters-q08'}  # the same table (2 of 4)

# Failed the readable cap when checked by eye: an answer digit could be read two ways under this damage kind.
STEPPED_DOWN = {'mp-43-7f',            # fax_hard: the 5 in the note value "425 lb" reads as 3
                'hb-134-taximeters'}  # fax_hard: 12.1 reads as 32.1, 58.0 as 58.9, and the 5s in 155 and 1455 as S


# ---------------------------------------------------------------- rendering

FILL_JS = """([paras, start, style, forbidden]) => {
  // Fill the page's prose slots in turn with source passages until the page is full.
  const body = document.querySelector('.body');
  const over = () => body.scrollHeight > body.clientHeight + 1 || body.scrollWidth > body.clientWidth + 1;
  const slots = [...document.querySelectorAll('[data-slot]')];
  const open = new Set(slots.map((_, i) => i));
  let next = 0, n = start, used = [];
  while (open.size && next < paras.length) {
    for (const i of [...open]) {
      if (next >= paras.length) break;
      while (forbidden.includes(String(n))) n++;  // a paragraph number must not repeat an answer
      const p = document.createElement('p');
      p.setAttribute('data-ref', 'text');
      p.innerHTML = paras[next].html.replace('{n}', n);
      slots[i].appendChild(p);
      if (over()) { p.remove(); open.delete(i); } else { used.push(next); next++; n++; }
    }
  }
  return {used, n, over: over()};
}"""

REF_JS = """() => [...document.querySelectorAll('[data-ref]')].filter(e => !e.parentElement.closest('[data-ref]')).map(e => ({
  kind: e.dataset.ref, tid: e.dataset.tid || '', latex: e.dataset.latex || '', text: e.dataset.plain || e.innerText}))"""


def prose_html(style, text, chapter):
    if style == 'faa':
        m = re.match(r'^([A-Z][A-Z ,\-/()]{3,60}\.)\s+(.*)$', text)
        if m:
            return f'<span class="pn">{chapter}-{{n}}. {esc(m[1])}</span> {esc(m[2])}'
        return f'<span class="pn">{chapter}-{{n}}.</span> {esc(text)}'
    if style == 'hb44':
        m = re.match(r'^((?:[A-Z]{1,2}R?\.)?(?:\d+\.)+\s[^–]{2,60}\.\s–)\s(.*)$', text)
        if m:
            return f'<span class="code">{esc(m[1])}</span> {esc(m[2])}'
    if style == 'nbs':
        words = text.split(' ', 3)
        if len(words) > 3:
            return f'<span class="lead">{esc(" ".join(words[:3]))}</span> {esc(words[3])}'
    return esc(text)


def page_html(doc, page):
    head = '<link rel="preconnect" href="https://cdn.jsdelivr.net">' + \
        f'<script>window.MathJax={{svg:{{fontCache:"global"}},startup:{{typeset:true}}}};</script><script src="{MATHJAX}"></script>'
    if page['landscape']:
        inner = f'<div class="landscape {page["landscape"]}">{page["body"]}</div>'
    else:
        h, f = page['header'], page['footer']
        inner = (f'<header data-ref="text">{"".join(f"<span>{esc(x)}</span>" for x in h)}</header>'
                 f'<div class="body">{page["body"]}</div>'
                 f'<footer data-ref="text">{"".join(f"<span>{esc(x)}</span>" for x in f)}</footer>')
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{STYLE}</style>{head}</head><body><div class="page {doc.style}">{inner}</div></body></html>'


def render(doc, tab, build):
    pages_out, reference = [], []
    chapter = doc.spec.get('chapter', '')
    counter = 41
    cursor = 0
    for number, page in enumerate(doc.pages, 1):
        tab.set_content(page_html(doc, page))
        tab.wait_for_function('window.MathJax && MathJax.startup && MathJax.startup.promise', timeout=30000)
        tab.evaluate('MathJax.startup.promise')
        tab.evaluate('document.fonts.ready')
        claims = [c for c in doc.claims if c['page'] == number]
        forbidden = [c['value'] for c in claims if c['kind'] == 'table'] + [c.get('base_value', '') for c in claims]
        forbidden = [v for v in forbidden if v]
        paras, tails = [], set()
        for item in doc.prose[cursor:]:
            if item['text'] in USED:
                continue
            if getattr(doc, 'set', None):  # the source has near-identical passages; the hard set prints each once
                if item['text'][-80:] in TAILS or item['text'][-80:] in tails:
                    continue
                tails.add(item['text'][-80:])
            if any(re.search(NUM.format(re.escape(v)), item['text']) for v in forbidden):
                continue
            paras.append({'html': prose_html(doc.style, item['text'], chapter), 'page': item['page'], 'i': doc.prose.index(item)})
        if tab.locator('[data-slot]').count():
            result = tab.evaluate(FILL_JS, [paras, counter, doc.style, forbidden])
            used = {paras[i]['i'] for i in result['used']}
            USED.update(doc.prose[i]['text'] for i in used)  # no passage appears twice in the corpus
            TAILS.update(doc.prose[i]['text'][-80:] for i in used)
            counter = result['n']
            doc.prose = [p for i, p in enumerate(doc.prose) if i not in used]
        overflow = tab.evaluate("""() => { const b = document.querySelector('.body') || document.querySelector('.landscape .inner');
            return b ? (b.scrollHeight > b.clientHeight + 1 || b.scrollWidth > b.clientWidth + 1) : false; }""")
        if overflow:
            raise ValueError(f'{doc.id} page {number}: fixed content does not fit')
        # read back every printed value and compare it with the record
        found = tab.locator('[data-v]').evaluate_all('(c) => Object.fromEntries(c.map(e => [e.dataset.v, e.textContent]))')
        expected = {k: v for k, v in doc.printed.items() if k in found}
        if found != expected:
            bad = [(k, found[k], expected.get(k)) for k in found if found[k] != expected.get(k)][:3]
            raise ValueError(f'{doc.id} page {number}: printed values differ from the record {bad}')
        text = tab.locator('.page').inner_text()
        for c in claims:
            if c['kind'] == 'table':
                hits = len(re.findall(NUM.format(re.escape(c['value'])), text))
                if hits != 1:
                    raise ValueError(f"{c['id']}: answer {c['value']} printed {hits} times on the page")
            elif c['kind'] == 'order':
                assert c['value'] in text and c['before'] in text, c['id']
        boxes = tab.evaluate("""() => { const pb = document.querySelector('.page').getBoundingClientRect(); const out = {};
            for (const e of document.querySelectorAll('[data-v],[data-note],[data-latex],[data-tid],.eqlabel')) { const b = e.getBoundingClientRect();
              out[e.dataset.v || (e.dataset.note && 'note:' + e.dataset.note) || (e.dataset.latex && 'eq:' + e.dataset.latex) || (e.dataset.tid && 'table:' + e.dataset.tid) || ('label:' + e.innerText.trim())] = [b.left - pb.left, b.top - pb.top, b.right - pb.left, b.bottom - pb.top]; }
            return out; }""")
        blocks, last = [], None
        for item in tab.evaluate(REF_JS):
            if item['kind'] == 'table':
                key, r0, r1, head, cont, bare = item['tid'].split(':')
                t = next(t for t in doc.tables if t.key == key)
                r1 = None if r1 == 'None' else int(r1)
                if bare == '1' and last and last[0] == key and last[2] == int(r0):
                    # rows printed beside the continued block, with no caption of their own: a reader sees one table
                    # continuing, so the transcript writes one table
                    k, a, _, h, c = last
                    blocks[-1] = {'type': 'table', 'html': t.html(a, r1, head=h, continued=c, ref=True)}
                    last = None
                    continue
                blocks.append({'type': 'table', 'html': t.html(int(r0), r1, head=head == '1', continued=cont == '1', ref=True, bare=bare == '1')})
                last = (key, int(r0), r1, head == '1', cont == '1')
                continue
            if item['kind'] == 'eq':
                blocks.append({'type': 'text', 'text': f"$${item['latex']}$$"})
                last = None
            elif item['text'].strip():
                blocks.append({'type': 'text', 'text': item['text'].strip()})
                last = None
        reference.append({'document': doc.id, 'page': number, 'blocks': blocks})
        shot = Image.open(io.BytesIO(tab.locator('.page').screenshot(animations='disabled')))
        pages_out.append((shot, boxes))
    return pages_out, reference


def rasterize(doc, pages_out):
    pdf = pymupdf.open()
    crops = []
    for number, (shot, boxes) in enumerate(pages_out, 1):
        rng = random.Random(f'{doc.id}-{number}')
        if doc.damage:
            image, transform = damage.KINDS[doc.damage](shot.convert('L'), rng)
        else:
            image, transform = shot.convert('RGB'), (lambda x, y: (x, y))
        (BUILD / 'pages').mkdir(parents=True, exist_ok=True)
        image.save(BUILD / 'pages' / f'{doc.id}-{number}.png')
        after = lambda r: damage.box_after(transform, [round(v * SCALE) for v in r])
        for c in (c for c in doc.claims if c['page'] == number):  # where each answer sits, for the review page
            spot = {'page': number}
            if c['kind'] == 'table':
                key = next((k for k, v in doc.printed.items() if k in boxes and v.rstrip('¹²*†') == (c.get('base_value') or c['value'])), None)
                if key:
                    spot['cell'] = after(boxes[key])
                    t = key.split('-')[0]
                    spot['table'] = next((after(b) for k, b in boxes.items() if k.startswith(f'table:{t}:')
                                          and int(k.split(':')[2]) <= int(key.split('-')[1]) < int(k.split(':')[3])), None)
                spot['notes'] = [after(b) for k, b in boxes.items() if k.startswith('note:')]
            elif c['kind'] == 'formula':
                spot['label'] = next((after(b) for k, b in boxes.items() if k == 'label:' + c['row'][0]), None)
                spot['eq'] = next((after(b) for k, b in boxes.items() if k.startswith('eq:') and tex(c['expression']) in k), None)
            SPOTS[c['id']] = spot
            region = None
            if c['kind'] == 'table':
                key = next((k for k, v in doc.printed.items() if k in boxes and v.rstrip('¹²*†') == (c.get('base_value') or c['value'])), None)
                region = boxes.get(key)
            if c['kind'] == 'table' and key:
                region = boxes[key]
            if region:
                box = damage.box_after(transform, [round(v * SCALE) for v in region])
                pad = 60
                crops.append((c['id'], image.crop((box[0] - pad, box[1] - 18, box[2] + pad, box[3] + 18))))
        buf = io.BytesIO()
        image.save(buf, format='JPEG', quality=88, subsampling=0)
        page = pdf.new_page(width=612, height=792)
        page.insert_image(page.rect, stream=buf.getvalue())
    path = DATA / 'documents' / f'{doc.id}.pdf'
    pdf.save(path, deflate=True, no_new_id=True)
    pdf.close()
    with pymupdf.open(path) as check:
        assert len(check) == len(pages_out) and all(not p.get_text().strip() and len(p.get_images()) == 1 for p in check)
    return path, crops


def contact(crops, out):
    if not crops:
        return
    w, h = 420, 64
    sheet = Image.new('RGB', (w * 3, (h + 16) * ((len(crops) + 2) // 3)), 'white')
    from PIL import ImageDraw
    draw = ImageDraw.Draw(sheet)
    for i, (cid, im) in enumerate(crops):
        im = im.convert('RGB')
        im.thumbnail((w - 8, h))
        x, y = (i % 3) * w, (i // 3) * (h + 16)
        sheet.paste(im, (x + 4, y + 14))
        draw.text((x + 4, y + 1), cid, fill=(200, 0, 0))
    sheet.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    ap.add_argument('--set', choices=['hard-1'])
    ap.add_argument('--stage', action='store_true', help='write the manifest, questions and transcript to _build/staged/ instead of data/')
    args = ap.parse_args()
    (DATA / 'documents').mkdir(parents=True, exist_ok=True)
    (BUILD / 'readability').mkdir(parents=True, exist_ok=True)
    docs = documents()
    if args.only:
        docs = [d for d in docs if d.id.startswith(args.only)]
    if args.set:
        docs = [d for d in docs if getattr(d, 'set', None) == args.set]
    if args.only or args.set:
        # the passages the other documents already print stay theirs: no passage appears twice in the corpus
        ids = {d.id for d in docs}
        printed = ' '.join(b.get('text', '') for p in json.loads((DATA / 'reference-pages.json').read_text())
                           if p['document'] not in ids for b in p['blocks'])
        USED.update(x['text'] for pool in PROSE.values() for v in pool.values() for x in v['passages'] if x['text'][-50:] in printed)
        TAILS.update(x['text'][-80:] for pool in PROSE.values() for v in pool.values() for x in v['passages'] if x['text'][-50:] in printed)
    manifest, claims, reference = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        tab = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=SCALE)
        for d in docs:
            pages_out, ref = render(d, tab, BUILD)
            d.claims = [c for c in d.claims if c['id'] not in DROPPED]  # after rendering, so the pages are unchanged
            path, crops = rasterize(d, pages_out)
            contact(crops, BUILD / 'readability' / f'{d.id}.png')
            title, url = SOURCE[d.style]
            manifest.append({'id': d.id, 'style': d.style, 'title': d.title, 'pages': len(d.pages), 'damage': d.damage,
                             'questions': len(d.claims), 'pilot': d.id in PILOT, 'layout_source': title, 'layout_source_url': url,
                             'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                             **({'set': d.set} if getattr(d, 'set', None) else {})})
            claims += d.claims
            reference += ref
            print(f'{d.id:24} {d.style:5} {len(d.pages)} pages {len(d.claims):2} questions  damage {d.damage}')
        browser.close()
    (BUILD / 'spots.json').write_text(json.dumps(SPOTS, indent=0))
    if args.set and not args.only:  # add the set to what is already published, replacing an earlier build of it
        ids = {d.id for d in docs}
        keep = lambda path, key: [x for x in json.loads((DATA / path).read_text()) if x[key] not in ids]
        manifest = keep('manifest.json', 'id') + manifest
        claims_all = keep('questions.json', 'document') + claims
        reference = keep('reference-pages.json', 'document') + reference
    else:
        claims_all = claims
    if not args.only:
        out = BUILD / 'staged' if args.stage else DATA
        out.mkdir(exist_ok=True)
        (out / 'manifest.json').write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n')
        (out / 'questions.json').write_text(json.dumps(claims_all, indent=1, ensure_ascii=False) + '\n')
        (out / 'reference-pages.json').write_text(json.dumps(reference, indent=1, ensure_ascii=False) + '\n')
    fam = {}
    for c in claims:
        fam[c['family']] = fam.get(c['family'], 0) + 1
    print(len(docs), 'documents,', sum(m['pages'] for m in manifest), 'pages,', len(claims), 'questions', fam)


if __name__ == '__main__':
    main()
