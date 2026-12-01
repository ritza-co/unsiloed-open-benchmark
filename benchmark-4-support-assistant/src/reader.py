"""python reader.py trial|full [--backend cli|api] [--workers N] [--limit N] [--run N]
The LLM reader: Claude Haiku 5.5 reads the top-10 retrieved chunks for a question and answers it in its own words, or
says NOT IN TEXT. The answer is then checked against the answer key with exact rules (the number, the formula term,
the step). It asks: did this parser give an assistant what it needs to answer correctly?

Backends give the same model the same prompt and nothing else:
    api   Anthropic Messages API (set ANTHROPIC_API_KEY); the way to reproduce published results
    cli   a local Claude Code install in print mode, with tools, settings, MCP servers and Claude Code's own system
          prompt removed (--tools "" --setting-sources "" --strict-mcp-config --system-prompt)
Every question, prompt and answer is saved.

`full --run N` (N from 2) asks the reference transcript and every provider again and saves the answers in
results/reader/run-N/, leaving the first run in results/reader/ as it is. The reader's answers vary a little from one
run to the next, so repeat runs show how far each count moves. charts.py reads every run it finds.

The trial runs the faithful transcript, three corrupted versions of it (answer deleted; table values rotated one place
within each row; the note, formula term or step removed), then every provider, on the trial set: the questions
whose retrieval outcomes disagree most across providers, up to five per layout family."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import subprocess
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DATA, RESULTS = ROOT / 'data', ROOT / 'results'
OUT = {'trial': RESULTS / 'reader-trial-haiku', 'full': RESULTS / 'reader'}
MODEL = 'claude-haiku-5-5'
PROVIDERS = sorted(p.parent.name for p in (RESULTS / 'runs').glob('*/retrieval.json'))  # every provider with a run
SYSTEM = ('You answer customer questions about technical handbooks using only the document excerpts provided. '
          'Read tables carefully: a value belongs to the row and column it is printed under. '
          'Do not infer, calculate or reconstruct a value, symbol or step that the excerpts do not show. '
          'End your reply with one line in the form "ANSWER: <answer>", where the answer is only a number with its '
          'unit, a formula term (subscripts written with an underscore, as in T_h), or the step, exactly as the '
          'excerpts give it. If the excerpts do not let you answer '
          'with confidence, end with "ANSWER: NOT IN TEXT".')
SUB = str.maketrans('₀₁₂₃₄₅₆₇₈₉ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥ', '0123456789aeoxhklmnpstiruv')


def prompt(question, chunks):
    excerpts = '\n\n'.join(f'<excerpt {i}>\n{c}\n</excerpt {i}>' for i, c in enumerate(chunks, 1))
    return f'{excerpts}\n\nQuestion: {question}'


def ask_cli(system, user):
    r = subprocess.run(['claude', '-p', '--model', MODEL, '--tools', '', '--setting-sources', '', '--strict-mcp-config',
                        '--exclude-dynamic-system-prompt-sections', '--system-prompt', system, '--output-format', 'json'],
                       input=user, capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout)
    if d.get('is_error'):
        raise RuntimeError(d.get('result'))
    return d['result'], d.get('modelUsage', {})


def ask_api(system, user):
    import anthropic
    client = anthropic.Anthropic()
    m = client.messages.create(model=MODEL, max_tokens=1024, system=system,
                               messages=[{'role': 'user', 'content': user}])
    return ''.join(b.text for b in m.content if b.type == 'text'), m.usage.model_dump()


# ---------------------------------------------------------------- checking an answer against the key

def numbers(text):
    out = []
    for n in re.findall(r'(?<![\w.])-?\d+(?:\.\d+)?', text.replace('−', '-').replace(',', '')):
        try:
            out.append(Decimal(n))
        except InvalidOperation:
            pass
    return out


def symbolic(text):
    """Formula text to a bare token string: A_{s} / Aₛ / A_s -> A_s; \\sqrt{x} / √x -> sqrtx."""
    t = unicodedata.normalize('NFC', text).replace('−', '-').replace('√', 'sqrt')
    t = re.sub(r'([A-Za-z])([₀-₉ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥ]+)', lambda m: m[1] + '_' + m[2].translate(SUB), t)
    t = re.sub(r'\\(?:mathrm|text|mathit)\s*\{([^{}]*)\}', r'\1', t)
    t = re.sub(r'(?<![A-Za-z_])([A-Za-z])(\d)(?![\w.])', r'\1_\2', t)  # E2 written inline for E_2
    t = t.replace('\\sqrt', 'sqrt').replace('$', '').replace('\\', '')
    t = re.sub(r'_\s*\{\s*([^{}]*?)\s*\}', lambda m: '_' + m[1].replace(' ', ''), t)
    t = re.sub(r'sqrt\s*[{(]?\s*', 'sqrt', t)  # sqrt{T_s} / sqrt(T_s) / sqrt T_s -> sqrtT_s
    return re.sub(r'[{}()]', ' ', t)  # keep word gaps, so "W_t (Btu/hr)" stays two tokens


def words(text):
    return [w for w in re.findall(r'[a-z0-9]+', text.lower()) if len(w) > 2]


def final_answer(reply):
    """Only the text after the last ANSWER: is checked; a reply without one is checked whole."""
    parts = re.split(r'ANSWER:', reply)
    return parts[-1].strip().strip('*').strip()


def check(claim, answer):
    a = final_answer(answer)
    if not a or 'NOT IN TEXT' in a.upper():
        return 'not_answered'
    if claim['kind'] == 'table':
        # The first number that isn't just repeating the question (a row label such as 1/4-28) must be the answer.
        asked = set(numbers(claim['question']))
        got = [n for n in numbers(a) if n not in asked]
        return 'correct' if got and got[0] == Decimal(claim['value']) else 'wrong'
    if claim['kind'] == 'formula':
        # The first subscripted terms in the reply must be the expected ones, in order.
        term = r'(?:sqrt)?[A-Za-z]+_[A-Za-z0-9]+(?![A-Za-z0-9])'
        want = re.findall(term, symbolic(claim['value']))
        got = re.findall(term, symbolic(a))
        return 'correct' if want and got[:len(want)] == want else 'wrong'
    target = set(words(claim['value']))
    others = [set(words(s)) for s in [claim['before'], *claim.get('other_actions', [])]]
    got = set(words(a))
    hit = len(target & got) / max(len(target), 1)
    return 'correct' if hit >= 0.75 and all(len(o & got) / max(len(o), 1) < hit for o in others if o) else 'wrong'


# ---------------------------------------------------------------- corruptions of the faithful transcript

def symbol_pattern(sym):
    base, _, sub = sym.partition('_')
    if not sub:
        return re.escape(base)
    return re.escape(base) + r'_\{?\s*' + r'\s*'.join(map(re.escape, sub)) + r'\s*\}?'


def corrupt(kind, claim, text):
    if kind == 'answer deleted':
        if claim['kind'] == 'formula':
            for s in re.findall(r'[A-Za-z]+_[A-Za-z0-9]+', claim['value']):
                text = re.sub(symbol_pattern(s), '', text)
            return text
        if claim['kind'] == 'order':
            return text.replace(claim['value'], '')
        for v in {claim['value'], claim.get('base_value', '')} - {''}:
            text = re.sub(r'(?<![\w.])' + re.escape(v) + r'(?!\w|\.\d)', '', text)
        return text
    if kind == 'values rotated':  # "label | a | b | c" -> "label | c | a | b": no blank cell gives it away
        def rotate(line):  # data rows only (their value cells are numbers); the heading row stays where it is
            cells = line.split(' | ')
            numeric = sum(bool(re.fullmatch(r'\s*-?[\d.]+\S{0,2}\s*', c)) for c in cells[1:])
            return ' | '.join(cells[:1] + cells[-1:] + cells[1:-1]) if len(cells) > 2 and numeric >= len(cells[1:]) - 1 else line
        return '\n'.join(rotate(l) for l in text.splitlines())
    if kind == 'part removed':
        if claim['kind'] == 'table':  # the answer's note line
            return '\n'.join(l for l in text.splitlines() if not l.strip().startswith(claim['marker']))
        if claim['kind'] == 'formula':
            for s in re.findall(r'[A-Za-z]+_[A-Za-z0-9]+', claim['value']):
                text = re.sub(symbol_pattern(s), 'Z_{q}', text)
            return text
        return text.replace(claim['value'], '')
    return text


# ---------------------------------------------------------------- the trial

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
    return sorted(i for fam in by_family.values() for _, i in sorted(fam)[:5])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['trial', 'full'])
    ap.add_argument('--backend', choices=['cli', 'api'], default='cli')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--limit', type=int)
    ap.add_argument('--run', type=int, default=1, help='repeat run number, from 2; saved in results/reader/run-N/')
    args = ap.parse_args()
    if args.run != 1 and (args.mode != 'full' or args.run < 2):
        raise SystemExit('--run takes a number from 2 and only applies to full')
    ask = ask_cli if args.backend == 'cli' else ask_api
    claims = {c['id']: c for c in json.loads((DATA / 'questions.json').read_text())}
    out = OUT[args.mode] if args.run == 1 else OUT['full'] / f'run-{args.run}'
    chosen = (trial_set(claims.values()) if args.mode == 'trial' else sorted(claims))[:args.limit]
    def cases(folder, stem):  # the base set's retrieval, then each later set's (retrieval.py --set)
        files = [folder / f'{stem}.json', *sorted(folder.glob(f'{stem}-*.json'))]
        return {c['id']: c for f in files for c in json.loads(f.read_text())['cases']}
    retrieved = {'reference': cases(RESULTS, 'reference-retrieval')}
    for p in PROVIDERS:
        retrieved[p] = cases(RESULTS / 'runs' / p, 'retrieval')
    jobs = []
    for source, corruption in [('reference', None), ('reference', 'answer deleted'), ('reference', 'values rotated'),
                               ('reference', 'part removed'), *((p, None) for p in PROVIDERS)]:
        for qid in chosen:
            c = claims[qid]
            if corruption and args.run > 1:
                continue  # the broken-copy controls are checked once, in the first run
            if corruption == 'values rotated' and c['kind'] != 'table':
                continue
            if corruption == 'part removed' and not (c['qualifier'] or c['kind'] in ('formula', 'order')):
                continue
            jobs.append((source, corruption, qid))
    (out / 'calls').mkdir(parents=True, exist_ok=True)

    def run(job):
        source, corruption, qid = job
        c = claims[qid]
        chunks = [r['text'] for r in retrieved[source][qid]['ranked']]
        if corruption:
            chunks = [corrupt(corruption, c, t) for t in chunks]
        user = prompt(c['question'], chunks)
        tag = f"{source}-{(corruption or 'as-is').replace(' ', '-')}-{qid}"
        path = out / 'calls' / f'{tag}.json'
        saved = json.loads(path.read_text()) if path.exists() else None
        if saved and saved['user'] == user and saved['system'] == SYSTEM:  # never pay twice for the same call
            answer = saved['answer']
        else:
            answer, usage = ask(SYSTEM, user)
            path.write_text(json.dumps({'model': MODEL, 'backend': args.backend, 'system': SYSTEM, 'user': user,
                                        'answer': answer, 'usage': usage}, indent=1, ensure_ascii=False))
        verdict = check(c, answer)
        print(f"{tag:72} {verdict:13} {answer[:60]!r}", flush=True)
        return {'source': source, 'corruption': corruption or '', 'id': qid, 'family': c['family'], 'value': c['value'],
                'answer': answer, 'verdict': verdict, 'retrieved': retrieved[source][qid]['retrieved']}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run, jobs))
    # a run cut short with --limit is saved beside the results, never over them
    name = f'{args.mode}.json' if args.limit is None else f'{args.mode}-first-{args.limit}.json'
    (out / name).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for k, v in sorted(Counter((r['source'], r['corruption'], r['verdict']) for r in rows).items()):
        print(k, v)
    # control: we built the documents, questions and pipeline, so a perfect parse must be answered in full.
    # A miss here is a fault in a question, the reference transcript or the pipeline, never an accepted ceiling.
    # The reader's own answers vary a little between runs, so it misses the odd question even on the transcript
    # (about 1 in 250 over four runs). The run fails when the transcript loses more than 1 question in 100.
    asked = sum(r['source'] == 'reference' and not r['corruption'] for r in rows)
    missed = [r['id'] for r in rows if r['source'] == 'reference' and not r['corruption'] and r['verdict'] != 'correct']
    if missed:
        print(f'the reference transcript missed {len(missed)} of {asked} questions: {missed}')
    if len(missed) > asked / 100:
        raise SystemExit('control failed: the reference transcript missed more than 1 question in 100')


if __name__ == '__main__':
    main()
