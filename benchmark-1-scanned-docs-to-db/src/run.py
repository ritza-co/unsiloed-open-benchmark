"""python run.py <provider> [--pilot] [doc ids...]
Runs one provider over every document in data/documents/ (or the ids given) and saves each raw response,
unmodified, to results/runs/<provider>/<id>.json, with the exact schema sent beside it as <id>.schema.json.
Existing results are kept; delete a file to rerun it. --pilot runs the 20-document pilot subset."""
import importlib
import json
import sys

from dotenv import load_dotenv

from paths import BENCH, DATA, REPO, RUNS

for env in (BENCH / '.env', REPO / '.env'):  # API keys
    load_dotenv(env)


def main():
    args = sys.argv[1:]
    pilot = '--pilot' in args
    if pilot:
        args.remove('--pilot')
    name, ids = args[0], args[1:]
    docs = {d['id']: d for d in json.load(open(DATA / 'manifest.json'))}
    targets = {p.stem: {'type': p.stem, 'schema': json.load(open(p))} for p in (DATA / 'schemas').glob('*.json')}
    if pilot:  # the pilot subset marked in the dataset's manifest
        ids = ids or [i for i, d in docs.items() if d.get('pilot')]
    provider = importlib.import_module(f'providers.{name}')
    for i in ids or list(docs):
        out = RUNS / name / f'{i}.json'
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            print(name, i, 'cached')
            continue
        try:
            schema = provider.schema_for(targets[docs[i]['type']])
            raw = provider.run(DATA / 'documents' / f'{i}.pdf', schema)
            out.write_text(json.dumps(raw, indent=1, default=str))
            out.with_suffix('.schema.json').write_text(json.dumps(schema, indent=1))  # exactly what was sent
            print(name, i, 'ok', flush=True)
        except Exception as e:  # keep going; failures are listed in the log
            print(name, i, 'ERROR', str(e)[:300], flush=True)


if __name__ == '__main__':
    main()
