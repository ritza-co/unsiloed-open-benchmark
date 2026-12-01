"""python check_adapter.py <name> [--run]
Checks an adapter (providers/<name>.py) before a run, without calling the provider unless --run is given.

Checks: the adapter has every part the runner and scorer use; config_for() returns JSON for both kinds of file;
segments() on the saved pilot response (results/runs/<name>/<pilot>.json) returns well-formed segments whose types
are in the taxonomy, and how the pilot scores. --run sends the pilot document first if there's no saved response."""
import importlib
import json
import sys

from dotenv import load_dotenv

import packets
from paths import BENCH, PILOT, REPO, RUNS
from run import SIGNED
from score import score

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
    for env in (BENCH / '.env', REPO / '.env', REPO.parent / '.env'):  # benchmark, repository, workspace
        load_dotenv(env)
    name = args[0]
    mod = importlib.import_module(f'providers.{name}')
    print(f'{name}: parts')
    for part in ('NAME', 'METHOD', 'METHOD_SOURCE', 'config_for', 'run', 'segments'):
        say(hasattr(mod, part), part)
    print(f'{name}: configuration')
    for kind in ('loan', 'claim'):
        try:
            cfg = mod.config_for(packets.taxonomy(kind))
            json.dumps(cfg)
            say(True, f'config_for({kind}) is JSON ({len(json.dumps(cfg))} bytes)')
        except Exception as e:
            say(False, f'config_for({kind}): {e}')
    run_id, pdf, gt = packets.pilot(PILOT)
    raw_path = RUNS / name / f'{run_id}.json'
    print(f'{name}: pilot {run_id}')
    if not raw_path.exists() and live:
        cfg = mod.config_for(packets.taxonomy(gt['kind']))
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(SIGNED.sub(r'\1', json.dumps(mod.run(pdf, cfg), indent=1, default=str)))
        raw_path.with_suffix('.config.json').write_text(json.dumps(cfg, indent=1))
    if not raw_path.exists():
        say(None, 'no saved pilot response; run `python run.py %s --pilot` or add --run' % name)
    else:
        raw = json.load(open(raw_path))
        cfg = json.load(open(raw_path.with_suffix('.config.json')))
        segs = mod.segments(raw, cfg)
        ids = {t['id'] for t in packets.taxonomy(gt['kind'])['types']}
        say(isinstance(segs, list) and bool(segs), f'segments() returned {len(segs) if isinstance(segs, list) else segs!r}')
        for s in segs:
            ok = isinstance(s.get('pages'), list) and all(isinstance(p, int) and 1 <= p <= gt['pages'] for p in s['pages'])
            say(ok, f"pages {s.get('pages')} within 1..{gt['pages']}")
            say(s.get('type') in ids or (None if s.get('type') is None else False), f"type {s.get('type')!r} in the taxonomy")
            c = s.get('confidence')
            say(c is None or (isinstance(c, (int, float)) and 0 <= c <= 1), f'confidence {c!r} in 0-1 or None')
        res = score(gt, segs)['summary']
        say(True, f"pilot scores: pages on the wrong schema {res['pages_wrong_schema']}/{res['pages']}")
    print('FAILED: ' + '; '.join(FAILED) if FAILED else 'all checks passed')
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
