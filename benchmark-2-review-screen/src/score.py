"""python score.py
Scores every provider's boxes against where each value is printed. Writes results/results.csv, one row per
(provider, document, value), prints the summary and updates the results table in README.md.

Each value gets one outcome, from the reviewer's point of view:
  usable       the highlight covers the value and shows at most LOOSE_WORDS other words
  loose        the highlight covers the value but also a large area (a block, a table, a page)
  other_copy   the highlight misses the value but covers the same text printed somewhere else on the page
               (a W-2's second copy, a name repeated in a footer): the reviewer can check the text, not the field
  wrong_place  highlights exist but none covers the value or another copy of it
  no_box       a value came back with no highlight
  not_returned the provider returned no value at all (reported beside the ranking, not in it)
"Covers" means highlights on the line of one of the value's printed words span at least COVER of that word's width
(see coverage()), or a highlight is centred on one of the value's words, so a highlight on part of a value (the year
of a date, the first digits of an amount) still shows the reviewer where it is.
Other words are printed words whose centre is inside a box, apart from the value's own words.

Scored values: every non-blank ground-truth value with a printed box, minus those Benchmark 1 marks unreadable."""
import csv
import importlib
import json

from common import BENCH, RESULTS, RUNS, Dataset, b1score, copies, inside

COVER = 0.4  # of one word's width: glyph boxes include side bearings, so a box tight on the ink covers less than all
LOOSE_WORDS = 10


def coverage(target, boxes):
    """Share of the value's width that highlights cover on its own line. A highlight counts when it overlaps the
    value vertically by at least half the shorter of the two heights, so a box tight on the ink isn't penalised
    for the font's line spacing, and a box on the next row doesn't count."""
    spans = []
    for b in boxes:
        if b[0] != target[0]:
            continue
        dy = min(b[4], target[4]) - max(b[2], target[2])
        if dy < 0.5 * min(b[4] - b[2], target[4] - target[2]):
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


def judge(words, gt_box, own, printed, boxes, norm):
    """Returns (outcome, best coverage of any of the value's words, other words shown)."""
    if not boxes:
        return 'no_box', None, None
    cov = max(coverage(w, boxes) for w in own)
    if cov < COVER and not centred_on(own, boxes):
        if any(coverage(c, boxes) >= COVER for c in copies(words, printed, norm, gt_box)):
            return 'other_copy', round(cov, 3), None
        return 'wrong_place', round(cov, 3), None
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
                    outcome, cov, others = judge(words, *gt_boxes[path], printed[path], boxes or [], s.norm)
                rows.append({'provider': pdir.name, 'doc': doc_id, 'type': doc['type'], 'damage': doc['damage'],
                             'path': path, 'truth': t, 'value': v, 'correct': (not blank) and s.same_on_page(v, t, gt, path),
                             'handwritten': path in gt.get('handwritten', []), 'outcome': outcome, 'coverage': cov,
                             'other_words': others, 'gt_box': json.dumps(gt_boxes[path][0]), 'boxes': json.dumps(boxes or [])})
    if not rows:
        print('no runs found in', RUNS)
        return
    with open(RESULTS / 'results.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    outs = ('usable', 'loose', 'other_copy', 'wrong_place', 'no_box')
    print(f"{'provider':10} {'docs':>4} {'values':>6}  " + '  '.join(f'{o:>11}' for o in outs) + ' | not returned')
    for prov in dict.fromkeys(r['provider'] for r in rows):
        rs = [r for r in rows if r['provider'] == prov]
        u = [r for r in rs if r['outcome'] != 'not_returned']
        print(f"{prov:10} {len({r['doc'] for r in rs}):4} {len(u):6}  "
              + '  '.join(f"{sum(r['outcome'] == o for r in u) / max(len(u), 1):11.1%}" for o in outs)
              + f" | {sum(r['outcome'] == 'not_returned' for r in rs):7}")
    readme_table(rows)


def readme_table(rows):
    """The results table in README.md, between <!-- table:results --> and <!-- /table:results -->, best first."""
    lines = ['| Provider | Documents | Values | Usable | Other copy | Loose | Wrong place | No box | Not returned |',
             '|---|---|---|---|---|---|---|---|---|']
    stats = []
    for prov in dict.fromkeys(r['provider'] for r in rows):
        rs = [r for r in rows if r['provider'] == prov]
        u = [r for r in rs if r['outcome'] != 'not_returned']
        share = {o: sum(r['outcome'] == o for r in u) / max(len(u), 1) for o in ('usable', 'other_copy', 'loose', 'wrong_place', 'no_box')}
        name = getattr(importlib.import_module(f'providers.{prov}'), 'NAME', prov)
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
