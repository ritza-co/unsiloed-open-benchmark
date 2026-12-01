"""python score.py
Flattens every provider's raw responses (results/runs/) with its adapter and scores every ground-truth value
(data/ground_truth/). Writes results/results.csv: one row per (provider, document, value), and
results/extra_rows.csv: every returned table row that matches no ground-truth row."""
import csv

import classify
import importlib
import json
import re
from datetime import datetime

from paths import DATA, RESULTS, RUNS


DASHES = str.maketrans({c: '-' for c in '‐‑‒–—−'})


def norm(s):
    return re.sub(r'[\s,$%]', '', str(s).translate(DASHES)).lower().rstrip('.')


def num(s):
    t = re.sub(r'[,$%\s]', '', str(s).translate(DASHES))
    neg = t.startswith('(') and t.endswith(')')
    try:
        v = float(t.strip('()'))
    except ValueError:
        return None
    return -v if neg else v


def date(s):
    for f in ('%Y-%m-%d', '%m/%d/%Y', '%m/%d/%y', '%B %d %Y', '%b %d %Y', '%m-%d-%Y', '%d-%b-%Y'):
        try:
            return datetime.strptime(str(s).replace(',', '').strip(), f).date()
        except ValueError:
            pass
    return None


def same(got, truth):
    """Correct if the text, the number or the date matches; formatting around the value doesn't count."""
    if got is None or str(got).strip().lower() in ('', 'null', 'none'):
        return False
    if norm(got) == norm(truth):
        return True
    a, b = num(got), num(truth)
    if a is not None and b is not None and abs(a - b) < 1e-6:
        return True
    a, b = date(got), date(truth)
    return a is not None and a == b


def is_text(truth):
    return isinstance(truth, str) and num(truth) is None and date(truth) is None


def same_on_page(got, truth, gt, path):
    """Generated datasets: also correct if the value is one the document itself labels as this field (e.g. a PO
    printing both a department and a 'Buyer Name'), or if it is the true text plus words printed right next to it
    (e.g. '3 Cheeseburger', 'Hosted Reporting - Contract # X'), as long as that extra text isn't another value."""
    if same(got, truth):
        return True
    if got is None or truth is None:
        return False
    field = re.sub(r'\[\d+\]', '[*]', path)
    if any(same(got, a) for a in gt.get('alternates', {}).get(path, []) + gt.get('alternates', {}).get(field, [])):
        return True
    if any(same(got, a) for a in gt.get('ambiguous', {}).get(path, [])):  # one character the damage left readable two ways
        return True
    if not is_text(truth):
        return False
    g, t = norm(got), norm(truth)
    if t not in g or g not in norm(' '.join(gt.get('page_text', []))):
        return False
    extra = g.replace(t, '', 1)
    others = {norm(v) for p, v in leaves_of(gt['truth']) if v is not None and p != path}
    others |= {norm(f'{v:.2f}') for p, v in leaves_of(gt['truth']) if isinstance(v, float)}
    return not any(len(o) >= 3 and o in extra for o in others)


def unflatten(flat):
    """{a.b[0].c: (v, conf)} -> nested dicts/lists with (v, conf) leaves."""
    root = {}
    for path, leaf in flat.items():
        toks = re.findall(r'[^.\[\]]+|\[\d+\]', path)
        node = root
        for t, nxt in zip(toks, toks[1:] + [None]):
            key = int(t[1:-1]) if t.startswith('[') else t
            child = leaf if nxt is None else ([] if nxt.startswith('[') else {})
            if isinstance(node, list):
                while len(node) <= key:
                    node.append(None)
                if node[key] is None:
                    node[key] = child
                node = node[key]
            else:
                node = node.setdefault(key, child)
    return root


def leaves_of(n, p=''):
    if isinstance(n, dict):
        for k, v in n.items():
            yield from leaves_of(v, f'{p}.{k}' if p else k)
    elif isinstance(n, list):
        for i, v in enumerate(n):
            yield from leaves_of(v, f'{p}[{i}]')
    else:
        yield p, n


def align_scalar_list(gt, pr):
    """Align ordered values using exact matches as anchors, then pair intervening edits.

    Insertions must not shift all later values, but substitutions must remain errors.
    """
    n, m = len(gt), len(pr)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            match = isinstance(pr[j], tuple) and same(pr[j][0], gt[i])
            dp[i][j] = 1 + dp[i + 1][j + 1] if match else max(dp[i + 1][j], dp[i][j + 1])
    anchors = []
    i = j = 0
    while i < n and j < m:
        if isinstance(pr[j], tuple) and same(pr[j][0], gt[i]):
            anchors.append((i, j)); i += 1; j += 1
        elif dp[i][j + 1] >= dp[i + 1][j]:
            j += 1
        else:
            i += 1
    pairs = {}
    gi = pj = 0
    for ai, aj in anchors + [(n, m)]:
        for offset in range(min(ai - gi, aj - pj)):
            pairs[gi + offset] = pj + offset
        if ai < n:
            pairs[ai] = aj
        gi, pj = ai + 1, aj + 1
    return pairs


