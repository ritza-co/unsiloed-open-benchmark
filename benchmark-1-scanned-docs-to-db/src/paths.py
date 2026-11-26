"""Where Benchmark 1's inputs and outputs live, and the damaged page images inside each PDF."""
import functools
import pathlib
import subprocess
import tempfile

from PIL import Image

SRC = pathlib.Path(__file__).parent
BENCH = SRC.parent
DATA = BENCH / 'data'            # what goes in: documents, ground truth, schemas, manifest
RESULTS = BENCH / 'results'      # what came out: raw responses, scored values, results page
RUNS = RESULTS / 'runs'
REPO = BENCH.parent

_PAGES = pathlib.Path(tempfile.gettempdir()) / 'open-benchmark-pages'


@functools.lru_cache(maxsize=64)
def page_image(doc_id, page):
    """The damaged page exactly as sent to providers: each PDF page is one embedded image, extracted losslessly
    (needs pdfimages from poppler). Ground-truth boxes are in this image's pixels."""
    out = _PAGES / f'{doc_id}-p{page}.png'
    if not out.exists():
        _PAGES.mkdir(parents=True, exist_ok=True)
        subprocess.run(['pdfimages', '-f', str(page), '-l', str(page), '-png', str(DATA / 'documents' / f'{doc_id}.pdf'),
                        str(_PAGES / f'{doc_id}-p{page}')], check=True)
        next(_PAGES.glob(f'{doc_id}-p{page}-*.png')).rename(out)
    return Image.open(out)
