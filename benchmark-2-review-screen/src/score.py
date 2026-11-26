"""python score.py
Scores every provider's boxes against where each value is printed. Writes results/results.csv, one row per
(provider, document, value), prints the summary and updates the results table in README.md.

Each value gets one outcome and, when scored, a group based on reviewer impact. See SCORING.md.
"Covers" means highlights on the line of one of the value's printed words span at least COVER of that word's width
(see coverage()), or a highlight is centred on one of the value's words, so a highlight on part of a value (the year
of a date, the first digits of an amount) still shows the reviewer where it is.
Other words are printed words whose centre is inside a box, apart from the value's own words.

Scored values: every non-blank ground-truth value with a printed box, minus those Benchmark 1 marks unreadable."""
import csv
import importlib
import json
import re

from common import BENCH, RESULTS, RUNS, Dataset, b1score, copies, inside

COVER = 0.4  # of one word's width: glyph boxes include side bearings, so a box tight on the ink covers less than all
LOOSE_WORDS = 10
OUTCOMES = {
    'usable': ('Usable', 'usable'),
    'next_row': ('Next row', 'misleading'),
    'same_line_other_column': ('Same line, other column', 'misleading'),
    'other_copy': ('Other copy', 'misleading'),
    'elsewhere_on_page': ('Elsewhere on page', 'slow'),
    'another_page': ('Another page', 'slow'),
    'no_box': ('No box', 'slow'),
    'loose': ('Loose', 'slow'),
    'not_returned': ('Not returned', ''),
}
SCORED_OUTCOMES = tuple(outcome for outcome, (_, group) in OUTCOMES.items() if group)
MISPLACED_OUTCOMES = ('next_row', 'same_line_other_column', 'elsewhere_on_page', 'another_page')


def on_line(a, b):
    dy = min(a[4], b[4]) - max(a[2], b[2])
    return a[0] == b[0] and dy >= 0.5 * min(a[4] - a[2], b[4] - b[2])


def horizontal_overlap(a, b):
    return min(a[3], b[3]) - max(a[1], b[1])


def adjacent_row_words(path, value_boxes):
    """Words for the same field in the immediately preceding and following records."""
    match = re.fullmatch(r'(.*)\[(\d+)\](\..+)', path)
    if not match:
        return ()
    table, index, field = match.groups()
    _, own = value_boxes[path]
    neighbors = []
    for row in (int(index) - 1, int(index) + 1):
        neighbor = value_boxes.get(f'{table}[{row}]{field}')
        if neighbor is None:
            continue
        _, words = neighbor
        neighbors.extend(p for p in words if any(
            p[0] == w[0] and horizontal_overlap(p, w) > 0 and not on_line(p, w) for w in own
        ))
    return tuple(neighbors)


def misplaced(words, own, boxes, adjacent_words):
    """Classify a miss using the printed words on the value's page."""
    page = own[0][0]
    boxes = [b for b in boxes if b[0] == page]
    if not boxes:
        return 'another_page'
    printed = [p for p in words if p[0] == page]
    for w in own:
        line = [p for p in printed if on_line(w, p)]
        for b in boxes:
            if on_line(w, b) and horizontal_overlap(w, b) <= 0 and any(inside(p, b) for p in line):
                return 'same_line_other_column'

    if any(coverage(p, boxes) >= COVER for p in adjacent_words):
        return 'next_row'
    return 'elsewhere_on_page'


def coverage(target, boxes):
    """Share of the value's width that highlights cover on its own line. A highlight counts when it overlaps the
    value vertically by at least half the shorter of the two heights, so a box tight on the ink isn't penalised
    for the font's line spacing, and a box on the next row doesn't count."""
    spans = []
    for b in boxes:
        if not on_line(b, target):
            continue
        x0, x1 = max(b[1], target[1]), min(b[3], target[3])
        if x1 > x0:
            spans.append((x0, x1))
    covered, end = 0.0, None
    for x0, x1 in sorted(spans):  # length of the union of the covered spans
        if end is None or x0 > end:
            covered += x1 - x0
            end = x1
        elif x1 > end:
            covered += x1 - end
            end = x1
    return min(1.0, covered / ((target[3] - target[1]) or 1e-9))


def centred_on(own, boxes):
    """A highlight whose centre falls on one of the value's words: a tight box on part of a long number
    (the "19" of "19,593.40") still points the reviewer at the value."""
    return any(inside((b[0], b[1], b[2], b[3], b[4]), w) for b in boxes for w in own)


