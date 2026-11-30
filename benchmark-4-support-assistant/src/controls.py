"""python controls.py
Scorer controls, run before any provider output is scored:
1. Every question scored against the faithful transcript (data/reference-pages.json) must be `correct`.
2. Each page is corrupted the way parsers fail (columns swapped, table flattened to text, footnote dropped, fraction
   flattened, steps reordered), and each corruption must land in the failure outcome it stands for.
3. The same answer written in other common output formats (Markdown, JSON cells, unit beside the number) must still
   be `correct`, and malformed output must be `unscoreable`.
Writes results/controls.json and exits non-zero if any control fails."""
from collections import defaultdict
from copy import deepcopy
import html
import json
from pathlib import Path
import re

from scoring import grade, normalize, same_column, words

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'


def load():
    claims = json.loads((DATA / 'questions.json').read_text())
    reference = {(p['document'], p['page']): p['blocks'] for p in json.loads((DATA / 'reference-pages.json').read_text())}
    return claims, reference


def with_actions(claims):
    """Order questions need every other step on the page, so a step slipped in between counts against them."""
    steps = defaultdict(list)
    for c in claims:
        if c['kind'] == 'order':
            steps[c['document']] += [c['value'], c['before'], c['lead'], *c.get('other_actions', [])]
    out = []
    for c in claims:
        if c['kind'] == 'order':
            c = {**c, 'other_actions': sorted({s for s in steps[c['document']] if s not in (c['value'], c['before'], c['lead'])})}
        out.append(c)
    return out


def score(claim, pages):
    key = claim['document'], claim['page']
    header = pages.get((claim['document'], claim.get('header_page', claim['page'])))
    return grade(claim, normalize(pages[key]) if key in pages else None, normalize(header) if header else None)


def flatten(raw):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', raw)).split())


def swap_cells(raw, a, b):
    """Swap two data columns in every body row without moving the headers."""
    a, b = sorted((a, b))

    def swap(match):
        row = match[0]
        cells = list(re.finditer(r'<td\b[^>]*>.*?</td>', row))
        if len(cells) <= b:
            return row
        x, y = cells[a], cells[b]
        return row[:x.start()] + y[0] + row[x.end():y.start()] + x[0] + row[y.end():]
    return re.sub(r'<tr>.*?</tr>', swap, raw, flags=re.S)


def table_block(blocks, claim):
    value = claim.get('base_value') or claim['value']
    for i, b in enumerate(blocks):  # the block that prints the answer (continued rows can sit in a second block)
        if b['type'] == 'table' and re.search(r'<td>' + re.escape(value) + r'(?:<sup>[^<]*</sup>)?</td>', b['html']):
            return i
    for i, b in enumerate(blocks):
        if b['type'] == 'table' and (words(b['html'], claim['table_id']) or words(b['html'], claim['table_title'])):
            return i
    raise ValueError(f"{claim['id']}: table not on its page")


