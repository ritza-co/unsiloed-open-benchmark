"""python reader.py trial [--limit N]
The LLM reader: TypeSafe's Jev reads the top-5 retrieved chunks for a question and (1) picks the answer from options
drawn from the answer key, (2) rates how clearly the text states it. A question counts as answered when Jev picks the
right option with probability >= PICK and rates the support >= SUPPORT. Every request and response is saved.

The trial runs the faithful transcript, three corrupted versions of it (answer deleted, table values shifted one
column, the answer's note or formula part removed), then the four providers, on the trial set: the questions where
providers' retrieval outcomes disagree most, up to five per layout family."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import re
import time

import requests

from scoring import normalize, same_column, matching_row, words

ROOT = Path(__file__).resolve().parents[1]
DATA, RESULTS = ROOT / 'data', ROOT / 'results'
OUT = RESULTS / 'reader-trial'
API = 'https://api.typesafe.ai/v1/systemone'
PROVIDERS = ('unsiloed', 'reducto', 'extend', 'llama')
NOT_GIVEN = 'The text does not give this'
PICK, SUPPORT = 0.5, 1.5
LEVELS = ['The text does not contain the information needed to answer this question.',
          'The value appears, but the text does not make clear which row, column, note or formula it belongs to.',
          'The text clearly states the answer for exactly the item the question asks about.']


def key():
    for line in (Path.home() / 'Work/Ritza/TypeSafe/.env').read_text().splitlines():
        if line.startswith('TYPESAFE_API_KEY='):
            return line.split('=', 1)[1].strip().strip('"')
    raise SystemExit('TYPESAFE_API_KEY not found')


def grid_for(claim, reference):
    """The answer's table from the faithful transcript: (headers, rows, row index, column index)."""
    for page in (claim['page'], claim.get('header_page', claim['page'])):
        for t in normalize(reference[(claim['document'], page)]).tables:
            if t.headers and (words(t.caption, claim['table_title']) or words(t.caption, claim['table_id'])):
                headers = t.headers
                col = next((i for i, p in enumerate(headers) if same_column(p, claim['column'], claim['unit'])), None)
                if col is None:
                    continue
                pages = [claim['page']]
                rows = [r for pg in pages for tt in normalize(reference[(claim['document'], pg)]).tables
                        if len(tt.rows) and len(tt.rows[0]) == len(headers) for r in tt.rows]
                r = next((i for i, row in enumerate(rows) if matching_row(row, claim['row'])), None)
                if r is not None:
                    return headers, rows, r, col
    return None


def options(claim, reference, rng):
    unit = ''  # bare values: a table can mix units across columns, so a unit on every option would mislabel some
    right = claim['value'] + unit
    pool = []
    if claim['kind'] == 'table':
        g = grid_for(claim, reference)
        if g:
            headers, rows, r, c = g
            labels = len(claim['row'])
            pool += [rows[r][j] for j in range(labels, len(headers)) if j != c]
            pool += [rows[i][c] for i in (r - 1, r + 1) if 0 <= i < len(rows)]
        pool += [claim.get('base_value', ''), claim.get('decoy', '')]
        pool = [v + unit for v in pool if v and v != '—' and re.fullmatch(r'-?\d+(?:\.\d+)?', v)]
    elif claim['kind'] == 'formula':
        e = claim['expression']
        def flat(x):
            return x if isinstance(x, str) else ' - '.join(map(flat, x[1:])) if x[0] == '-' else f'sqrt({flat(x[1])})' if x[0] == 'sqrt' else ''
        num, den = e[1], e[2]
        pool = [flat(num), flat(den)] + ([num[1], num[2]] if not isinstance(num, str) and num[0] == '-' else [])
        part = claim['column'][0]
        right = flat(num if part == 'numerator' else den if part == 'denominator' else num[2])
    else:  # order
        pool = [claim['before'], claim['lead'], claim['decoy'], *claim.get('other_actions', [])]
    seen, opts = {right}, [right]
    for v in pool:
        if v not in seen:
            seen.add(v)
            opts.append(v)
    opts = opts[:6]
    rng.shuffle(opts)
    return right, opts + [NOT_GIVEN]