def judge(words, gt_box, own, printed, boxes, norm, adjacent_words, reprints=()):
    """Returns (outcome, best coverage of any of the value's words, other words shown). reprints: the other places
    the document prints the same value (an invoice number repeated on the payment stub); a highlight on one of them
    is judged as if it were on the value."""
    if not boxes:
        return 'no_box', None, None
    cov = max(coverage(w, boxes) for w in own)
    if cov < COVER and not centred_on(own, boxes):
        for rp in reprints:
            if max(coverage(w, boxes) for w in rp) >= COVER or centred_on(rp, boxes):
                return judge(words, gt_box, rp, printed, boxes, norm, adjacent_words)
        if any(coverage(c, boxes) >= COVER for c in copies(words, printed, norm, gt_box)):
            return 'other_copy', round(cov, 3), None
        return misplaced(words, own, boxes, adjacent_words), round(cov, 3), None
    own = set(own)
    others = sum(1 for w in words if w not in own and any(inside(w, b) for b in boxes))
    return ('usable' if others <= LOOSE_WORDS else 'loose'), round(cov, 3), others


def main():
    ds, s = Dataset(), b1score()
    rows = []
    for pdir in sorted(p for p in RUNS.glob('*') if p.is_dir()):
        mod = importlib.import_module(f'providers.{pdir.name}')
        for doc_id, doc in ds.docs.items():
            p = pdir / f'{doc_id}.json'
            if not p.exists():
                continue
            gt = ds.ground_truth(doc_id)
            _, words = ds.words(doc_id)
            gt_boxes = ds.value_boxes(doc_id)
            printed = {b['field']: b['text'] for b in gt['boxes']}
            flat = {}
            s.align(gt['truth'], s.unflatten(mod.flatten(json.load(open(p)))), '', flat)
            for path, t in s.leaves_of(gt['truth']):
                if t is None or path in gt.get('unreadable', []) or path not in gt_boxes:
                    continue
                v, boxes = flat.get(path, (None, None))
                blank = v is None or str(v).strip().lower() in ('', 'null', 'none')
                if blank and not boxes:
                    outcome, cov, others = 'not_returned', None, None
                else:
                    outcome, cov, others = judge(words, *gt_boxes[path], printed[path], boxes or [], s.norm,
                                                 adjacent_row_words(path, gt_boxes), ds.reprints(doc_id).get(path, ()))
                rows.append({'provider': pdir.name, 'doc': doc_id, 'type': doc['type'], 'damage': doc['damage'],
                             'path': path, 'truth': t, 'value': v, 'correct': (not blank) and s.same_on_page(v, t, gt, path),
                             'handwritten': path in gt.get('handwritten', []), 'outcome': outcome,
                             'group': OUTCOMES[outcome][1], 'coverage': cov,
                             'other_words': others, 'gt_box': json.dumps(gt_boxes[path][0]), 'boxes': json.dumps(boxes or [])})
    if not rows:
        print('no runs found in', RUNS)
        return
    with open(RESULTS / 'results.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    widths = {o: len(OUTCOMES[o][0]) for o in SCORED_OUTCOMES}
    print(f"{'provider':12} {'docs':>4} {'values':>6}  "
          + '  '.join(OUTCOMES[o][0] for o in SCORED_OUTCOMES) + '  Not returned')
    for prov in dict.fromkeys(r['provider'] for r in rows):
        rs = [r for r in rows if r['provider'] == prov]
        u = [r for r in rs if r['outcome'] != 'not_returned']
        print(f"{prov:12} {len({r['doc'] for r in rs}):4} {len(u):6}  "
              + '  '.join(f"{sum(r['outcome'] == o for r in u) / max(len(u), 1):{widths[o]}.1%}"
                          for o in SCORED_OUTCOMES)
              + f"  {sum(r['outcome'] == 'not_returned' for r in rs):12}")
    readme_table(rows)


def readme_table(rows):
    """The results table in README.md, between <!-- table:results --> and <!-- /table:results -->, best first."""
    headers = ['Provider', 'Documents', 'Values', *(label for label, _ in OUTCOMES.values())]
    lines = ['| ' + ' | '.join(headers) + ' |', '|' + '---|' * len(headers)]
    stats = []
    for prov in dict.fromkeys(r['provider'] for r in rows):
        rs = [r for r in rows if r['provider'] == prov]
        u = [r for r in rs if r['outcome'] != 'not_returned']
        share = {o: sum(r['outcome'] == o for r in u) / max(len(u), 1) for o in SCORED_OUTCOMES}
        name = getattr(importlib.import_module(f'providers.{prov}'), 'NAME', prov)
        docs = len({r['doc'] for r in rs})
        if docs < len(Dataset().docs):
            name += ' (incomplete)'
        stats.append((share['usable'], f"| {name} | {len({r['doc'] for r in rs})} | {len(u):,} | "
                      + ' | '.join(f'{v:.1%}' for v in share.values())
                      + f" | {sum(r['outcome'] == 'not_returned' for r in rs)} |"))
    lines += [line for _, line in sorted(stats, reverse=True)]
    readme = BENCH / 'README.md'
    s = readme.read_text()
    start, end = '<!-- table:results -->', '<!-- /table:results -->'
    i, j = s.index(start) + len(start), s.index(end)
    readme.write_text(s[:i] + '\n' + '\n'.join(lines) + '\n' + s[j:])


if __name__ == '__main__':
    main()
