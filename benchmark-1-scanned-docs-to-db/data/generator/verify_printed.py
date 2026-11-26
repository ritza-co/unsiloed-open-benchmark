"""python verify_printed.py [_build/previews/<stem>.json ...]  (default: every file in data/ground_truth/)
Checks that what each document prints for a value is that value: for every marked element, the printed text must
equal the ground truth (or a declared alternate) once formatting is undone (case, spacing, $ and commas, dollars and
cents split by the form's divider, dates in any of the printed formats). Any mismatch is a template bug."""
import json
import pathlib
import re
import sys
from datetime import datetime

HERE = pathlib.Path(__file__).parent
DATE_FORMATS = ('%m %d %Y', '%m %d %y', '%m/%d/%Y', '%m/%d/%y', '%m%d%y', '%Y-%m-%d', '%b %d, %Y', '%B %d, %Y', '%d-%b-%Y', '%m-%d-%Y', '%d-%b-%y', "%b.%d'%y", '%b %d %Y', '%d %b %Y', '%Y/%m/%d')


def leaf(truth, path):
    node = truth
    for tok in re.findall(r'[^.\[\]]+|\[\d+\]', path):
        node = node[int(tok[1:-1])] if tok.startswith('[') else node[tok]
    return node


def as_date(s):
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s.strip(), f).date().isoformat()
        except ValueError:
            pass


def as_number(s):
    t = s.replace('$', '').replace(',', '').strip()
    neg = t.startswith('(') and t.endswith(')') or t.endswith('-') or t.startswith('-') or t.endswith('CR')
    t = t.strip('()-').replace('CR', '').strip()
    m = re.fullmatch(r'(\d+)\s+(\d{2})', t)  # dollars | cents across a divider
    if m:
        t = f'{m.group(1)}.{m.group(2)}'
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def same(printed, truth):
    p = printed.replace('\xa0', ' ').strip()
    if isinstance(truth, (int, float)):
        v = as_number(p)
        return v is not None and abs(v - truth) < 0.005
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(truth)):
        return as_date(p) == truth
    norm = lambda s: re.sub(r'\s+', ' ', str(s)).strip().lower()
    return norm(p) == norm(truth)


def main(files=None):
    bad, n = [], 0
    for f in files or sorted((HERE.parent / 'ground_truth').glob('*.json')):
        gt = json.load(open(f))
        gt.setdefault('id', pathlib.Path(f).stem)
        for b in gt['boxes']:
            n += 1
            truth = leaf(gt['truth'], b['field'])
            alts = gt.get('alternates', {}).get(b['field'], [])
            if not (same(b['text'], truth) or any(same(b['text'], a) for a in alts)):
                bad.append(f"{gt['id']:22} {b['field']:34} printed {b['text']!r:30} truth {truth!r}")
    print(f'{n} printed values checked, {len(bad)} mismatches')
    print('\n'.join(bad[:40]))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:] or None))  # optional: preview JSONs from render.py
