"""Check the built dataset is self-consistent: every packet's PDF has the pages its ground truth lists, every page
belongs to exactly one document, documents are contiguous and in order, and every type and team is in taxonomy.json.
    python check.py"""
import json
import sys

import fitz

from paths import DATA


def main():
    tax = json.load(open(DATA / 'taxonomy.json'))
    manifest = json.load(open(DATA / 'manifest.json'))
    bad = 0
    for m in manifest:
        gt = json.load(open(DATA / 'ground_truth' / f"{m['id']}.json"))
        kind = tax[gt['kind']]
        types = {t['id']: t for t in kind['types']}
        problems = []
        n = len(fitz.open(DATA / 'packets' / f"{m['id']}.pdf"))
        if n != gt['pages'] or n != len(gt['page_list']):
            problems.append(f"PDF has {n} pages, ground truth {gt['pages']}")
        expect = 1
        for d in gt['documents']:
            if d['type'] not in types:
                problems.append(f"document {d['document']}: type {d['type']} not in taxonomy")
            elif types[d['type']]['team'] != d['team']:
                problems.append(f"document {d['document']}: team {d['team']} != taxonomy {types[d['type']]['team']}")
            if d['start'] != expect or d['pages'] != list(range(d['start'], d['end'] + 1)):
                problems.append(f"document {d['document']}: pages {d['start']}-{d['end']}, expected to start at {expect}")
            if all(gt['page_list'][p - 1]['blank'] for p in d['pages']):
                problems.append(f"document {d['document']}: only blank pages")
            if gt['page_list'][d['start'] - 1]['blank']:
                problems.append(f"document {d['document']}: starts with a blank page")
            expect = d['end'] + 1
            for p in d['pages']:
                if gt['page_list'][p - 1]['document'] != d['document']:
                    problems.append(f"page {p} listed under document {gt['page_list'][p - 1]['document']}, not {d['document']}")
        if expect != gt['pages'] + 1:
            problems.append(f'documents cover {expect - 1} of {gt["pages"]} pages')
        print(f"{m['id']:9} {gt['pages']:4} pages {len(gt['documents']):3} documents", 'ok' if not problems else '; '.join(problems[:4]))
        bad += bool(problems)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
