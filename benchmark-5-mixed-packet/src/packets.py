"""Load a packet's ground truth, or cut a piece out of a packet (the pilot) with its ground truth renumbered."""
import json

import fitz

from paths import DATA, RUNS

TAXONOMY = json.load(open(DATA / 'taxonomy.json'))


def load(packet):
    return json.load(open(DATA / 'ground_truth' / f'{packet}.json'))


def cut(packet, first, last):
    """Pages first..last (1-based, inclusive) of a packet as their own PDF and ground truth. Only documents wholly
    inside the range are kept, so the range should start and end on document boundaries."""
    gt = load(packet)
    run_id = f'{packet}_p{first}-{last}'
    pdf_path = RUNS / '_pilot' / f'{run_id}.pdf'
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if not pdf_path.exists():
        src = fitz.open(DATA / 'packets' / f'{packet}.pdf')
        out = fitz.open()
        out.insert_pdf(src, from_page=first - 1, to_page=last - 1)
        out.save(pdf_path)
    shift = first - 1
    docs = [{**d, 'start': d['start'] - shift, 'end': d['end'] - shift, 'pages': [p - shift for p in d['pages']]}
            for d in gt['documents'] if d['start'] >= first and d['end'] <= last]
    pages = [{**p, 'page': p['page'] - shift} for p in gt['page_list'] if first <= p['page'] <= last]
    return run_id, pdf_path, {**gt, 'id': run_id, 'pages': len(pages), 'documents': docs, 'page_list': pages}


def pilot(spec):
    gt = load(spec['packet'])
    d = next(x for x in gt['documents'] if x['document'] == spec['document'])
    return cut(spec['packet'], d['start'], d['end'])


def full(packet):
    return packet, DATA / 'packets' / f'{packet}.pdf', load(packet)


def taxonomy(kind):
    """The filing rules for one kind of file: {'description', 'teams', 'types': [{id, label, team, description}]}."""
    return TAXONOMY[kind]
