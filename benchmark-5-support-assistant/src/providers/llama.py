"""LlamaParse v2 parse API at its highest-accuracy tier, agentic_plus, which the tiers guide recommends for the
hardest documents: dense reports, scientific papers with equations, complex multi-column layouts."""
import json
from time import sleep

NAME = 'LlamaParse'
SETTINGS_SOURCE = 'https://developers.llamaindex.ai/llamaparse/parse/guides/tiers/'
BASE = 'https://api.cloud.llamaindex.ai'
KEY = 'LLAMA_PARSE_API_KEY_2'
CONFIG = {'tier': 'agentic_plus', 'version': 'latest'}
NOTES = {  # what each setting does, shown on the results page
    'tier': 'The highest-accuracy tier, recommended for dense reports, equations and multi-column layouts',
    'version': 'The newest parser version',
}
DONE, FAILED = {'COMPLETED', 'SUCCESS'}, {'FAILED', 'ERROR', 'CANCELLED', 'CANCELED'}


def headers(token):
    return {'Authorization': f'Bearer {token}'}


def parse(call, pdf):
    with pdf.open('rb') as f:
        accepted = call('submit', 'POST', f'{BASE}/api/v2/parse/upload', files={'file': (pdf.name, f, 'application/pdf')},
                        data={'configuration': json.dumps(CONFIG)})
    job = accepted.get('id') or accepted['job']['id']
    while True:
        sleep(5)
        data = call('poll', 'GET', f'{BASE}/api/v2/parse/{job}', params={'expand': 'markdown'})
        status = str((data.get('job') or data).get('status', '')).upper()
        if status in DONE:
            return data
        if status in FAILED:
            raise RuntimeError(f'job ended {status}')


def pages(raw):
    for page in (raw.get('markdown') or {}).get('pages', []):
        if page.get('success', True):
            yield page['page_number'], page.get('markdown') or ''
