"""Generate the calibration PDFs and inspect the reference retrieval control."""
import argparse
import json
import random
import subprocess
import tempfile
from html import escape
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from evaluate import evaluate, read_json

PILOT = Path(__file__).resolve().parents[1] / 'calibration'
TOP_K = 3
DAMAGE_DPI = 192
DAMAGE_SOURCE = (PILOT.parents[1] / 'benchmark-1-scanned-docs-to-db' / 'data' / 'generator' / 'damage.py')
STYLE = '''
@page { size: A4; margin: 16mm 18mm; }
body { font: 12.5px/1.46 Arial,sans-serif; color: #20292e; }
.page { position: relative; min-height: 257mm; }
.page + .page { break-before: page; }
header { border-bottom: 2px solid var(--accent, #37535f); padding-bottom: 10px; margin-bottom: 19px; }
.masthead { display: flex; justify-content: space-between; align-items: baseline;
            gap: 16px; border-bottom: 1px solid #b9c1c4; padding-bottom: 5px; margin-bottom: 12px; }
.organisation { font-weight: 700; color: var(--accent, #37535f); }
.kind, .edition, footer { font-size: 10.5px; }
.edition { margin-top: 4px; }
h1 { font-size: 25px; line-height: 1.15; margin: 0; }
h2 { font-size: 14px; margin: 16px 0 4px; }
p { margin: 0 0 10px; }
table { width: 100%; table-layout: fixed; border-collapse: collapse; margin: 14px 0 16px; }
caption { font-weight: 700; text-align: left; margin-bottom: 5px; }
td, th { text-align: left; vertical-align: top; border: 1px solid #969fa3; padding: 6px; }
th { background: var(--wash, #e4ecef); }
.eq { display: flex; gap: 10px; align-items: center; font-family: Georgia,serif;
      font-size: 20px; margin: 9px 0; break-inside: avoid; }
.fraction { display: inline-grid; text-align: center; }
.fraction span:first-child { border-bottom: 1px solid currentColor; padding: 0 4px; }
.columns { columns: 2; column-gap: 20px; column-rule: 1px solid #9aabb2; }
.block { break-inside: avoid; }
.note { position: absolute; bottom: 19mm; left: 0; right: 0; border-top: 1px solid #80929a; }
footer { position: absolute; bottom: 3mm; border-top: 1px solid #80929a; width: 100%;
         padding-top: 5px; display: flex; justify-content: space-between; }
.spec { --accent: #154457; --wash: #e3edf1; }
.spec .masthead { border-bottom: 0; }
.policy { --accent: #413434; --wash: #f0e9e7; }
.policy h1, .policy h2 { font-family: Georgia,serif; }
.policy header { border-bottom-style: double; }
.application { --accent: #434b28; --wash: #edefe1; }
.application h1 { font-family: Georgia,serif; }
.application .eq { border-left: 2px solid var(--accent); padding-left: 12px; }
.bulletin { --accent: #613625; --wash: #f3e9e2; }
.bulletin header { background: var(--wash); padding: 8px 12px 10px; }
.worksheet { --accent: #243d67; --wash: #e6edf7; }
.worksheet td { padding-block: 7px; }
.routing { --accent: #224738; --wash: #e5efe9; }
.routing tbody tr:nth-child(even) { background: #f4f7f5; }
.notice { --accent: #684824; --wash: #f2ebdd; }
.notice h1 { font-size: 27px; max-width: 25ch; }
.notice header { border-top: 4px solid var(--accent); padding-top: 8px; }
'''


def formula_text(formula):
    if 'expression' in formula:
        return f'{formula["lhs"]} {formula["expression"]}'
    return f'{formula["lhs"]} ({formula["numerator"]}) / ({formula["denominator"]})'


def block_text(block, columns):
    if block.get('table_header'):
        return ' | '.join(columns)
    if 'cells' in block:
        return ' | '.join(block['cells'])
    parts = [block['heading']]
    if 'table' in block:
        parts.extend(' | '.join(row) for row in block['table'])
    if formula := block.get('formula'):
        parts.append(formula_text(formula))
    if 'text' in block:
        parts.append(block['text'])
    return '\n'.join(parts + block.get('items', []))


def block_html(block):
    equation = ''
    if formula := block.get('formula'):
        if 'expression' in formula:
            equation = f'<div class="eq">{escape(formula_text(formula))}</div>'
        else:
            equation = (f'<div class="eq">{escape(formula["lhs"])}<div class="fraction">'
                        f'<span>{escape(formula["numerator"])}</span>'
                        f'<span>{escape(formula["denominator"])}</span></div></div>')
    css_class = 'block note' if block.get('footer_note') else 'block'
    items = ''.join(f'<li>{escape(item.split(". ", 1)[-1])}</li>' for item in block.get('items', []))
    if items:
        items = f'<ol>{items}</ol>'
    return (f'<div class="{css_class}"><h2>{escape(block["heading"])}</h2>'
            f'{equation}<p>{escape(block["text"])}</p>{items}</div>')


def table_html(rows, caption, header=None):
    head = ''
    if header is not None:
        cells = ''.join(f'<th scope="col">{escape(cell)}</th>' for cell in header)
        head = f'<thead><tr>{cells}</tr></thead>'
    body = ''.join('<tr>' + ''.join(f'<td>{escape(cell)}</td>' for cell in row) + '</tr>'
                   for row in rows)
    return f'<table><caption>{escape(caption)}</caption>{head}<tbody>{body}</tbody></table>'


