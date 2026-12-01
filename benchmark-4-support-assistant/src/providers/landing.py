"""LandingAI ADE Parse (Gen2) as a Parse Job with DPT-3 Pro, the default model: "the right choice for most
workloads. Use it for scanned or handwritten documents, non-Latin scripts, math formulas, and complex forms." DPT-3
Verity is ruled out by the same page ("Scanned documents and handwriting: No"). The job runs on the `standard`
tier, the default for jobs and the one the quickstart uses; the tier changes turnaround and credits, not the output
(docs.landing.ai/dpt3/sync-async). No other options are sent.

The response's `markdown` is one string in reading order. Each `page` node in `structure` carries the page number
and the range of that string the page covers (docs.landing.ai/dpt3/parse-response), which is what pages() slices."""
NAME = 'LandingAI'
SETTINGS_SOURCE = 'https://docs.landing.ai/dpt3/parse-models'
BASE = 'https://api.ade.landing.ai'
KEY = 'LANDING_AI_API_KEY'
CONFIG = {'model': 'dpt-3-pro-latest', 'service_tier': 'standard'}


def headers(token):
    return {'Authorization': f'Bearer {token}'}


def parse(call, pdf):
    with pdf.open('rb') as f:
        accepted = call('submit', 'POST', f'{BASE}/v2/parse/jobs', files={'document': (pdf.name, f, 'application/pdf')},
                        data=CONFIG)
    return call.poll(f'{BASE}/v2/parse/jobs/{accepted["job_id"]}', 'completed', {'failed', 'cancelled'})


def pages(raw):
    result = raw['result']
    markdown = result['markdown']
    for node in result['structure']['children']:
        if node.get('type') == 'page':
            g = node['grounding']
            yield g['page'], markdown[g['range']['start']:g['range']['end']]
