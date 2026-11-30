"""python score.py [provider ...] [--pilot] [--runs DIR]
Scores each provider's saved output (results/runs/<provider>/<id>.pages.json, written by run.py) against
data/questions.json. Writes results/runs/<provider>/results.csv (one row per question) and prints outcomes by layout
family. A document with no saved output scores every question `unscoreable` (no completed output)."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from controls import with_actions
from scoring import OUTCOMES, grade, normalize

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = ('lookup', 'columns', 'hierarchy', 'continuation', 'dense', 'footnote', 'equation', 'rotation')


def pages_of(run):
    out = {}
    for path in sorted(run.glob('*.pages.json')):
        for page in json.loads(path.read_text()):
            out[(path.name.removesuffix('.pages.json'), page['page'])] = normalize(page['text'])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('providers', nargs='*')
    ap.add_argument('--runs', type=Path, default=ROOT / 'results' / 'runs')
    ap.add_argument('--pilot', action='store_true', help='score only the pilot documents')
    args = ap.parse_args()
    manifest = json.loads((ROOT / 'data' / 'manifest.json').read_text())
    keep = {m['id'] for m in manifest if m['pilot'] or not args.pilot}
    claims = [c for c in with_actions(json.loads((ROOT / 'data' / 'questions.json').read_text())) if c['document'] in keep]
    names = args.providers or sorted(p.name for p in args.runs.iterdir() if p.is_dir())
    for run in (args.runs / n for n in names):
        pages = pages_of(run)
        rows = []
        for c in claims:
            page = pages.get((c['document'], c['page']))
            header = pages.get((c['document'], c.get('header_page', c['page'])))
            outcome, nearest, note = grade(c, page, header)
            rows.append({'id': c['id'], 'document': c['document'], 'page': c['page'], 'family': c['family'],
                         'value': c['value'], 'outcome': outcome, 'nearest': nearest, 'note': note})
        with open(run / 'results.csv', 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        counts = Counter((r['family'], r['outcome']) for r in rows)
        correct = sum(r['outcome'] == 'correct' for r in rows)
        print(f'\n{run.name}: {correct}/{len(rows)} correct')
        print(f'{"family":13}' + ''.join(f'{o[:12]:>13}' for o in OUTCOMES))
        for fam in FAMILIES:
            if any(k[0] == fam for k in counts):
                print(f'{fam:13}' + ''.join(f'{counts[(fam, o)]:>13}' for o in OUTCOMES))


if __name__ == '__main__':
    main()
