"""python retrieval.py [--provider NAME] [--pilot] [--set NAME] --model-cache DIR --out FILE
The retrieval check, reported apart from parser loss. Each provider's pages (or, with no --provider, the faithful
transcript) go through a plain chunker (see chunked()): each page on its own, tables split on whole rows with their
own caption and headings, prose in 500-token windows with a 64-token overlap. Nothing is carried between pages or
attached between blocks; that structure has to come from the parser. BM25 and BGE-small (fastembed 0.8.1, pinned
revision) rankings are fused (RRF) and the top 10 chunks are kept per question. One fixed boost, the same for every
provider: a chunk containing a 2-5 word phrase from the question gets +0.12 per word beyond the first. A question
passes when its evidence pages are among the top 10 and it grades `correct` from the retrieved chunks alone.

Each dataset set is searched as its own corpus (--set base, the default, or --set hard-1), so adding a set never
changes which chunks an earlier set's questions retrieve. A set's results go in retrieval-<set>.json beside the base
set's retrieval.json."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / 'data'
# Table numbers as the house styles print them: TABLE 7-3, Table 2, TABLE IV, Table A-1.
CAPTION = re.compile(r'\bTABLE\s+(?:[A-Z]-)?(?:\d+(?:-\d+)?|[IVX]+)\b')
sys.path[:0] = [str(HERE)]
from tables import CHUNK_TOKENS, MODEL_REVISION, OVERLAP, TOP_K, Chunk, Table, hybrid_rank, load_model, windows
from controls import with_actions
from scoring import grade, join_split_captions, normalize, norm, note_marker, plain, prepare_table  # noqa: F401


def reference(dataset):
    return {(p['document'], p['page']): p['blocks'] for p in json.loads((dataset / 'reference-pages.json').read_text())}


def tokens(tokenizer, text):
    return len(tokenizer.encode(text, add_special_tokens=False).ids)


def table_block(table):
    return {'type': 'table', 'caption': table.caption, 'headers': [list(h) for h in table.headers],
            'rows': [list(row) for row in table.rows]}


def section_label(page):
    if not page.passages:
        return ''
    for line in page.passages[0].splitlines():
        candidate = re.sub(r'^#+\s*|</?b>|</?strong>', '', line.strip())
        if 3 <= len(candidate) <= 95 and candidate.strip(' *'):
            return candidate.strip(' *')
    return ''


@dataclass
class EvidenceChunk(Chunk):
    links: tuple = ()


def normal_tables(page):
    for table in join_split_captions(page.tables, side_blocks=False):  # a caption split off its grid, but no linking of side blocks
        label = ' '.join([table.caption, *(part for path in table.headers for part in path),
                          *(table.rows[0] if table.rows else ())])
        ids = set(CAPTION.findall(label.upper()))
        if len(ids) == 1:
            tag, = ids
            yield prepare_table(table, {'table_id': tag, 'table_title': tag})
        else:
            yield table


def chunked(pages, cases, tokenizer):
    """A plain, standard chunker: each page on its own, nothing carried between pages or between blocks.
    Tables are split on whole rows, every piece repeating that table's own caption and headings as the parser
    returned them; the page's prose is cut into windows. No headings are borrowed from another page, no notes are
    attached to tables, no captions are rewritten: any such structure has to come from the parser."""
    titles = {case['id']: case['title'] for case in cases}
    for (doc, number), raw in sorted(pages.items()):
        if raw is None:
            continue
        data = normalize(raw)
        label = section_label(data)
        title = ' | '.join(filter(None, [titles[doc], label]))
        budget = CHUNK_TOKENS - tokens(tokenizer, title) - 4

        def item(text, table=None):
            return EvidenceChunk(doc, number, text, table, title)

        for table in normal_tables(data):
            group = []
            for row in table.rows:
                candidate = Table(table.caption, table.headers, (*group, row))
                if group and tokens(tokenizer, candidate.text()) > budget:
                    part = Table(table.caption, table.headers, tuple(group))
                    yield item(part.text(), part)
                    group = []
                single = Table(table.caption, table.headers, (row,))
                if tokens(tokenizer, single.text()) > budget:
                    for piece in windows(single.text(), tokenizer, budget):  # an oversized row stays searchable as text
                        yield item(piece)
                else:
                    group.append(row)
            if group or table.headers:
                part = Table(table.caption, table.headers, tuple(group))
                yield item(part.text(), part)
        prose = '\n\n'.join(data.passages)
        if norm(prose) and norm(prose) != norm(label):
            if tokens(tokenizer, prose) <= budget:
                yield item(prose)
            else:
                for piece in windows(prose, tokenizer, budget):
                    yield item(piece)


class LengthBatchedEmbedding:
    """Reduce ONNX padding while preserving the original chunk and query order."""

    def __init__(self, model, tokenizer):
        self.model, self.tokenizer = model, tokenizer

    def vectors(self, method, texts):
        texts = list(texts)
        order = sorted(range(len(texts)), key=lambda index: tokens(self.tokenizer, texts[index]))
        result = [None] * len(order)
        for index, vector in zip(order, method((texts[index] for index in order), batch_size=32), strict=True):
            result[index] = vector
        return result

    def embed(self, texts):
        return self.vectors(self.model.embed, texts)

    def query_embed(self, texts):
        return self.vectors(self.model.query_embed, texts)


def relevance_weights(chunks):
    """A literal 2-5 word phrase from the question ranks a chunk up; nothing else is boosted."""
    corpus = [' ' + ' '.join(re.findall(r'[\w-]+', norm(chunk.searchable_text()))) + ' ' for chunk in chunks]
    stop = {'a', 'an', 'at', 'the', 'from', 'for', 'with', 'what', 'how', 'do', 'are', 'is', 'in', 'can', 'of', 'and',
            'me', 'my', 'to', 'i', 'does', 'which', 'when', 'if', 'per', 'give', 'given', 'listed'}

    def weight(question, indexes):
        terms = re.findall(r'[\w-]+', norm(question['question']))
        phrases = {size: {' ' + ' '.join(terms[i:i + size]) + ' ' for i in range(len(terms) - size + 1)
                          if sum(w not in stop for w in terms[i:i + size]) >= 2} for size in (2, 3, 4, 5)}
        weights = {}
        for index in indexes:
            longest = max((size for size, group in phrases.items() if any(t in corpus[index] for t in group)), default=0)
            weights[index] = 1.0 + max(longest - 1, 0) * .12
        return weights

    return weight


def retrieved_grade(claim, chunks, ranked):
    allowed = {claim['page'], claim.get('header_page', claim['page'])}
    # Restore provider output order for the chunks that made the cutoff.
    pages = defaultdict(list)
    links = defaultdict(list)
    for index in sorted(ranked):
        chunk = chunks[index]
        if chunk.document == claim['document'] and chunk.page in allowed:
            pages[chunk.page].append(table_block(chunk.table) if chunk.table else {'type': 'text', 'text': chunk.text})
            for linked_page, block in chunk.links:
                if linked_page in allowed and block not in links[linked_page]:
                    links[linked_page].append(block)

    def at(page):
        if page not in pages and page not in links:
            return None
        data = normalize(pages[page])
        for block in links[page]:
            saved = normalize([block])
            for table in saved.tables:
                if not any(t.caption == table.caption and t.headers == table.headers
                           and all(row in t.rows for row in table.rows) for t in data.tables):
                    data.tables.append(table)
            data.passages.extend(text for text in saved.passages if text not in data.passages)
        # Chunks cut from one table come back as several grids with the same caption and headers: rejoin them.
        merged = {}
        for t in data.tables:
            key = (t.caption, t.headers)
            if key in merged:
                merged[key] = Table(t.caption, t.headers, merged[key].rows + tuple(r for r in t.rows if r not in merged[key].rows))
            else:
                merged[key] = t
        data.tables = list(merged.values())
        return data

    target = at(claim['page'])
    header = at(claim.get('header_page', claim['page']))
    if target is None:
        return 'evidence_page_not_retrieved'
    return grade(claim, target, header)[0]


def overview(items):
    families = defaultdict(Counter)
    for item in items:
        families[item['family']]['questions'] += 1
        for key in ('fixed_page', 'retrieved'):
            if item[key] == 'correct':
                families[item['family']][key + '_correct'] += 1
    return dict(families)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', help='a provider under results/runs; default: the faithful transcript')
    parser.add_argument('--pilot', action='store_true', help='only the pilot documents')
    parser.add_argument('--set', default='base', help="the dataset set to search: base (default) or a set named in the manifest")
    parser.add_argument('--model-cache', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    manifest = [m for m in json.loads((DATA / 'manifest.json').read_text())
                if (m['pilot'] or not args.pilot) and m.get('set', 'base') == args.set]
    keep = {m['id'] for m in manifest}
    cases = [{'id': m['id'], 'title': m['title']} for m in manifest]
    claims = [c for c in with_actions(json.loads((DATA / 'questions.json').read_text())) if c['document'] in keep]
    if args.provider:
        pages = {}
        for path in sorted((ROOT / 'results' / 'runs' / args.provider).glob('*.pages.json')):
            doc = path.name.removesuffix('.pages.json')
            if doc in keep:
                pages.update({(doc, p['page']): p['text'] for p in json.loads(path.read_text())})
    else:
        pages = {k: v for k, v in reference(DATA).items() if k[0] in keep}
    fixed = {}
    for c in claims:
        page, header = pages.get((c['document'], c['page'])), pages.get((c['document'], c.get('header_page', c['page'])))
        fixed[c['id']] = grade(c, normalize(page) if page is not None else None, normalize(header) if header is not None else None)[0]
    if not args.provider and any(v != 'correct' for v in fixed.values()):
        raise ValueError('the faithful transcript must score correct on every fixed page')
    model, tokenizer = load_model(args.model_cache)
    chunks = list(chunked(pages, cases, tokenizer))
    max_tokens = max(tokens(tokenizer, chunk.searchable_text()) for chunk in chunks)
    if max_tokens > CHUNK_TOKENS:
        raise ValueError(f'A chunk exceeded the token budget: {max_tokens}')
    results = []
    for q, ranked in zip(claims, hybrid_rank(chunks, claims, LengthBatchedEmbedding(model, tokenizer),
                                             rank_adjust=relevance_weights(chunks)), strict=True):
        results.append({'id': q['id'], 'family': q['family'], 'fixed_page': fixed[q['id']],
                        'retrieved': retrieved_grade(q, chunks, ranked),
                        'ranked': [{'document': chunks[i].document, 'page': chunks[i].page, 'text': chunks[i].searchable_text()} for i in ranked]})
    summary = {'source': args.provider or 'faithful transcript', 'documents': len(cases), 'questions': len(claims),
               'chunks': len(chunks), 'max_chunk_tokens': max_tokens, 'top_k': TOP_K, 'prose_overlap': OVERLAP,
               'embedding_revision': MODEL_REVISION, 'fixed_page_outcomes': Counter(fixed.values()),
               'retrieved_outcomes': Counter(r['retrieved'] for r in results),
               'retrieval_loss_given_fixed_evidence': sum(r['fixed_page'] == 'correct' and r['retrieved'] != 'correct' for r in results),
               'by_layout': overview(results), 'cases': results}
    with args.out.open('x') as stream:
        json.dump(summary, stream, indent=1, ensure_ascii=False)
        stream.write('\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('cases', 'by_layout')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
