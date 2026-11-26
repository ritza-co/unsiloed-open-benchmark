"""Prepare controlled answer requests or score saved answers for the calibration pilot."""
import argparse
from pathlib import Path

from calibrate import PILOT, TOP_K, block_text, make_document, write_json
from evaluate import answer_matches, evaluate, read_json

PROMPT = (
    'Answer using only the supplied passages. Use the requested form and return a short answer '
    'without explanation. If the passages do not support an answer, return INSUFFICIENT. '
    'For numeric questions return a number in the requested unit without adding a unit label.'
)


def exact_evidence(cases):
    evidence = {}
    for case in cases:
        _, _, page_by_block = make_document(case)
        blocks = {block['id']: block for block in case['blocks']}
        for question in case['questions']:
            evidence[question['id']] = [
                {'document': case['id'], 'page': page_by_block[key],
                 'text': block_text(blocks[key], case.get('columns', []))}
                for key in question['evidence']
            ]
    return evidence


def load_provider_pages(cases, directory):
    if not directory.is_dir():
        raise ValueError(f'Provider page directory does not exist: {directory}')
    pages = []
    for case in cases:
        path = directory / f'{case["id"]}.json'
        if not path.exists():
            continue
        seen = set()
        for entry in read_json(path):
            number, text = entry['page'], entry['text']
            if type(number) is not int or not 1 <= number <= len(case['pages']) or number in seen or not isinstance(text, str):
                raise ValueError(f'Invalid or duplicate page in {path}: {number}')
            seen.add(number)
            if text.strip():
                pages.append({'document': case['id'], 'page': number, 'text': text.strip()})
    return pages


def fixed_requests(questions, pages, oracle=None):
    by_page = {(page['document'], page['page']): page for page in pages}
    requests = []
    for question in questions:
        if not question['evidence']:
            continue
        keys = [tuple(page) for page in question['evidence']]
        passages = ([by_page[key] for key in keys if key in by_page]
                    if oracle is None else oracle[question['id']])
        requests.append({'id': question['id'], 'question': question['question'],
                         'passages': passages, 'selected_pages': keys})
    return requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--reference', action='store_true', help='Use the source transcript as page text')
    source.add_argument('--oracle', action='store_true', help='Provide only the annotated source blocks')
    source.add_argument('--pages', type=Path, help='Use normalized pages from one parser')
    parser.add_argument('--fixed-pages', action='store_true', help='Use the same annotated page IDs for every parser')
    parser.add_argument('--answers', type=Path, help='JSON mapping question IDs to short answers')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.oracle and args.fixed_pages:
        parser.error('--oracle already selects the annotated blocks')
    cases = read_json(PILOT / 'cases.json')
    questions = read_json(PILOT / 'question-key.json')
    question_by_id = {question['id']: question for question in questions}
    if args.oracle:
        requests = fixed_requests(questions, [], exact_evidence(cases))
    else:
        pages = (read_json(PILOT / 'reference-pages.json') if args.reference
                 else load_provider_pages(cases, args.pages))
        if args.fixed_pages:
            requests = fixed_requests(questions, pages)
        else:
            requests = evaluate(questions, pages, None, top_k=TOP_K)
    output = {'system_prompt': PROMPT, 'requests': [
        {key: request[key] for key in ('id', 'question', 'passages')} for request in requests
    ]}
    output['audit'] = []
    for request in requests:
        expected = {tuple(page) for page in question_by_id[request['id']]['evidence']}
        returned = {(page['document'], page['page']) for page in request['passages']}
        output['audit'].append({
            'id': request['id'], 'selected_pages': request.get('selected_pages', sorted(returned)),
            'all_evidence_pages_present': expected.issubset(returned) if expected else None,
        })
    output['summary'] = {
        'questions': len(requests),
        'answerable_questions': sum(row['all_evidence_pages_present'] is not None for row in output['audit']),
        'required_page_sets_present': sum(row['all_evidence_pages_present'] is True for row in output['audit']),
    }
    if args.answers is not None:
        answers = read_json(args.answers)
        scores = []
        for request in requests:
            key = question_by_id[request['id']]
            answer = answers.get(key['id'])
            scores.append({'id': key['id'], 'answer': answer, 'answerable': bool(key['evidence']),
                           'correct': answer_matches(answer, key['accepted'])})
        output['scores'] = scores
        output['summary'].update(correct=sum(row['correct'] for row in scores),
                                 correct_abstentions=sum(row['correct'] for row in scores if not row['answerable']),
                                 abstention_questions=sum(not row['answerable'] for row in scores))
    write_json(args.output, output)
    print(output['summary'])


if __name__ == '__main__':
    main()
