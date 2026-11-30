"""python chart_images.py
Saves each chart on results/index.html as a PNG in results/charts/, for the README. Run after charts.py.
Needs playwright with Chromium."""
from pathlib import Path

from playwright.sync_api import sync_playwright

RESULTS = Path(__file__).resolve().parents[1] / 'results'
CHARTS = {
    'correct': '.card:has(#correct)',
    'wrong': '.card:has(#wrong)',
    'not-in-text': '.card:has(#unanswered)',
    'by-layout': '.card:has(#bylayout)',
}


def main():
    out = RESULTS / 'charts'
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 1000, 'height': 900}, device_scale_factor=2, color_scheme='light')
        page.goto((RESULTS / 'index.html').as_uri())
        page.wait_for_timeout(1000)  # web fonts
        for name, selector in CHARTS.items():
            page.locator(selector).screenshot(path=str(out / f'{name}.png'))
            print('wrote', f'charts/{name}.png')
        browser.close()


if __name__ == '__main__':
    main()
