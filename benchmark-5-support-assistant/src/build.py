"""Build the pilot PDFs from the synthetic source records."""
import json
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

DATA = Path(__file__).resolve().parents[1] / 'data'
STYLE = '''
@page { size: A4; margin: 22mm; }
body { font: 14px/1.55 Arial, sans-serif; color: #18232d; }
section + section { break-before: page; }
header { padding-bottom: 10px; border-bottom: 2px solid #425b6c; }
h1 { font-size: 25px; margin: 0; }
h2 { font-size: 19px; margin-top: 24px; }
table { width: 100%; border-collapse: collapse; margin-top: 22px; }
th, td { border: 1px solid #9ba9b3; text-align: left; padding: 8px; }
th { background: #edf2f5; }
'''


def render_page(title, number, page):
    paragraphs = ''.join(f'<p>{escape(text)}</p>' for text in page['paragraphs'])
    table = ''
    for index, row in enumerate(page.get('table', [])):
        tag = 'th' if index == 0 else 'td'
        cells = ''.join(f'<{tag}>{escape(cell)}</{tag}>' for cell in row)
        table += f'<tr>{cells}</tr>'
    return (
        f'<section><header><h1>{escape(title)}</h1>Page {number}</header>'
        f'<h2>{escape(page["heading"])}</h2>{paragraphs}'
        f'{"<table>" + table + "</table>" if table else ""}</section>'
    )


def main():
    documents = json.loads((DATA / 'corpus.json').read_text())
    out = DATA / 'documents'
    out.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        tab = browser.new_page()
        for document in documents:
            pages = ''.join(render_page(document['title'], number, page)
                            for number, page in enumerate(document['pages'], 1))
            tab.set_content(f'<!doctype html><meta charset="utf-8"><style>{STYLE}</style>{pages}')
            tab.pdf(path=out / f'{document["id"]}.pdf', prefer_css_page_size=True, print_background=True)
        browser.close()


if __name__ == '__main__':
    main()
