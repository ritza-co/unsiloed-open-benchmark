"""python check_adapter.py <name> [doc ids...] [--run]
Checks an adapter (providers/<name>.py) before a full run. Uses the saved response in results/runs/<name>/ for each
document, or with --run calls the provider for documents that have none (the response isn't saved; use run.py).
Default document: invoice-01. Exits 1 if anything fails.

Checks: the adapter has every part the scorer uses; schema_for() returns a JSON-serialisable schema for every
document type; flatten() returns {path: (value, confidence)} with confidence in 0-1 or None; every path exists in
the schema; and how many of the document's values came back, and how many are right."""
import importlib
import json
import re
import sys

from dotenv import load_dotenv

import score
from paths import BENCH, DATA, REPO, RUNS

FAILED = []


def say(ok, msg):
    print(f"  {'ok  ' if ok is True else 'WARN' if ok is None else 'FAIL'}  {msg}")
    if ok is False:
        FAILED.append(msg)


def pattern(path):
    return re.sub(r'\[\d+\]', '[*]', path)


def schema_paths(schema, p=''):
    """Every leaf path a schema allows, with [*] for list indexes."""
    t = schema.get('type')
    t = next((x for x in t if x != 'null'), None) if isinstance(t, list) else t
    for alt in schema.get('anyOf', []):
        if alt.get('type') != 'null':
            yield from schema_paths(alt, p)
    if t == 'object' or 'properties' in schema:
        for k, v in schema.get('properties', {}).items():
            yield from schema_paths(v, f'{p}.{k}' if p else k)
    elif t == 'array':
        yield from schema_paths(schema.get('items', {}), f'{p}[*]')
    elif not schema.get('anyOf'):
        yield p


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
    manifest = {d['id']: d for d in json.load(open(DATA / 'manifest.json'))}
    schemas = {p.stem: json.load(open(p)) for p in (DATA / 'schemas').glob('*.json')}

    print(f'Adapter providers/{name}.py')
    for attr in ('NAME', 'SIGNAL', 'REVIEW_RULE', 'REVIEW_SOURCE'):
        say(isinstance(getattr(mod, attr, None), str) and bool(getattr(mod, attr)), f'{attr} = {getattr(mod, attr, None)!r}')
    for fn in ('schema_for', 'run', 'flatten', 'automate'):
        say(callable(getattr(mod, fn, None)), f'{fn}() defined')
    say(isinstance(getattr(mod, 'CITATIONS', False), bool), f"CITATIONS = {getattr(mod, 'CITATIONS', '(not set: only needed if Benchmark 2 has to switch boxes on)')}")
    for typ, schema in schemas.items():
        try:
            json.dumps(mod.schema_for({'type': typ, 'schema': schema}))
        except Exception as e:
            say(False, f'schema_for({typ}) failed: {e}')
    say(True, f'schema_for() returns a JSON-serialisable schema for all {len(schemas)} document types')
    for label in (0.0, 0.5, 0.95, 1.0, None):
        try:
            r = mod.automate(label)
        except Exception as e:
            r = e
        if not isinstance(r, bool):
            say(False, f'automate({label}) returned {r!r}, not True or False')
            break
    else:
        say(True, 'automate() returns True or False for scores 0-1 and None')

    for doc in docs:
        print(f'\nDocument {doc}')
        if doc not in manifest:
            say(False, f'no document {doc} in data/manifest.json')
            continue
        saved = RUNS / name / f'{doc}.json'
        if saved.exists():
            raw = json.load(open(saved))
            say(True, f'using the saved response {saved.relative_to(BENCH)}')
        elif live:
            schema = mod.schema_for({'type': manifest[doc]['type'], 'schema': schemas[manifest[doc]['type']]})
            raw = json.loads(json.dumps(mod.run(DATA / 'documents' / f'{doc}.pdf', schema), default=str))
            say(True, 'called the provider (response not saved)')
        else:
            say(False, f'no saved response at {saved.relative_to(BENCH)}: run `python run.py {name} {doc}` or add --run')
            continue
        try:
            flat = mod.flatten(raw)
        except Exception as e:
            say(False, f'flatten() raised {type(e).__name__}: {e}')
            continue
        if not isinstance(flat, dict) or not flat:
            say(False, f'flatten() returned {type(flat).__name__} with {len(flat or [])} entries; expected a non-empty dict')
            continue
        bad = [(p, v) for p, v in flat.items() if not (isinstance(v, tuple) and len(v) == 2)]
        say(not bad, f'every entry is (value, confidence)' + (f'; not for {bad[:2]}' if bad else ''))
        if bad:
            continue
        out = [(p, c) for p, (_, c) in flat.items() if c is not None and not (isinstance(c, (int, float)) and 0 <= c <= 1)]
        say(not out, 'confidence is a number from 0 to 1, or None' + (f'; not for {out[:3]}' if out else ''))
        none = sum(c is None for _, c in flat.values())
        if none:
            say(None, f'{none} of {len(flat)} values have no confidence (they always go to review)' if none < len(flat) else
                f'no value has a confidence score: with nothing to flag, every value is written straight in')
        allowed = set(schema_paths(schemas[manifest[doc]['type']]))
        unknown = sorted({pattern(p) for p in flat} - allowed)
        say(not unknown, 'every path is in the schema' + (f'; unknown: {unknown[:5]} (paths look like line_items[2].amount)' if unknown else ''))
        labels = {}
        if hasattr(mod, 'flatten_labels'):
            labels = {p: lab for p, (_, lab) in mod.flatten_labels(raw).items()}
            say(set(labels) == set(flat), 'flatten_labels() returns the same paths as flatten()')
        gt = json.load(open(DATA / 'ground_truth' / f'{doc}.json'))
        aligned = {}
        score.align(gt['truth'], score.unflatten(flat), '', aligned)
        truth = [(p, t) for p, t in score.leaves_of(gt['truth']) if t is not None and p not in gt.get('unreadable', [])]
        got = [p for p, _ in truth if aligned.get(p, (None, None))[0] not in (None, '')]
        right = [p for p, t in truth if score.same_on_page(aligned.get(p, (None, None))[0], t, gt, p)]
        say(len(got) > 0.5 * len(truth) or None, f'{len(got)} of {len(truth)} ground-truth values came back; {len(right)} are right')
        missed = [p for p, _ in truth if p not in got][:5]
        if missed:
            print(f'        not returned, for example: {", ".join(missed)}')
        auto = sum(bool(mod.automate(c, labels.get(p))) for p, (_, c) in flat.items())
        print(f'        your review rule sends {len(flat) - auto} of {len(flat)} values to a person')

    print('\n' + ('All checks passed.' if not FAILED else f'{len(FAILED)} check(s) failed.'))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