def align(gt, pr, path, out, extras=None):
    """Map provider values onto ground-truth paths. Lists of objects are matched row by row by content
    (most matching values first), because tools may order rows differently (e.g. two-column layouts).
    Returned rows that match no ground-truth row are appended to extras as (list path, row) when it's given."""
    if isinstance(gt, dict):
        for k, v in gt.items():
            align(v, pr.get(k) if isinstance(pr, dict) else None, f'{path}.{k}' if path else k, out, extras)
    elif isinstance(gt, list):
        prl = pr if isinstance(pr, list) else []
        if not gt and extras is not None:
            extras += [(path, p) for p in prl if isinstance(p, dict)]
        if gt and all(isinstance(x, dict) for x in gt):
            sims = []
            for i, g in enumerate(gt):
                gl = dict(leaves_of(g))
                for j, p in enumerate(prl):
                    if isinstance(p, dict):
                        pl = {k: v[0] for k, v in leaves_of(p) if isinstance(v, tuple)}
                        s = sum(1 for k, v in gl.items() if v not in (None, '') and same(pl.get(k), v))
                        sims.append((s, -abs(i - j), i, j))
            used_g, used_p, pairs = set(), set(), {}
            for s, _, i, j in sorted(sims, reverse=True):
                if s and i not in used_g and j not in used_p:
                    pairs[i] = j; used_g.add(i); used_p.add(j)
            if extras is not None:
                extras += [(path, p) for j, p in enumerate(prl) if j not in used_p and isinstance(p, dict)]
            for i, g in enumerate(gt):
                align(g, prl[pairs[i]] if i in pairs else None, f'{path}[{i}]', out, extras)
        else:
            # Table value arrays are positional: an entry's column is part of its identity.
            # HTSUS rates are a variable-length list rather than fixed table columns.
            pairs = (align_scalar_list(gt, prl) if path.endswith('.htsus_rates')
                     else {i: i for i in range(min(len(gt), len(prl)))})
            for i, g in enumerate(gt):
                align(g, prl[pairs[i]] if i in pairs else None, f'{path}[{i}]', out, extras)
    else:
        out[path] = pr if isinstance(pr, tuple) else (None, None)


def main():
    """Ground truth is the record each document was drawn from."""
    docs = json.load(open(DATA / 'manifest.json'))
    rows, extras = [], []
    for prov_dir in sorted(p for p in RUNS.glob('*') if p.is_dir()):
        mod = importlib.import_module(f'providers.{prov_dir.name}')
        for doc in docs:
            p = prov_dir / f"{doc['id']}.json"
            if not p.exists():
                continue
            gt = json.load(open(DATA / 'ground_truth' / f"{doc['id']}.json"))
            truth = gt['truth']
            raw = json.load(open(p))
            flat, found = {}, []
            align(truth, unflatten(mod.flatten(raw)), '', flat, found)
            for list_path, row in found:  # a row the database doesn't expect: the document isn't entirely right
                extras.append({'provider': prov_dir.name, 'doc': doc['id'], 'path': list_path,
                               'returned': json.dumps({k: v[0] if isinstance(v, tuple) else v for k, v in leaves_of(row)})})
            labels = {}  # a provider's own categorical confidence label, where it has one
            if hasattr(mod, 'flatten_labels'):
                align(truth, unflatten(mod.flatten_labels(raw)), '', labels)
            for path, t in leaves_of(truth):
                if path in gt.get('unreadable', []):
                    continue  # damage made the value unreadable to a person too; not scored (SCORING.md, readability check)
                v, c = flat.get(path, (None, None))
                label = labels.get(path, (None, None))[1]
                blank = v is None or str(v).strip().lower() in ('', 'null', 'none')
                ok = blank if t is None else same_on_page(v, t, gt, path)
                if blank and path in gt.get('label_unreadable', []):
                    ok = True  # the field's label didn't survive the damage: leaving it blank is the honest answer
                cat = '' if ok else classify.classify(t, v)
                rows.append({'provider': prov_dir.name, 'doc': doc['id'], 'split': doc['split'], 'type': doc['type'],
                             'damage': doc['damage'], 'path': path, 'truth': t, 'value': v, 'confidence': c,
                             'correct': ok, 'expected_blank': t is None,
                             'handwritten': path in gt.get('handwritten', []),
                             'category': cat, 'severity': classify.severity(cat) if cat else 0,
                             'label': label or '', 'automated': bool(getattr(mod, 'automate', lambda c, l=None: False)(c, label))})
        mine = [r for r in rows if r['provider'] == prov_dir.name]
        if mine and not any(r['confidence'] is not None or r['label'] for r in mine):
            # No confidence signal on any value: nothing is flagged, so there is no review step and every value is
            # written straight in (SCORING.md, section 4). Reviewing everything isn't a review setting.
            for r in mine:
                r['automated'] = True
    with open(RESULTS / 'results.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(RESULTS / 'extra_rows.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['provider', 'doc', 'path', 'returned'])
        w.writeheader()
        w.writerows(extras)
    for prov in dict.fromkeys(r['provider'] for r in rows):
        rs = [r for r in rows if r['provider'] == prov]
        print(f"{prov:10} docs {len({r['doc'] for r in rs}):2}  values {len(rs):4}  correct {sum(r['correct'] for r in rs) / len(rs):.1%}  "
              f"wrong {sum(not r['correct'] for r in rs)}  no score {sum(r['confidence'] is None for r in rs)}")


if __name__ == '__main__':
    main()
