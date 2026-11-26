"""python run.py <provider> [doc ids...]
Runs one provider over every document (or the ids given) and saves each raw response, unmodified, to
results/runs/<provider>/<id>.json with the exact schema sent beside it. Existing results are kept.
A provider whose Benchmark 1 request already returns boxes (REUSES_B1_RUNS) has its Benchmark 1 responses
copied instead of being run again, since the request would be identical."""
import importlib
import json
import shutil
import sys

from dotenv import load_dotenv

from common import B1, BENCH, REPO, RUNS, Dataset

for env in (BENCH / '.env', REPO / '.env'):  # API keys
    load_dotenv(env)


def main():
    prov, ids = sys.argv[1], sys.argv[2:]
    ds = Dataset()
    provider = importlib.import_module(f'providers.{prov}')
    for i in ids or list(ds.docs):
        out = RUNS / prov / f'{i}.json'
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            print(prov, i, 'cached')
            continue
        if getattr(provider, 'REUSES_B1_RUNS', False):
            src = B1 / 'results' / 'runs' / prov / f'{i}.json'
            if src.exists():
                shutil.copy(src, out)
                shutil.copy(src.with_suffix('.schema.json'), out.with_suffix('.schema.json'))
                print(prov, i, 'copied from Benchmark 1')
                continue
        try:
            schema = provider.schema_for(ds.schemas[ds.docs[i]['type']])
            raw = provider.run(ds.pdf(i), schema)
            out.write_text(json.dumps(raw, indent=1, default=str))
            out.with_suffix('.schema.json').write_text(json.dumps(schema, indent=1))
            print(prov, i, 'ok', flush=True)
        except Exception as e:
            print(prov, i, 'ERROR', str(e)[:300], flush=True)


if __name__ == '__main__':
    main()
