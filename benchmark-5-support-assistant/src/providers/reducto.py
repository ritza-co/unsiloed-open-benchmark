"""Reducto /parse with the r-1 model, one chunk per page. The docs say "r-1 output is accurate by default" and
"We do not recommend LLM enrichment for most workloads", so no enhance options are sent."""
NAME = 'Reducto'
SETTINGS_SOURCE = 'https://docs.reducto.ai/parse/r-1'
BASE = 'https://platform.reducto.ai'
KEY = 'REDUCTO_API_KEY'
CONFIG = {'settings': {'model': 'r-1'}, 'retrieval': {'chunking': {'chunk_mode': 'page'}}}
NOTES = {  # what each setting does, shown on the results page
    'settings.model': 'The r-1 model. The docs say its output is accurate by default and recommend against LLM enrichment, so none is sent',
    'retrieval.chunking.chunk_mode': 'One chunk per page',
}


def headers(token):
    return {'Authorization': f'Bearer {token}'}


def parse(call, pdf):
    with pdf.open('rb') as f:
        stored = call('upload', 'POST', f'{BASE}/upload', files={'file': (pdf.name, f, 'application/pdf')})
    accepted = call('submit', 'POST', f'{BASE}/parse_async', json={'input': stored['file_id'], **CONFIG})
    result = call.poll(f'{BASE}/job/{accepted["job_id"]}', 'Completed', {'Failed', 'Cancelled'})['result']
    payload = result.get('result', result)
    if payload.get('type') == 'url':  # large results come back as a signed download link
        return call('download', 'GET', payload['url'], authenticated=False)
    return payload


def pages(raw):
    for chunk in raw['chunks']:
        blocks = chunk['blocks']
        on = {b['bbox']['page'] for b in blocks if b.get('content')}
        if len(on) == 1 and chunk.get('content'):
            yield next(iter(on)), chunk['content']
        else:
            for b in blocks:
                if b.get('content'):
                    yield b['bbox']['page'], b['content']