def main():
    claims, reference = load()
    claims = with_actions(claims)
    tests = []
    for c in claims:
        tests.append((c['id'], 'faithful page', 'correct', score(c, reference)[0]))

    for c in claims:
        key = c['document'], c['page']

        def check(name, expected, mutate):
            pages = dict(reference)
            raw = deepcopy(reference[key])
            mutate(raw)
            pages[key] = raw
            tests.append((c['id'], name, expected, score(c, pages)[0]))

        if c['kind'] == 'table':
            i = table_block(reference[key], c)
            if c['qualifier']:
                i_note = i  # notes are dropped by filtering, so find the table again inside each mutation
            check('table flattened to text', 'wrong_association',
                  lambda raw: raw.__setitem__(i, {'type': 'text', 'text': flatten(raw[i]['html'])}))
            if c['qualifier']:
                def drop_note(raw):
                    raw[:] = [b for b in raw if not (b['type'] == 'text' and b['text'].startswith(c['marker']))]
                check('footnote dropped', 'value_missing', drop_note)
                def drop_mark(raw):
                    j = table_block(raw, c)
                    raw[j]['html'] = re.sub(r'<sup>.*?</sup>', '', raw[j]['html'])
                check('footnote mark lost from cell', 'wrong_association', drop_mark)
            else:
                hp = reference[(c['document'], c.get('header_page', c['page']))]
                headed = [t for t in normalize([b for b in hp if b['type'] == 'table']).tables if t.headers
                          and any(same_column(path, c['column'], c['unit']) for path in t.headers)]
                anchor = next((t for t in headed if words(t.caption, c['table_title'])), headed[0])  # this question's table
                col = next(j for j, path in enumerate(anchor.headers) if same_column(path, c['column'], c['unit']))
                data_col = col - len(c['row'])
                width = len(anchor.headers) - len(c['row'])
                other = data_col + 1 if data_col + 1 < width else data_col - 1
                check('neighbouring columns swapped', 'wrong_association',
                      lambda raw: raw[i].__setitem__('html', swap_cells(raw[i]['html'], data_col, other)))
        elif c['kind'] == 'formula':
            def flatten_fraction(raw):
                for b in raw:
                    if b['type'] == 'text':
                        b['text'] = re.sub(r'\\frac\{(.*)\}\{((?:[^{}]|\{[^{}]*\}|\\sqrt\{[^{}]*\})+)\}', r'\1 / \2', b['text'])
                        b['text'] = re.sub(r'\\sqrt\{((?:[^{}]|\{[^{}]*\})*)\}', r'\1', b['text'])
            num, den = c['expression'][1], c['expression'][2]
            if not (isinstance(num, str) and isinstance(den, str)):  # a / b is an equivalent way to write a simple fraction
                check('fraction flattened', 'formula_lost', flatten_fraction)
        elif c['kind'] == 'order':
            def reorder(raw):
                for b in raw:
                    if b['type'] == 'text':
                        b['text'] = b['text'].replace(c['before'], '\x00').replace(c['value'], c['before']).replace('\x00', c['value'])
            check('steps swapped', 'reading_order', reorder)

            def insert(raw):
                for b in raw:
                    if b['type'] == 'text' and c['value'] in b['text']:
                        b['text'] = b['text'].replace(c['value'], c['other_actions'][0] + '. ' + c['value'])
            check('another step slipped in between', 'reading_order', insert)

    # the same answer in other output formats
    example = next(c for c in claims if c['kind'] == 'table' and c['family'] == 'lookup' and not c['qualifier'])
    other = example['decoy']
    md = (f"{example['table_id']}. {example['table_title']} ({example['unit']})\n"
          f"| Item | {' '.join(example['column'])} | Other |\n|---|---|---|\n| {' '.join(example['row'])} | {example['value']} | {other} |")
    js = [{'type': 'table', 'caption': f"{example['table_id']}. {example['table_title']} ({example['unit']})",
           'headers': ['Item', ' '.join(example['column']), 'Other'], 'rows': [[' '.join(example['row']), example['value'], other]]}]
    digit = example['value'][:-1] + str((int(example['value'][-1]) + 1) % 10)
    for name, raw, expected in [('Markdown table', md, 'correct'), ('JSON table cells', js, 'correct'),
                                ('unit beside the number', md.replace(f"| {example['value']} |", f"| {example['value']} {example['unit']} |"), 'correct'),
                                ('caption after the table', '\n'.join(md.splitlines()[1:] + md.splitlines()[:1]), 'correct'),
                                ('one digit changed', md.replace(f"| {example['value']} |", f'| {digit} |'), 'value_missing'),
                                ('unknown block type', [{'type': 'custom'}], 'unscoreable'),
                                ('unclosed table markup', f"<table><tr><td>{example['value']}", 'unscoreable')]:
        tests.append((example['id'], name, expected, grade(example, normalize(raw))[0]))
    formula = next(c for c in claims if c['kind'] == 'formula' and c['column'] == ['denominator'])
    num, den = formula['expression'][1], formula['expression'][2]
    if isinstance(num, str) and isinstance(den, str):
        tests.append((formula['id'], 'slash fraction', 'correct', grade(formula, normalize(f"{formula['row'][0]}\n$ {num} / {den} $"))[0]))
        tests.append((formula['id'], 'subscript lost', 'formula_lost',
                      grade(formula, normalize(f"{formula['row'][0]}\n$$\\frac{{{num}}}{{{den.replace('_', '')}}}$$"))[0]))

    # Each format the scorer was taught to read, as seen in provider output, must score correct; the same output with
    # a wrong value must not. These pin every tolerance in SCORING.md ("Formats the scorer accepts").
    def fx(c, name, raw, expected, header=None):
        tests.append((c['id'], name, expected, grade(c, normalize(raw), normalize(header) if header else None)[0]))

    def md_table(c, value, label=None, caption=True, unit_text=None):
        cap = f"{c['table_id']}. {c['table_title']} ({unit_text or c['unit']})\n" if caption else ''
        return (cap + f"| Size | {' '.join(c['column'])} | Other |\n|---|---|---|\n| {label or ' '.join(c['row'])} | {value} | 0.001 |")

    look = example
    fx(look, 'leader dots after the row label', md_table(look, look['value'], ' '.join(look['row']) + ' .....'), 'correct')
    fx(look, 'leader dots, wrong value', md_table(look, other, ' '.join(look['row']) + ' .....'), 'value_missing')
    split = (f"<table><caption>{look['table_id']}. {look['table_title']} ({look['unit']})</caption></table>"
             f"<table><tr><th>Size</th><th>{' '.join(look['column'])}</th></tr><tr><td>{' '.join(look['row'])}</td><td>{{v}}</td></tr></table>")
    fx(look, 'caption returned as its own empty table', split.format(v=look['value']), 'correct')
    fx(look, 'caption as its own table, wrong value', split.format(v=other), 'value_missing')
    lb = next(c for c in claims if c['unit'] == 'lb' and c['kind'] == 'table' and not c['qualifier'] and len(c['row']) == 1 and len(c['column']) == 1)
    fx(lb, 'unit lb misread as Ib', md_table(lb, lb['value'], unit_text='Ib'), 'correct')
    deg = next(c for c in claims if '°' in c['unit'] and c['kind'] == 'table' and len(c['column']) == 1)
    fx(deg, 'ordinal sign º read for the degree sign', md_table(deg, deg['value'], unit_text=deg['unit'].replace('°', 'º')), 'correct')
    grp = next(c for c in claims if c['kind'] == 'table' and len(c['row']) == 2 and len(c['column']) == 2 and not c['qualifier'])
    spacer = (f"<table><caption>{grp['table_id']}. {grp['table_title']} ({grp['unit']})</caption><thead>"
              f"<tr><th rowspan='2' colspan='3'>Size</th><th>{grp['column'][0]}</th></tr><tr><th>{grp['column'][1]}</th></tr></thead>"
              f"<tbody><tr><td>{grp['row'][0]}</td><td></td><td>{grp['row'][1]}</td><td>{{v}}</td></tr></tbody></table>")
    fx(grp, 'empty spacer cell among the row labels', spacer.format(v=grp['value']), 'correct')
    fx(grp, 'spacer cell, wrong value', spacer.format(v=grp['decoy']), 'value_missing')
    note = next(c for c in claims if c['qualifier'] and c['marker'] in '¹²')
    digit = {'¹': '1', '²': '2'}[note['marker']]
    plain_mark = (f"<table><caption>{note['table_id']}. {note['table_title']} ({note['unit']})</caption>"
                  f"<tr><th>Size</th><th>{' '.join(note['column'])}</th></tr><tr><td>{' '.join(note['row'])}</td><td>{note['base_value']} {digit}</td></tr></table>\n\n"
                  f"{{d}} {note['value']} {note['unit']} when {note['qualifier']}.")
    fx(note, 'footnote mark as a plain digit after a space', plain_mark.format(d=digit), 'correct')
    fx(note, 'plain-digit mark with no matching note line', plain_mark.format(d='3' if digit != '3' else '4'), 'wrong_association')
    other = '²' if note['marker'] == '¹' else '¹'
    marked = (f"<table><caption>{note['table_id']}. {note['table_title']} ({note['unit']})</caption>"
              f"<tr><th>Size</th><th>{' '.join(note['column'])}</th></tr><tr><td>{' '.join(note['row'])}</td>"
              f"<td>{note['base_value']}{note['marker']}</td></tr></table>\n\n")
    qwords = note['qualifier'].split()
    head, tail = ' '.join(qwords[:len(qwords) // 2]), ' '.join(qwords[len(qwords) // 2:])
    for v, want in [(note['value'], 'correct'), (note['decoy'], 'value_missing')]:
        tag = '' if want == 'correct' else ', wrong value'
        fx(note, 'note wrapped over two lines' + tag,
           marked + f"{note['marker']} {v} {note['unit']} when {head}\n{tail}.", want)
        fx(note, 'note mark on its own line above the note' + tag,
           marked + f"{note['marker']}\n\n{v} {note['unit']} when {note['qualifier']}.", want)
        fx(note, 'two notes run together on one line' + tag,
           marked + f"{other} 999 {note['unit']} when {note['qualifier']}. {note['marker']} {v} {note['unit']} when {note['qualifier']}.", want)
    form = next(c for c in claims if c['kind'] == 'formula' and c['column'] == ['denominator'] and isinstance(c['expression'][1], str))
    num, den = form['expression'][1], form['expression'][2]
    sp = lambda x: re.sub(r'_(\w+)', lambda m: ' _ { ' + ' '.join(m[1]) + ' }', x)
    fx(form, 'spaced LaTeX with a condition tag and equation number',
       f"{form['row'][0]}\n$$x = \\frac {{ {sp(num)} }} {{ {sp(den)} }} \\quad \\mathrm {{ [ p e r f ] }} \\tag {{ 4 - 2 }}$$", 'correct')
    fx(form, 'italic label line', f"*{form['row'][0]}*\n$$x = \\frac{{{num}}}{{{den}}} \\quad [\\text{{perf}}] \\qquad (48)$$", 'correct')
    fx(form, 'spaced LaTeX, subscript lost', f"{form['row'][0]}\n$$x = \\frac {{ {num} }} {{ {den.replace('_', '')} }}$$", 'formula_lost')
    cont = next(c for c in claims if c['family'] == 'continuation' and c['document'].startswith('naca'))
    hp = reference[(cont['document'], cont['header_page'])]
    rows = re.search(r'<tr><th>' + re.escape(cont['row'][0]) + r'</th>.*?</tr>', reference[(cont['document'], cont['page'])][[b['type'] for b in reference[(cont['document'], cont['page'])]].index('table')]['html'])[0]
    fx(cont, 'continued caption as a heading above the rows', f"{cont['table_id']}.—{cont['table_title'].upper()}—Continued\n\n<table>{rows}</table>", 'correct', hp)
    fx(cont, 'continued heading, rows from another table', f"Table 9 – Other data\n\n<table>{rows.replace(cont['value'], cont['decoy'])}</table>", 'value_missing', hp)

    results = [{'id': q, 'control': n, 'expected': e, 'observed': o} for q, n, e, o in tests]
    out = ROOT / 'results'
    out.mkdir(exist_ok=True)
    (out / 'controls.json').write_text(json.dumps(results, indent=1, ensure_ascii=False) + '\n')
    failures = [r for r in results if r['expected'] != r['observed']]
    for f in failures[:40]:
        print(f)
    faithful = [r for r in results if r['control'] == 'faithful page']
    print(f"faithful page: {sum(r['observed'] == 'correct' for r in faithful)}/{len(faithful)} correct; "
          f"{len(results) - len(failures)}/{len(results)} controls pass")
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
