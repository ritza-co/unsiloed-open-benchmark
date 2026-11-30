"""python run.py <provider> [--pilot] [packet ids...]
Sends each packet (default: the benchmark's packets in paths.PACKETS) to one provider and saves the raw response,
unmodified, to results/runs/<provider>/<packet>.json, with the exact configuration sent beside it as
<packet>.config.json. The only edit to a response is that signed query strings are cut from S3 links (they
carry temporary credentials). --pilot sends only the pilot document (paths.PILOT) cut out of its packet.
Existing results are kept; delete a file to rerun it."""
import importlib
import json
import re
import sys
import time

from dotenv import load_dotenv

import packets
from paths import BENCH, PACKETS, PILOT, REPO, RUNS

SIGNED = re.compile(r'(https://[^"\s?]*amazonaws\.com[^"\s?]*)\?[^"\s]*')

for env in (BENCH / '.env', REPO / '.env', REPO.parent / '.env'):  # benchmark, repository, workspace
    load_dotenv(env)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    pilot = '--pilot' in args
    args = [a for a in args if a != '--pilot']
    name, ids = args[0], args[1:]
    provider = importlib.import_module(f'providers.{name}')
    targets = [packets.pilot(PILOT)] if pilot else [packets.full(p) for p in ids or PACKETS]
    for run_id, pdf, gt in targets:
        out = RUNS / name / f'{run_id}.json'
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            print(name, run_id, 'cached')
            continue
        config = provider.config_for(packets.taxonomy(gt['kind']))
        try:
            t0 = time.time()
            raw = provider.run(pdf, config)
            out.write_text(SIGNED.sub(r'\1', json.dumps(raw, indent=1, default=str)))
            out.with_suffix('.config.json').write_text(json.dumps(config, indent=1))  # exactly what was sent
            print(name, run_id, f'ok in {time.time() - t0:.0f}s', flush=True)
        except Exception as e:  # keep going; failures are listed in the log
            print(name, run_id, 'ERROR', str(e)[:300], flush=True)


if __name__ == '__main__':
    main()
