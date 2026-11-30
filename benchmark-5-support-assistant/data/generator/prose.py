"""python prose.py PDF_DIR
Pulls running text from the public-domain source documents into sources/prose.json, grouped by house style and
topic. The pages use it as surrounding text; nothing in it is scored. Each passage keeps its source page."""
import json
import pathlib
import re
import sys

import pymupdf

HERE = pathlib.Path(__file__).parent
SKIP = re.compile(r'\b(?:tables?|figures?|fig\.|appendix|chapter|page|section|examples?|paragraph|para\.)\b|https?:|www\.|\.{4}|_{3}|\d-\d', re.I)

# style -> topic -> (pdf, page range, keywords: a passage needs one of them)
TOPICS = {
    'faa': {
        'bolts': ('ac43.pdf', (313, 380), ('bolt', 'nut', 'torque', 'washer', 'thread', 'screw')),
        'wiring': ('ac43.pdf', (492, 609), ('wire', 'circuit', 'breaker', 'bus', 'conductor')),
        'hoses': ('ac43.pdf', (421, 467), ('hose', 'tube', 'tubing', 'fitting', 'flare', 'line')),
        'cables': ('ac43.pdf', (313, 380), ('cable', 'turnbuckle', 'pulley', 'terminal', 'swag')),
        'rivets': ('ac43.pdf', (141, 221), ('rivet', 'sheet', 'edge distance', 'shank', 'fastener')),
        'general': ('ac43.pdf', (35, 631), ()),  # the rest of the circular, used once a topic runs out
    },
    'hb44': {
        'weights': ('hb44.pdf', (120, 140), ()),
        'scales': ('hb44.pdf', (30, 110), ()),
        'meters': ('hb44.pdf', (140, 260), ()),
        'timing': ('hb44.pdf', (380, 460), ()),
        'moisture': ('hb44.pdf', (300, 380), ()),
    },
    'nbs': {'wire': ('nbs100.pdf', (3, 21), ())},
    'doe': {
        'thermo': ('thermo.pdf', (11, 128), ()),
        'heat': ('thermo.pdf', (149, 216), ()),
        'fluid': ('thermo.pdf', (229, 296), ()),
    },
}


def clean(text):
    text = text.replace('\u00ad\n', '').replace('\u00ad ', '').replace('\u00ad', '')
    text = re.sub(r'(\w)[-¬]\s*\n\s*(\w)', r'\1\2', text)
    text = re.sub(r'\s+', ' ', text.replace('ﬁ', 'fi').replace('ﬂ', 'fl')).strip()
    return text


def passages(doc, first, last, keywords, style_is_columns=False):
    out = []
    for number in range(first, min(last, len(doc)) + 1):
        blocks = doc[number - 1].get_text('blocks')
        for block in blocks:
            if block[2] - block[0] > 0.62 * doc[number - 1].rect.width and style_is_columns:
                continue  # a block spanning both columns is a heading or a figure label run together
            text = clean(block[4])
            text = ' '.join(s for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])', text) if not SKIP.search(s))
            if not 200 <= len(text) <= 900 or not text[:1].isupper() or not text.endswith('.'):
                continue
            if sum(c.isalpha() for c in text) / len(text) < 0.72:  # headers, part lists, formula fragments
                continue
            if keywords and not any(k in text.lower() for k in keywords):
                continue
            out.append({'page': number, 'text': text})
    return out


def main(pdf_dir):
    pdf_dir = pathlib.Path(pdf_dir)
    result = {}
    for style, topics in TOPICS.items():
        for topic, (pdf, (first, last), keywords) in topics.items():
            with pymupdf.open(pdf_dir / pdf) as doc:
                found = passages(doc, first, last, keywords, style == 'faa')
            result.setdefault(style, {})[topic] = {'source': pdf, 'passages': found}
            print(f'{style:5} {topic:9} {len(found):4} passages')
    (HERE / 'sources' / 'prose.json').write_text(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1])
