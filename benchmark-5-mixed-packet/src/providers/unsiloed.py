"""Unsiloed: one call to /splitter, which splits the packet and labels each part.

Endpoint
    POST https://prod.visionapi.unsiloed.ai/splitter (multipart: `file`, `categories`), then poll
    GET /splitter/{job_id} until `status` is `completed` or `failed`. Async, `api-key` header.
    Docs: https://www.unsiloed.ai/docs/api-reference/splitting/split-document
          https://www.unsiloed.ai/docs/document-processing/splitting/splitting
          https://www.unsiloed.ai/docs/document-processing/splitting/response-format
    (docs.unsiloed.ai/... serves the same pages.)

Why /splitter
    It is the endpoint Unsiloed documents for this job: the docs index describes the API as "splitting
    mixed-document PDF packets", and the Splitting Overview says it takes "a bundled PDF and a list of candidate
    categories" and classifies every page, grouping adjacent pages of the same type. Categories take a `name`
    and a `description`, and the docs say descriptions help the classifier tell similar categories apart.
    /classify is not the right tool: it labels a whole file with one category (its per-page results are
    labels, not document boundaries), its OpenAPI entry says a `description` "is accepted for compatibility but
    is not used by classification", and its guide pages are no longer in the docs navigation (only the OpenAPI
    spec and the KYC cookbook, which classifies one single-document file at a time, still use it). Splitting
    already labels each part, so there is no second classify call.

Categories (config_for)
    One per taxonomy type, `other` and `fax_cover_sheet` included: name = the type's label (the docs' examples
    use readable names like "Purchase Order", and the name becomes the output file name), description = the
    type's description. The quickstart says pages that fit no category "are still grouped under the closest
    match", so the list must cover everything; `other` is that catch-all. The largest list is 20 (loan).
    `enable_reordering` is left at its default (false) so pages keep packet order.

What comes back, and how it becomes segments
    `result.files`: one PDF per matched category, each {name, path, type, fileId, full_path,
    confidence_score}. `name` is the category name plus ".pdf". The response has no page numbers, and the docs
    say all pages of one category go in one file ("a bundle with two invoices produces one Invoice.pdf
    containing both"). So run() downloads each file straight away (`full_path` is a presigned URL that expires
    after about an hour; on a failed download it re-GETs the job for fresh URLs, as the docs say) and finds each
    of its pages in the packet: first by the scanned page image's bytes, which survive a page copy unchanged,
    otherwise by the nearest small greyscale render. That page map is added to the raw response under
    `page_map`; the job response itself is kept unmodified under `split`.
    segments() turns each file into runs of consecutive packet pages: the docs' "groups adjacent pages of the
    same type so multi-page documents stay together" describes runs, and pages of one category from different
    places in the packet are plainly different documents. Two documents of the same type that sit next to each
    other come out as one run: the response has nothing that separates them. (SEGMENT_BY = 'file' instead
    treats each category file as one segment, the literal output.)
    The category name maps back to the type id by its label or id, compared on letters and digits only (file
    names may drop characters such as the apostrophe in "Homeowner's"); unknown names give type None.
    Confidence: the file's `confidence_score` (0-1, the docs say it is averaged over all pages in the
    category), so every run cut from one file gets the same score.

Limits
    No page limit or category limit is documented for /splitter (the MCP server's classify tool documents 1-20
    categories; the loan list is exactly 20). Max upload size is documented only for /classify (500MB); packets
    are far smaller. 429 (plan rate) and 503 (platform busy) are rejected before a job is created and carry
    Retry-After (Capacity and Backpressure page), so the POST is retried after that wait. Polling uses
    _common.poll (5 s interval, 60 min ceiling); the quickstart's own loop allows only 5 minutes, too short for
    a 40-80 page packet."""
import hashlib
import json
import os
import re
import time

import fitz
import requests

from ._common import poll

NAME = 'Unsiloed'
METHOD = 'One call: /splitter splits and labels each part'
METHOD_SOURCE = ('unsiloed.ai/docs/api-reference/splitting/split-document; '
                 'unsiloed.ai/docs/document-processing/splitting/quickstart (pages that fit no category go to the closest match)')
BASE = 'https://prod.visionapi.unsiloed.ai'
SEGMENT_BY = 'runs'  # 'runs' of consecutive pages within a category file, or the whole 'file'
THUMB = 48  # width in pixels of the greyscale render used when a page image isn't byte-identical


