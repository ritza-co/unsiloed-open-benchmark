"""Template for a new provider. Copy it to providers/<name>.py, where <name> is a short lowercase id (it becomes the
folder name in results/runs/), and fill in each part. Check it with `python check_adapter.py <name>` before a run.

The benchmark fixes what the business needs: each packet split into its documents, each document given a type from
data/taxonomy.json. The adapter decides how: which endpoint, one call or split-then-classify, the category names and
descriptions sent, the model and settings. One configuration per kind of file; nothing specific to a packet."""
import os

import requests

from ._common import poll  # poll(fetch, done, failed) waits on an async job

# Shown in results tables.
NAME = 'Example'
# How this provider does it, in a few words, and where its documentation says to do it that way.
METHOD = 'One call: split and classify'
METHOD_SOURCE = 'docs.example.com/split'


def config_for(taxonomy):
    """What to send for one kind of file. `taxonomy` is one entry of data/taxonomy.json: {'description', 'teams',
    'types': [{'id', 'label', 'team', 'description'}]}. Return a JSON-serialisable dict of everything the request
    depends on (categories, prompts, settings). It's saved next to each raw response."""
    return {'categories': [{'name': t['id'], 'description': t['description']} for t in taxonomy['types']]}


def run(pdf_path, config):
    """Send one packet PDF and return the raw response(s), unmodified, as a JSON-serialisable dict. If the method
    takes more than one call (split, then classify each piece), return every response. Raise on failure. API keys
    come from the .env file at the repository root."""
    key = os.environ['EXAMPLE_API_KEY']
    with open(pdf_path, 'rb') as f:
        r = requests.post('https://api.example.com/split', headers={'Authorization': f'Bearer {key}'},
                          files={'file': (pdf_path.name, f, 'application/pdf')}, data={'config': str(config)}, timeout=300)
    r.raise_for_status()
    return r.json()


def segments(raw, config):
    """The provider's answer: a list of {'pages': [1-based page numbers], 'type': a type id from the taxonomy or None,
    'confidence': its score in 0-1 or None}. Map the provider's category names back to type ids here. Pages a
    provider leaves out of every segment count as missing."""
    return [{'pages': s['pages'], 'type': s['category'], 'confidence': s.get('confidence')} for s in raw['segments']]
