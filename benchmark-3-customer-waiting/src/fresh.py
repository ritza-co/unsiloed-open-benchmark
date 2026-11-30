"""A byte-unique copy of a PDF for each attempt, so no provider can answer from a cache of an earlier upload. The pages are
copied unchanged; only the document metadata gains a random nonce."""
from pathlib import Path
import tempfile
import uuid

from pypdf import PdfReader, PdfWriter

_DIR = Path(tempfile.gettempdir()) / 'open-benchmark-b3-uploads'


def fresh_copy(pdf):
    """Returns (path, nonce): a copy with the same file name in its own folder, as some providers route on the name."""
    nonce = uuid.uuid4().hex
    out = _DIR / nonce / Path(pdf).name
    out.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter(clone_from=PdfReader(pdf))
    writer.add_metadata({'/BenchmarkUpload': nonce})
    with open(out, 'wb') as f:
        writer.write(f)
    return out, nonce
