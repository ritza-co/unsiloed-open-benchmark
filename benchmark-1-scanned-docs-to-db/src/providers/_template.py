"""Template for a new provider. Copy it to providers/<name>.py, where <name> is a short lowercase id (it becomes the
folder name in results/runs/), and fill in each part. The existing adapters (unsiloed.py, reducto.py, llama.py,
extend.py) are complete examples. Check it with `python check_adapter.py <name> <doc id>` before a full run."""
import os

import requests

from ._common import poll, walk  # poll(fetch, done, failed) waits on an async job; walk() flattens nested JSON

# Shown on the results page and in the README tables.
NAME = 'Example'
# The confidence field the review rule uses, as it appears in your API response (markdown is fine).
SIGNAL = '`fields[].confidence`'
# Benchmark 2 sets this to True to ask for source locations (bounding boxes). Leave it False here, and make run()
# request boxes when it's True. If your confidence only exists alongside boxes, keep them on and say so.
CITATIONS = False


def schema_for(target):
    """What to send for one document type. `target` is {'type': 'invoice', 'schema': <JSON schema>}, with the schema
    from data/schemas/<type>.json. Return it as-is, or convert it to your API's format. The return value is saved
    next to each raw response, so record exactly what you send. One configuration per document type: no
    special-casing of individual documents."""
    return target['schema']


def run(pdf_path, schema):
    """Send one document (a pathlib.Path to data/documents/<id>.pdf) and return the raw response, unmodified, as a
    JSON-serialisable dict. Raise on failure. API keys come from the .env file at the repository root."""
    key = os.environ['EXAMPLE_API_KEY']
    with open(pdf_path, 'rb') as f:
        r = requests.post('https://api.example.com/extract', headers={'Authorization': f'Bearer {key}'},
                          files={'file': (pdf_path.name, f, 'application/pdf')}, data={'schema': str(schema)}, timeout=300)
    r.raise_for_status()
    return r.json()


def flatten(raw):
    """Turn the raw response into {path: (value, confidence)}, one entry per value.

    Paths follow the schema: object keys joined with dots, list items by index.
        'invoice_number'                     a top-level field
        'line_items[2].amount'               a field in the third row of a table
        'diagnosis_codes[3]'                 the fourth item in a list of plain values
    Rows can come back in any order: they're matched to the ground truth by content. Include fields you returned
    blank, with value None and their score. Numbers can be numbers or strings ("$1,182.05" matches 1182.05).

    Confidence is your documented per-field score scaled to 0-1, or None where a value has no score (it then always
    goes to review). For example, a 0-100 score is divided by 100. If no value has a score, there is nothing to
    flag: the scorer writes every value straight in, whatever automate() returns.

    walk(node, '', {}, leaf) builds the paths for you from nested JSON: leaf(node) returns (value, confidence) when
    node is a value wrapper, or None to keep descending."""
    def leaf(n):
        if isinstance(n, dict) and 'value' in n and 'confidence' in n:
            return n['value'], n['confidence']
        return None
    return walk(raw.get('data') or {}, '', {}, leaf)


# The review rule your documentation recommends for accuracy-critical work: which values go straight into the
# database and which go to a person. Cite the page that says so.
REVIEW_RULE = 'Review anything scored below 0.90'
REVIEW_SOURCE = 'docs.example.com/confidence: "scores below 0.9 should be reviewed"'


def automate(confidence, label=None):
    """True when a value goes straight into the database. `confidence` is the 0-1 value from flatten(). `label` is
    only set if you also define flatten_labels(raw) -> {path: (value, label)}, for providers whose rule uses a
    categorical label such as "high"/"low" (see reducto.py)."""
    return confidence is not None and confidence >= 0.9
