"""Extend parse runs with the performance engine pinned to its newest version (2.5.0; the API's `latest` still
points at 2.1.0 until 2026-12-03), HTML tables, formula blocks, agentic table and text passes, and table header
continuation, which the best-practices page recommends for tables that span pages."""
NAME = 'Extend'
SETTINGS_SOURCE = ('https://docs.extend.ai/2026-02-09/parsing/best-practices; '
                   'https://docs.extend.ai/2026-02-09/model-versioning/parse/parse-performance')
BASE = 'https://api.extend.ai'
KEY = 'EXTEND_API_KEY'
CONFIG = {
    'engine': 'parse_performance', 'target': 'markdown', 'chunkingStrategy': {'type': 'page'},
    'engineVersion': '2.5.0',
    'blockOptions': {'formulas': {'enabled': True}, 'tables': {'targetFormat': 'html', 'agentic': {'enabled': True},
                                                                       'tableHeaderContinuationEnabled': True},
                     'text': {'agentic': {'enabled': True}}},
}
NOTES = {  # what each setting does, shown on the results page
    'engine': "The performance engine, Extend's more accurate parse engine",
    'engineVersion': "Pinned to the newest version, which the API's 'latest' didn't yet point to",
    'target': 'Returns Markdown',
    'chunkingStrategy.type': 'One chunk per page',
    'blockOptions.formulas.enabled': 'Returns formulas as formula blocks',
    'blockOptions.tables.targetFormat': 'Returns tables as HTML',
    'blockOptions.tables.agentic.enabled': 'An extra agentic pass over tables',
    'blockOptions.tables.tableHeaderContinuationEnabled': 'Repeats a table\'s headings on each page it spans, as the best-practices page recommends for multi-page tables',
    'blockOptions.text.agentic.enabled': 'An extra agentic pass over text',
}


def headers(token):
    return {'Authorization': f'Bearer {token}', 'x-extend-api-version': '2026-02-09'}


def parse(call, pdf):
    with pdf.open('rb') as f:
        stored = call('upload', 'POST', f'{BASE}/files/upload', files={'file': (pdf.name, f, 'application/pdf')})
    accepted = call('submit', 'POST', f'{BASE}/parse_runs', json={'file': {'id': stored['id']}, 'config': CONFIG})
    if accepted['status'] == 'PROCESSED':
        return accepted
    return call.poll(f'{BASE}/parse_runs/{accepted["id"]}', 'PROCESSED', {'FAILED', 'CANCELLED'})


def pages(raw):
    for chunk in raw['output']['chunks']:
        span = chunk['metadata']['pageRange']
        if span['start'] != span['end']:
            raise ValueError('Expected one page per chunk')
        yield span['start'], chunk['content']