def corrupt(kind, claim, text):
    if kind == 'answer deleted':
        for v in {claim['value'], claim.get('base_value', '')} - {''}:
            text = re.sub(r'(?<![\w.])' + re.escape(v) + r'(?!\w|\.\d)', '', text)
        if claim['kind'] == 'order':
            text = text.replace(claim['value'], '')
        return text
    if kind == 'values shifted':  # table rows "label | a | b | c" -> "label | | a | b"
        def shift(line):
            cells = line.split(' | ')
            return ' | '.join(cells[:1] + [''] + cells[1:-1]) if len(cells) > 2 else line
        return '\n'.join(shift(l) for l in text.splitlines())
    if kind == 'part removed':
        if claim['kind'] == 'table' and claim['qualifier']:
            return '\n'.join(l for l in text.splitlines() if not l.strip().startswith(claim['marker']))
        if claim['kind'] == 'formula':
            sym = claim['value'].split(' ')[0]  # the asked-about symbol, written A_s or A_{s}
            base, _, sub = sym.partition('_')
            return re.sub(r'(?<![A-Za-z\\])' + re.escape(base) + r'_\{?' + re.escape(sub) + r'\}?', 'Z_{q}', text) if sub else text
        if claim['kind'] == 'order':
            return text.replace(claim['before'], claim['value']).replace(claim['value'], claim['before'], 1)
    return text


def ask(api_key, name, document, claim, opts):
    body = {'document': document, 'model': 'speed_latest', 'questions': {
        'answer': {'type': 'choice', 'instructions': claim['question'], 'criteria': {o: None for o in opts}},
        'support': {'type': 'score', 'instructions': f"How clearly does this text answer: {claim['question']}",
                    'criteria': LEVELS}}}
    for attempt in range(4):
        r = requests.post(API, headers={'Authorization': f'Bearer {api_key}'}, json=body, timeout=120)
        if r.status_code == 200:
            break
        time.sleep(3 * (attempt + 1))
    out = OUT / 'calls'
    out.mkdir(parents=True, exist_ok=True)
    (out / f'{name}.json').write_text(json.dumps({'request': body, 'status': r.status_code, 'response': r.json() if r.ok else r.text},
                                                 indent=1, ensure_ascii=False))
    r.raise_for_status()
    return r.json()['answers']


def trial_set(claims):
    outcome = defaultdict(dict)
    for p in PROVIDERS:
        for c in json.loads((RESULTS / 'runs' / p / 'retrieval.json').read_text())['cases']:
            outcome[c['id']][p] = c['retrieved']
    by_family = defaultdict(list)
    for c in claims:
        o = outcome[c['id']]
        spread = len(set(o.values())) + (0.5 if 'correct' in o.values() and len(set(o.values())) > 1 else 0)
        by_family[c['family']].append((-spread, c['id']))
    return {i for fam in by_family.values() for _, i in sorted(fam)[:5]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['trial'])
    ap.add_argument('--limit', type=int)
    args = ap.parse_args()
    claims = {c['id']: c for c in json.loads((DATA / 'questions.json').read_text())}
    reference = {(p['document'], p['page']): p['blocks'] for p in json.loads((DATA / 'reference-pages.json').read_text())}
    chosen = sorted(trial_set(claims.values()))[:args.limit]
    retrieved = {'reference': {c['id']: c for c in json.loads((RESULTS / 'reference-retrieval.json').read_text())['cases']}}
    for p in PROVIDERS:
        retrieved[p] = {c['id']: c for c in json.loads((RESULTS / 'runs' / p / 'retrieval.json').read_text())['cases']}
    api_key = key()
    runs = [('reference', None), ('reference', 'answer deleted'), ('reference', 'values shifted'), ('reference', 'part removed')]
    runs += [(p, None) for p in PROVIDERS]
    rows = []
    for source, corruption in runs:
        for qid in chosen:
            c = claims[qid]
            if corruption == 'values shifted' and c['kind'] != 'table':
                continue
            if corruption == 'part removed' and not (c['qualifier'] or c['kind'] in ('formula', 'order')):
                continue
            rng = random.Random(qid)
            right, opts = options(c, reference, rng)
            chunks = [r['text'] for r in retrieved[source][qid]['ranked']]
            if corruption:
                chunks = [corrupt(corruption, c, t) for t in chunks]
            document = '\n\n---\n\n'.join(chunks)
            tag = f"{source}-{(corruption or 'as-is').replace(' ', '-')}-{qid}"
            a = ask(api_key, tag, document, c, opts)
            pick, prob = a['answer']['choice'], a['answer']['probabilities'].get(right, 0)
            support = a['support']['score']
            answered = pick == right and prob >= PICK and support >= SUPPORT
            rows.append({'source': source, 'corruption': corruption or '', 'id': qid, 'family': c['family'],
                         'right': right, 'pick': pick, 'p_right': round(prob, 3), 'support': round(support, 2),
                         'answered': answered, 'retrieved': retrieved[source][qid]['retrieved']})
            print(f"{tag:70} pick={'RIGHT' if pick == right else pick[:22]:22} p={prob:.2f} support={support:.2f} -> {answered}")
    (OUT / 'trial.json').write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    summary = Counter((r['source'], r['corruption'], r['answered']) for r in rows)
    for k in sorted(summary):
        print(k, summary[k])


if __name__ == '__main__':
    main()
