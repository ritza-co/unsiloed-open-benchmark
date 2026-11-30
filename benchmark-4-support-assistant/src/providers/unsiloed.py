"""Unsiloed /parse with the docs' "High-Accuracy Processing" settings (agentic mode, validation of tables and
formulas, VLM tables) and reading-order enhancement, which the same page recommends for multi-column layouts.
merge_tables is left at its default."""
import json

NAME = 'Unsiloed'
SETTINGS_SOURCE = 'https://www.unsiloed.ai/docs/api-reference/parser/parse-document'
BASE = 'https://prod.visionapi.unsiloed.ai'
KEY = 'UNSILOED_API_KEY'
CONFIG = {
    'mode': 'agentic',
    'merge_tables': 'false',
    'enhance_reading_order': 'true',
    'validate_segments': json.dumps(['Table', 'Formula']),
    'segment_analysis': json.dumps({'Table': {'html': 'VLM', 'markdown': 'VLM'}}),
}


def headers(token):
    return {'api-key': token}


def parse(call, pdf):
    with pdf.open('rb') as f:
        accepted = call('submit', 'POST', f'{BASE}/parse', files={'file': (pdf.name, f, 'application/pdf')}, data=CONFIG)
    return call.poll(f'{BASE}/parse/{accepted["job_id"]}', 'Succeeded', {'Failed', 'Cancelled'})


def pages(raw):
    seen = set()
    for chunk in raw['chunks']:
        for segment in chunk['segments']:
            key = (segment['page_number'], segment.get('segment_id'))
            if segment.get('segment_id') is not None and key in seen:
                continue
            seen.add(key)
            if segment.get('segment_type', '').lower() == 'table':
                body = segment.get('html') or segment.get('markdown')
            else:
                body = segment.get('markdown') or segment.get('html')
            yield segment['page_number'], body or segment.get('content') or ''
