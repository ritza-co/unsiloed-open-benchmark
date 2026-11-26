"""Retrieve evidence for fixed questions and score saved short answers."""
import argparse
import json
import re
import subprocess
import unicodedata
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
TOP_K = 2
TOKEN = re.compile(r'[^\W_]+', re.UNICODE)
NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)')
STOP_WORDS = set('a after an and are as at do does for from how i in is it of on or should the to what when with'.split())


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def terms(text):
    return set(TOKEN.findall(text.casefold())) - STOP_WORDS


def normalize(answer):
    return ' '.join(unicodedata.normalize('NFKC', answer).casefold().split())



def answer_matches(answer, accepted):
    if not isinstance(answer, str):
        return False
    answer = normalize(answer)
    for expected in map(normalize, accepted):
        if answer == expected:
            return True
        if NUMBER.fullmatch(answer) and NUMBER.fullmatch(expected) and Decimal(answer) == Decimal(expected):
            return True
    return False

def load_pages(documents, parsed_dir):
    pages = []
    for document in documents:
        doc_id = document['id']
        if parsed_dir is None:
            text = subprocess.check_output(
                ['pdftotext', '-layout', str(DATA / 'documents' / f'{doc_id}.pdf'), '-'],
                encoding='utf-8',
            )
            source = dict(enumerate(text.removesuffix('\f').split('\f'), 1))
            if len(source) != len(document['pages']):
                raise ValueError(f'Unexpected page count for {doc_id}')
        else:
            path = parsed_dir / f'{doc_id}.json'
            source = {}
            for entry in read_json(path) if path.exists() else []:
                number = entry['page']
                if type(number) is not int or not 1 <= number <= len(document['pages']) or number in source:
                    raise ValueError(f'Invalid or duplicate page number in {path}: {number}')
                source[number] = entry['text']
        for number, text in source.items():
            if text.strip():
                pages.append({'document': doc_id, 'page': number, 'text': text.strip()})
    return pages


def retrieve(question, pages, vocabulary, top_k):
    query = terms(question)
    matches = [(len(query & page_terms), page) for page, page_terms in zip(pages, vocabulary)]
    matches.sort(key=lambda match: (-match[0], match[1]['document'], match[1]['page']))
    return [page for count, page in matches[:top_k] if count]


def evaluate(questions, pages, answers, *, top_k=TOP_K):
    vocabulary = [terms(page['text']) for page in pages]
    results = []
    for question in questions:
        passages = retrieve(question['question'], pages, vocabulary, top_k)
        retrieved = {(passage['document'], passage['page']) for passage in passages}
        answer = answers.get(question['id']) if answers is not None else None
        result = {
            'id': question['id'],
            'question': question['question'],
            'passages': passages,
            'evidence_retrieved': retrieved.issuperset(tuple(page) for page in question['evidence']),
        }
        if answers is not None:
            result['answer'] = answer
            result['correct'] = answer_matches(answer, question['accepted'])
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--reference', action='store_true', help='Read the generated PDFs using pdftotext')
    source.add_argument('--parsed-dir', type=Path, help='Read saved parser pages by document ID')
    parser.add_argument('--answers', type=Path, help='Score a JSON object of question IDs to short answers')
    parser.add_argument('--output', required=True, type=Path, help='Write passages and per-question results here')
    args = parser.parse_args()
    questions = read_json(DATA / 'questions.json')
    pages = load_pages(read_json(DATA / 'corpus.json'), args.parsed_dir)
    answers = read_json(args.answers) if args.answers else None
    results = evaluate(questions, pages, answers)
    args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'All evidence retrieved: {sum(row["evidence_retrieved"] for row in results)}/{len(results)}')
    if answers is not None:
        print(f'Correct answers: {sum(row["correct"] for row in results)}/{len(results)}')


if __name__ == '__main__':
    main()
