"""python render.py
Screenshots each figure in diagrams.html to <id>.png beside it, for SCORING.md. Needs playwright with Chromium."""
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(device_scale_factor=2)
    page.goto((HERE / 'diagrams.html').as_uri())
    page.wait_for_timeout(800)  # web fonts
    for fig in page.query_selector_all('.fig'):
        name = fig.get_attribute('id')
        fig.screenshot(path=str(HERE / f'{name}.png'), omit_background=True)
        print('wrote', name + '.png')
    browser.close()
