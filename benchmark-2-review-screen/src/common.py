"""Shared helpers for Benchmark 2. Documents, schemas, ground truth and value matching come from Benchmark 1
(read only), so both benchmarks score the same values on the same damaged pages.
Boxes everywhere are (page, x0, y0, x1, y1) with x and y as fractions of the damaged page's width and height,
origin top left, page numbers from 1."""
import functools
import importlib
import importlib.util
import json
import pathlib
import sys

SRC = pathlib.Path(__file__).parent
BENCH = SRC.parent                                     # benchmark-2-review-screen/
REPO = BENCH.parent
B1 = REPO / 'benchmark-1-scanned-docs-to-db'
B1_SRC, B1_DATA = B1 / 'src', B1 / 'data'
DATA = BENCH / 'data'                                  # word boxes
RESULTS = BENCH / 'results'                            # raw responses and scored values
RUNS = RESULTS / 'runs'


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sys.path.append(str(B1_SRC))  # Benchmark 1's modules (paths, classify); appended, so providers/ stays ours
b1common = _load('b1common', B1_SRC / 'providers' / '_common.py')  # poll, walk, get_path
b1paths = _load('b1paths', B1_SRC / 'paths.py')                    # page_image


def b1provider(name):
    """Benchmark 1's adapter for a provider, so both benchmarks send the same schema and settings."""
    if 'b1providers' not in sys.modules:
        spec = importlib.util.spec_from_file_location('b1providers', B1_SRC / 'providers' / '__init__.py',
                                                      submodule_search_locations=[str(B1_SRC / 'providers')])
        pkg = importlib.util.module_from_spec(spec)
        sys.modules['b1providers'] = pkg
        spec.loader.exec_module(pkg)
    return importlib.import_module(f'b1providers.{name}')


@functools.lru_cache(maxsize=None)
def b1score():
    """Benchmark 1's scorer: value matching (same, same_on_page, norm) and row alignment (align, unflatten)."""
    return _load('b1score', B1_SRC / 'score.py')


class Dataset:
    """Benchmark 1's documents and ground truth, with Benchmark 2's word boxes."""

    def __init__(self):
        self.docs = {d['id']: d for d in json.load(open(B1_DATA / 'manifest.json'))}
        self.schemas = {p.stem: {'type': p.stem, 'schema': json.load(open(p))} for p in (B1_DATA / 'schemas').glob('*.json')}

    def pdf(self, doc_id):
        return B1_DATA / 'documents' / f'{doc_id}.pdf'

    def page_image(self, doc_id, page):
        return b1paths.page_image(doc_id, page)

    @functools.lru_cache(maxsize=None)
    def ground_truth(self, doc_id):
        return json.load(open(B1_DATA / 'ground_truth' / f'{doc_id}.json'))

    @functools.lru_cache(maxsize=None)
    def words(self, doc_id):
        """(pages [[w, h], ...], words ((page, x0, y0, x1, y1, text), ...)) from words.py."""
        d = json.load(open(DATA / 'words' / f'{doc_id}.json'))
        return d['pages'], tuple(tuple(w) for w in d['words'])

    def value_boxes(self, doc_id):
        """{field path: (page, x0, y0, x1, y1)}: where each value's text is printed on the damaged page. The renderer
        records the value's HTML element, which can be far wider than its text (a right-aligned amount in a wide
        cell, or a whole line-item block), so it's narrowed to the run of printed words inside the element that spells
        the value. Returns {path: (box, (word, ...))}, the value's own words being what coverage is judged on."""
        from_b1 = b1score().norm
        sizes, words = self.words(doc_id)
        out = {}
        for b in self.ground_truth(doc_id)['boxes']:
            W, H = sizes[b['page'] - 1]
            x0, y0, x1, y1 = b['box']
            el = (b['page'], x0 / W, y0 / H, x1 / W, y1 / H)
            inner = [w for w in words if inside(w, el)]
            own = spelled(inner, b['text'], from_b1) or inner
            out[b['field']] = (union(own), tuple(own)) if own else (el, (el + ('',),))
        return out


    @functools.lru_cache(maxsize=None)
    def reprints(self, doc_id):
        """{field path: ((word, ...), ...)}: the other places the document prints the same value (reprints.py), each
        as the printed words that spell it. The recorded location is left out."""
        path = DATA / 'reprints' / f'{doc_id}.json'
        if not path.exists():
            return {}
        norm, (_, words), main = b1score().norm, self.words(doc_id), self.value_boxes(doc_id)
        printed = {b['field']: b['text'] for b in self.ground_truth(doc_id)['boxes']}
        out = {}
        for field, boxes in json.load(open(path)).items():
            if field not in main:
                continue
            own = set(main[field][1])
            for b in boxes:
                spell = spelled([w for w in words if inside(w, tuple(b))], printed[field], norm)
                if spell and not own.intersection(spell):
                    out.setdefault(field, []).append(tuple(spell))
        return {f: tuple(v) for f, v in out.items()}

def area(b):
    return max(0.0, b[3] - b[1]) * max(0.0, b[4] - b[2])


def overlap(a, b):
    if a[0] != b[0]:
        return 0.0
    return area((a[0], max(a[1], b[1]), max(a[2], b[2]), min(a[3], b[3]), min(a[4], b[4])))


def inside(word, box, pad=0.0):
    """Word centre falls inside the box."""
    cx, cy = (word[1] + word[3]) / 2, (word[2] + word[4]) / 2
    return word[0] == box[0] and box[1] - pad <= cx <= box[3] + pad and box[2] - pad <= cy <= box[4] + pad


def union(boxes):
    return (boxes[0][0], min(b[1] for b in boxes), min(b[2] for b in boxes), max(b[3] for b in boxes), max(b[4] for b in boxes))


def spelled(words, text, norm):
    """The first run of consecutive words that spells the text exactly (after norm), or []."""
    target = norm(text)
    for i in range(len(words)):
        acc = ''
        for j in range(i, len(words)):
            acc += norm(words[j][5])
            if acc == target:
                return words[i:j + 1]
            if not target.startswith(acc):
                break
    return []


def copies(words, text, norm, exclude):
    """Other places the same text is printed: runs of words on one line-run whose joined text equals it,
    skipping the copy at `exclude` (the value's own box). Each copy is one box."""
    target, out = norm(text), []
    if not target:
        return out
    for i in range(len(words)):
        if not norm(words[i][5]):
            continue
        acc = ''
        for j in range(i, min(i + 12, len(words))):
            if words[j][0] != words[i][0]:
                break
            acc += norm(words[j][5])
            if acc == target:
                box = union(words[i:j + 1])
                if overlap(box, exclude) < 0.5 * (area(box) or 1e-9):
                    out.append(box)
                break
            if not target.startswith(acc):
                break
    return out
