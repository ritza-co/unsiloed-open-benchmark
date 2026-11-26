"""python check_adapter.py <name> [doc ids...] [--run]
Checks a Benchmark 2 adapter (providers/<name>.py) before a full run. Uses the saved response in results/runs/<name>/
for each document, or with --run calls the provider for documents that have none (the response isn't saved; use
run.py). Default document: invoice-01. Exits 1 if anything fails.

Checks: flatten() returns {path: (value, [boxes])}; every box is (page, x0, y0, x1, y1) on a real page with
coordinates from 0 to 1; and how many values have a box that lands on the value (see SCORING.md)."""
import collections
import importlib
import json
import sys

from dotenv import load_dotenv

from common import BENCH, REPO, RUNS, Dataset, b1score
from score import MISPLACED_OUTCOMES, adjacent_row_words, judge

FAILED = []


def say(ok, msg):
    print(f"  {'ok  ' if ok is True else 'WARN' if ok is None else 'FAIL'}  {msg}")
    if ok is False:
        FAILED.append(msg)


def main():
    args = sys.argv[1:]
    live = '--run' in args
    args = [a for a in args if a != '--run']
    if not args:
        sys.exit(__doc__)
    name, docs = args[0], args[1:] or ['invoice-01']
    for env in (BENCH / '.env', REPO / '.env'):
        load_dotenv(env)
    mod = importlib.import_module(f'providers.{name}')
    ds, s = Dataset(), b1score()
    print(f'Adapter providers/{name}.py')
    for attr in ('NAME', 'BOXES'):
        say(isinstance(getattr(mod, attr, None), str), f'{attr} = {getattr(mod, attr, None)!r}')
    for fn in ('schema_for', 'run', 'flatten'):
        say(callable(getattr(mod, fn, None)), f'{fn}() defined')
    b1 = getattr(mod, 'B1', None)
    if b1 is not None and not getattr(mod, 'REUSES_B1_RUNS', False):
        say(getattr(b1, 'CITATIONS', None) is True, 'Benchmark 1 adapter has CITATIONS = True')

    for doc in docs:
        print(f'\nDocument {doc}')
        if doc not in ds.docs:
            say(False, f'no document {doc} in Benchmark 1\'s manifest')
            continue
        saved = RUNS / name / f'{doc}.json'
        if saved.exists():
            raw = json.load(open(saved))
            say(True, f'using the saved response {saved.relative_to(BENCH)}')
        elif live:
            schema = mod.schema_for(ds.schemas[ds.docs[doc]['type']])
            raw = json.loads(json.dumps(mod.run(ds.pdf(doc), schema), default=str))
            say(True, 'called the provider (response not saved)')
        else:
            say(False, f'no saved response at {saved.relative_to(BENCH)}: run `python run.py {name} {doc}` or add --run')
            continue
        flat = mod.flatten(raw)
        bad = [p for p, v in flat.items() if not (isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], list))]
        say(not bad, 'every entry is (value, [boxes])' + (f'; not for {bad[:3]}' if bad else ''))
        if bad:
            continue
        pages = ds.docs[doc]['pages']
        problems = []
        for p, (_, boxes) in flat.items():
            for b in boxes:
                if not (isinstance(b, (tuple, list)) and len(b) == 5):
                    problems.append(f'{p}: {b!r} is not (page, x0, y0, x1, y1)')
                elif not (isinstance(b[0], int) and 1 <= b[0] <= pages):
                    problems.append(f'{p}: page {b[0]!r} (the document has pages 1-{pages})')
                elif not all(-0.01 <= v <= 1.01 for v in b[1:]) or b[1] > b[3] or b[2] > b[4]:
                    problems.append(f'{p}: {b!r} is not page fractions with x0 <= x1 and y0 <= y1')
        say(not problems, 'every box is (page, x0, y0, x1, y1) in page fractions' + (f'; {problems[:3]}' if problems else ''))
        if problems:
            continue
        no_box = sum(1 for _, b in flat.values() if not b)
        if no_box:
            say(None, f'{no_box} of {len(flat)} values have no box')
        gt = ds.ground_truth(doc)
        _, words = ds.words(doc)
        value_boxes = ds.value_boxes(doc)
        printed = {b['field']: b['text'] for b in gt['boxes']}
        aligned = {}
        s.align(gt['truth'], s.unflatten(flat), '', aligned)
        outcomes = collections.Counter()
        for path, t in s.leaves_of(gt['truth']):
            if t is None or path in gt.get('unreadable', []) or path not in value_boxes:
                continue
            v, boxes = aligned.get(path, (None, None))
            if v is None and not boxes:
                outcomes['not_returned'] += 1
            else:
                outcome, _, _ = judge(words, *value_boxes[path], printed[path], boxes or [], s.norm,
                                      adjacent_row_words(path, value_boxes), ds.reprints(doc).get(path, ()))
                outcomes[outcome] += 1
        n = sum(outcomes.values())
        say(outcomes['usable'] > 0.5 * n or None, f"{outcomes['usable']} of {n} values have a usable highlight")
        print('        ' + ', '.join(f'{k.replace("_", " ")} {v}' for k, v in outcomes.most_common()))
        if sum(outcomes[o] for o in MISPLACED_OUTCOMES) > 0.5 * n:
            print('        most boxes miss: check the coordinate units, the page origin (top left) and the page numbering (from 1)')

    print('\n' + ('All checks passed.' if not FAILED else f'{len(FAILED)} check(s) failed.'))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
