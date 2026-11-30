"""python chart_images.py
Saves each chart on results/index.html as a PNG in results/charts/, for the README (GitHub doesn't render the page).
Run after charts.py. Needs playwright with Chromium."""
from playwright.sync_api import sync_playwright

from paths import RESULTS

CHARTS = {  # file name: an element inside the chart's card
    'errors-caught': '#caught',
    'errors-caught-curve': '#curve',
    'errors-got-in': '#harm',
    'errors-by-type': '#types',
    'raw-accuracy': '#acc',
    'documents-right': '#docs',
}


def main():
    out = RESULTS / 'charts'
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1100, 'height': 900}, device_scale_factor=2, color_scheme='light')
        page.goto((RESULTS / 'index.html').as_uri())
        page.wait_for_timeout(500)
        for name, inner in CHARTS.items():
            page.locator(f'.card:has({inner})').first.screenshot(path=str(out / f'{name}.png'))
            print(out / f'{name}.png')
        b.close()


if __name__ == '__main__':
    main()
