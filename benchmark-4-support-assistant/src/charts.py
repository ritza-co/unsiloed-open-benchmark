"""python charts.py
Writes results/data.js, the numbers behind results/index.html.
Run after score.py, retrieval.py and reader.py full."""
import csv
import importlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, RESULTS = ROOT / 'data', ROOT / 'results'
PROVIDERS = sorted(p.parent.name for p in (RESULTS / 'runs').glob('*/retrieval.json'))  # every provider with a run; the display order when providers tie
FAMILIES = {  # as in the README
    'lookup': ('Lookup', 'A value in an ordinary ruled table'),
    'columns': ('Columns', 'The order of steps that run across a column break'),
    'hierarchy': ('Hierarchy', 'A value under two or three levels of headings, in a row group'),
    'continuation': ('Continuation', 'A row on a page whose table headings were printed on the page before'),
    'dense': ('Dense', 'A value in a small-print table of near-identical numbers'),
    'footnote': ('Footnote', 'A marked cell whose note gives the value that applies'),
    'equation': ('Equation', 'The numerator, denominator or subtracted term of a displayed formula'),
    'rotation': ('Rotation', 'A value in a table printed sideways'),
}
EXAMPLES = {  # one question per family, shown on the page
    'lookup': 'mp-43-7c-q01', 'columns': None, 'hierarchy': None, 'continuation': None,
    'dense': None, 'footnote': None, 'equation': 'doe-1012-conduction-q01', 'rotation': None,
}
PARSE_OUTCOMES = ('correct', 'wrong_association', 'value_missing', 'formula_lost', 'reading_order', 'unscoreable')
RETRIEVAL_OUTCOMES = ('correct', 'evidence_page_not_retrieved', *PARSE_OUTCOMES[1:])


def flatten(config, prefix=''):
    """Nested settings as (dotted name, value) pairs; JSON strings (as Unsiloed's form fields send) are shown decoded."""
    for k, v in config.items():
        if isinstance(v, str) and v[:1] in '[{':
            v = json.loads(v)
        if isinstance(v, dict) and not (prefix == '' and k == 'segment_analysis'):
            yield from flatten(v, f'{prefix}{k}.')
        else:
            yield f'{prefix}{k}', json.dumps(v) if isinstance(v, (list, dict, bool)) else str(v)


def cases(folder, stem):
    """Retrieval results for every dataset set: the base set's file, then each later set's (retrieval.py --set)."""
    files = [folder / f'{stem}.json', *sorted(folder.glob(f'{stem}-*.json'))]
    return [c for f in files for c in json.loads(f.read_text())['cases']]


SETS = {'base': 'Base set', 'hard-1': 'Hard-layouts set'}


def main():
    questions = json.loads((DATA / 'questions.json').read_text())
    manifest = {d['id']: d for d in json.loads((DATA / 'manifest.json').read_text())}
    set_of = lambda q: manifest[q['document']].get('set', 'base')
    family = {q['id']: q['family'] for q in questions}
    reader = json.loads((RESULTS / 'reader' / 'full.json').read_text())
    verdict = {(r['source'], r['id']): r['verdict'] for r in reader if not r['corruption']}
    # repeat reader runs (reader.py full --run N), complete ones only: how far each count moves between runs
    runs = [verdict]
    for path in sorted((RESULTS / 'reader').glob('run-*/full.json'), key=lambda p: int(p.parent.name[4:])):
        again = {(r['source'], r['id']): r['verdict'] for r in json.loads(path.read_text()) if not r['corruption']}
        if again.keys() == verdict.keys():
            runs.append(again)
        else:
            print(f'skipped {path.parent.name}: not every question was asked')

    sources = []
    for sid in ('reference', *PROVIDERS):
        if sid == 'reference':
            name, settings = 'Reference transcript', 'A faithful transcript of every page, typed from the generator'
            config = []
            parse = {q['id']: 'correct' for q in questions}
            ret = cases(RESULTS, 'reference-retrieval')
        else:
            mod = importlib.import_module(f'providers.{sid}')
            name, settings = mod.NAME, mod.SETTINGS_SOURCE
            config = [{'name': k, 'value': v} for k, v in flatten(mod.CONFIG)]
            parse = {r['id']: r['outcome'] for r in csv.DictReader(open(RESULTS / 'runs' / sid / 'results.csv'))}
            ret = cases(RESULTS / 'runs' / sid, 'retrieval')
        retrieved = {c['id']: c['retrieved'] for c in ret}
        answers = Counter(verdict[sid, q['id']] for q in questions)
        sources.append({
            'id': sid, 'name': name, 'reference': sid == 'reference', 'settings': settings, 'config': config,
            'answers': {k: answers[k] for k in ('correct', 'wrong', 'not_answered')},
            'runs': [{k: sum(run[sid, q['id']] == k for q in questions) for k in ('correct', 'wrong', 'not_answered')}
                     for run in runs],
            'by_set': {name: {k: sum(verdict[sid, q['id']] == k for q in questions if set_of(q) == name)
                              for k in ('correct', 'wrong', 'not_answered')} for name in SETS},
            'parse': {k: sum(v == k for v in parse.values()) for k in PARSE_OUTCOMES},
            'retrieval': {k: sum(v == k for v in retrieved.values()) for k in RETRIEVAL_OUTCOMES},
            'families': {f: {k: sum(verdict[sid, q['id']] == k for q in questions if q['family'] == f)
                             for k in ('correct', 'wrong', 'not_answered')} for f in FAMILIES},
        })

    checks = []
    for label, key, meaning in (
            ('Answer deleted', 'answer deleted', 'The value, formula symbol or step removed from the excerpts'),
            ('Part removed', 'part removed', "The answer's note, formula term or step removed"),
            ('Values rotated', 'values rotated', "Each table row's values moved one column")):
        rows = [r for r in reader if r['corruption'] == key]
        checks.append({'label': label, 'meaning': meaning, 'asked': len(rows),
                       'credited': sum(r['verdict'] == 'correct' for r in rows)})

    by_id = {q['id']: q for q in questions}
    fams = []
    for f, (label, keep) in FAMILIES.items():
        qid = EXAMPLES[f] or next(q['id'] for q in questions if q['family'] == f)
        q = by_id[qid]
        fams.append({'key': f, 'label': label, 'keep': keep, 'count': sum(family[i] == f for i in family),
                     'example': q['question'], 'answer': f"{q['value']} {q.get('unit') or ''}".strip()})

    top_k = json.loads((RESULTS / 'reference-retrieval.json').read_text())['top_k']
    data = {'built': date.today().isoformat(), 'docs': len(manifest), 'pages': sum(d['pages'] for d in manifest.values()),
            'questions': len(questions), 'model': 'Claude Haiku 5.5', 'top_k': top_k, 'reader_runs': len(runs),
            'sets': [{'id': name, 'label': label, 'docs': sum(d.get('set', 'base') == name for d in manifest.values()),
                      'pages': sum(d['pages'] for d in manifest.values() if d.get('set', 'base') == name),
                      'questions': sum(set_of(q) == name for q in questions)} for name, label in SETS.items()],
            'families': fams, 'sources': sources, 'checks': checks}
    (RESULTS / 'data.js').write_text('window.RESULTS = ' + json.dumps(data, indent=1, ensure_ascii=False) + ';\n')
    print(f"wrote {RESULTS / 'data.js'}: {len(sources)} sources")


if __name__ == '__main__':
    main()