def config_for(taxonomy):
    cats = [{'name': t['label'], 'description': t['description']} for t in taxonomy['types']]
    # type_ids isn't sent: it's how segments() maps a category name back to the type id
    return {'categories': cats, 'enable_reordering': False, 'type_ids': {t['label']: t['id'] for t in taxonomy['types']}}


def _norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def _post(pdf_path, config, h):
    for attempt in range(8):
        with open(pdf_path, 'rb') as f:
            r = requests.post(f'{BASE}/splitter', headers=h, files={'file': (pdf_path.name, f, 'application/pdf')},
                              data={'categories': json.dumps(config['categories']),
                                    'enable_reordering': str(config['enable_reordering']).lower()}, timeout=300)
        if r.status_code not in (429, 503):
            break
        time.sleep(max(int(r.headers.get('Retry-After') or 0), 10 * (attempt + 1)))
    r.raise_for_status()
    return r.json()['job_id']


def _fingerprints(doc):
    """Per page: md5 of each embedded image's raw stream, and a small greyscale render."""
    out = []
    for page in doc:
        hashes = {hashlib.md5(doc.xref_stream_raw(img[0]) or b'').hexdigest() for img in page.get_images(full=True)}
        pix = page.get_pixmap(matrix=fitz.Matrix(THUMB / page.rect.width, THUMB / page.rect.width), colorspace=fitz.csGRAY)
        out.append((hashes, pix.samples, (pix.width, pix.height)))
    return out


def _match(packet, piece):
    """Packet page (1-based) for each page of a split file, and how it was matched."""
    pages, how = [], []
    for hashes, thumb, size in piece:
        exact = [i for i, (h, _, _) in enumerate(packet) if hashes and hashes & h]
        if len(exact) == 1:
            pages.append(exact[0] + 1)
            how.append('image')
            continue
        pool = exact or range(len(packet))
        def dist(i):
            t, s = packet[i][1], packet[i][2]
            return sum(abs(a - b) for a, b in zip(thumb, t)) / max(len(t), 1) if s == size else 1e9
        best = min(pool, key=lambda i: (dist(i), i + 1 in pages))  # identical pages (blanks): prefer an unused one
        pages.append(best + 1)
        how.append(f'render:{dist(best):.2f}')
    return pages, how


def run(pdf_path, config):
    h = {'api-key': os.environ['UNSILOED_API_KEY']}
    job = _post(pdf_path, config, h)
    fetch = lambda: requests.get(f'{BASE}/splitter/{job}', headers=h, timeout=120).json()
    res = poll(fetch, lambda d: d.get('status') == 'completed', lambda d: d.get('status') == 'failed')
    packet = _fingerprints(fitz.open(pdf_path))
    page_map = []
    for i, f in enumerate((res.get('result') or {}).get('files') or []):
        r = requests.get(f['full_path'], timeout=300)
        if r.status_code != 200:  # presigned URL lapsed: the docs say to re-issue GET /splitter/{job_id}
            r = requests.get(fetch()['result']['files'][i]['full_path'], timeout=300)
        r.raise_for_status()
        pages, how = _match(packet, _fingerprints(fitz.open(stream=r.content, filetype='pdf')))
        page_map.append({'fileId': f.get('fileId'), 'name': f.get('name'), 'pages': pages, 'matched_by': how})
    return {'split': res, 'page_map': page_map, 'packet_pages': len(packet)}


def segments(raw, config):
    type_of = {_norm(label): i for label, i in config['type_ids'].items()}
    type_of.update({_norm(i): i for i in config['type_ids'].values()})
    conf = {f.get('fileId'): f.get('confidence_score') for f in ((raw['split'].get('result') or {}).get('files') or [])}
    out = []
    for f in raw['page_map']:
        name = _norm(re.sub(r'\.pdf$', '', f['name'] or '', flags=re.I))
        type_id = type_of.get(name)
        c = conf.get(f['fileId'])
        pages = sorted(set(f['pages']))
        if SEGMENT_BY == 'file':
            runs = [pages] if pages else []
        else:
            runs = []
            for p in pages:
                if runs and p == runs[-1][-1] + 1:
                    runs[-1].append(p)
                else:
                    runs.append([p])
        out += [{'pages': r, 'type': type_id, 'confidence': c} for r in runs]
    return sorted(out, key=lambda s: s['pages'][0])