def make_document(case):
    blocks = {block['id']: block for block in case['blocks']}
    markup, transcript, page_by_block = [], [], {}
    columns = case.get('columns', [])
    document = case['document']
    caption = case.get('table_caption', 'Reference table')
    edition = f'{document["code"]} · {document["release"]}'
    masthead = (f'<header><div class="masthead"><span class="organisation">{escape(document["organisation"])}</span>'
                f'<span class="kind">{escape(document["kind"])}</span></div><h1>{escape(case["title"])}</h1>'
                f'<div class="edition">{escape(edition)}</div></header>')
    for number, ids in enumerate(case['pages'], 1):
        content, rows = [], []
        text = [document['organisation'], document['kind'], case['title'], edition]
        has_header = any(blocks[key].get('table_header') for key in ids)
        continued = case.get('continuation') and number > 1
        table_name = f'{caption} (continued from page 1)' if continued else caption
        for key in ids:
            page_by_block[key] = number
            block = blocks[key]
            if block.get('table_header') or 'cells' in block:
                if not rows and (continued or block.get('table_header')):
                    text.append(table_name)
                text.append(block_text(block, columns))
                if 'cells' in block:
                    if len(block['cells']) != len(columns):
                        raise ValueError(f'Mismatched columns in {case["id"]}/{key}')
                    rows.append(block['cells'])
                continue
            if rows:
                content.append(table_html(rows, table_name, columns if has_header else None))
                rows = []
            if 'table' in block:
                table_header, *table_rows = block['table']
                content.append(table_html(table_rows, block['heading'], table_header))
            else:
                content.append(block_html(block))
            text.append(block_text(block, columns))
        if rows:
            content.append(table_html(rows, table_name, columns if has_header else None))
        css = 'columns' if number in case.get('columns_on', []) else ''
        page_label = f'Page {number} of {len(case["pages"])}'
        markup.append(f'<section class="page {escape(document["style"])}">{masthead}'
                      f'<div class="{css}">{"".join(content)}</div>'
                      f'<footer><span>{escape(document["code"])}</span><span>{page_label}</span></footer></section>')
        text.extend([document['code'], page_label])
        transcript.append({'document': case['id'], 'page': number, 'text': '\n'.join(text)})
    if set(page_by_block) != set(blocks) or sum(map(len, case['pages'])) != len(blocks):
        raise ValueError(f'Every block must occur once in {case["id"]}')
    return '<!doctype html><meta charset="utf-8"><style>' + STYLE + '</style>' + ''.join(markup), transcript, page_by_block


def damage_pdf(source, destination, kind, seed):
    spec = spec_from_file_location('benchmark_1_damage', DAMAGE_SOURCE)
    damage = module_from_spec(spec)
    spec.loader.exec_module(damage)
    treatment = damage.KINDS[kind]
    rng = random.Random(seed)
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp) / 'page'
        subprocess.run(['pdftoppm', '-r', str(DAMAGE_DPI), '-gray', '-png',
                        str(source), str(base)], check=True)
        pages = []
        for path in sorted(base.parent.glob('page-*.png')):
            with Image.open(path) as image:
                page, _ = treatment(image.convert('L'), rng)
                pages.append(page)
        pages[0].save(destination, 'PDF', save_all=True, append_images=pages[1:],
                      resolution=DAMAGE_DPI, quality=95)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='Render PDFs and write the reference checks')
    args = parser.parse_args()
    if not args.build:
        parser.error('use --build to generate the calibration pack')
    cases = read_json(PILOT / 'cases.json')
    output = PILOT / 'documents'
    output.mkdir(exist_ok=True)
    questions, pages = [], []
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as temp:
        browser = playwright.chromium.launch()
        tab = browser.new_page()
        for case in cases:
            html, transcript, page_by_block = make_document(case)
            pages.extend(transcript)
            for question in case['questions']:
                evidence_pages = sorted({page_by_block[block] for block in question['evidence']})
                questions.append({k: v for k, v in question.items() if k != 'evidence'} | {
                    'accepted': [question['answer']],
                    'evidence_blocks': question['evidence'],
                    'evidence': [[case['id'], page] for page in evidence_pages],
                })
            destination = output / f'{case["id"]}.pdf'
            damage = case.get('damage')
            digital = Path(temp) / destination.name if damage else destination
            tab.set_content(html)
            tab.pdf(path=digital, prefer_css_page_size=True, print_background=True)
            if damage:
                damage_pdf(digital, destination, **damage)
        browser.close()
    if len({q['id'] for q in questions}) != len(questions):
        raise ValueError('Question IDs must be unique')
    controls = [
        {'id': row['id'], 'all_evidence_pages_retrieved': row['evidence_retrieved'],
         'retrieved': [[page['document'], page['page']] for page in row['passages']]}
        for row, question in zip(evaluate(questions, pages, None, top_k=TOP_K), questions)
        if question['evidence']
    ]
    write_json(PILOT / 'question-key.json', questions)
    write_json(PILOT / 'reference-pages.json', pages)
    write_json(PILOT / 'retrieval-control.json', controls)
    print(f'{len(cases)} documents, {len(pages)} pages, {len(questions)} questions')
    print(f'{sum(row["all_evidence_pages_retrieved"] for row in controls)}/{len(controls)} evidence page sets retrieved')


if __name__ == '__main__':
    main()
