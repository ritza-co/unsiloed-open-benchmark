"""Table reading and chunk ranking shared by the scorer and the retrieval check: HTML and Markdown tables to header paths and rows, BM25 + BGE fusion."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import unicodedata

import numpy as np

def read_json(path):
    return json.loads(Path(path).read_text())

MODEL_NAME = 'BAAI/bge-small-en-v1.5'
MODEL_REPO = 'Qdrant/bge-small-en-v1.5-onnx-Q'
MODEL_REVISION = 'aa8f8b060edb00e03bfdd08813a2949946c8ba55'
CHUNK_TOKENS = 500
OVERLAP = 64
TOP_K = 10
TABLE_HTML = re.compile(r'<table\b[^>]*>.*?</table\s*>', re.I | re.S)
TABLE_SEPARATOR = re.compile(r'^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$')
LEXICAL = re.compile(r'[\w]+(?:[.-][\w]+)*')
CAPTION = re.compile(r'\b[A-Z]{3}-\d+\b', re.I)
QUANTITY = re.compile(r'([+−-]?(?:\d+(?:\.\d+)?|\.\d+))\s*(.*)')
BARE_NUMBER = re.compile(r'[-−+]?[\d,]*\.?\d+')
MATH_BLOCK =re.compile(r'\\\[(.*?)\\\]|\\\((.*?)\\\)|\$\$(.*?)\$\$', re.S)


def clean(text):
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
    text = re.sub(r'</(?:p|div|h[1-6]|li)>', '\n', text, flags=re.I)
    return unescape(re.sub(r'<[^>]*>', '', text))


def key(text):
    return ' '.join(unicodedata.normalize('NFKC', clean(text)).casefold().split())


@dataclass
class Table:
    caption: str
    headers: tuple
    rows: tuple

    def text(self):
        header = ' | '.join(' > '.join(path) for path in self.headers)
        return '\n'.join(filter(None, [self.caption, header, *(' | '.join(row) for row in self.rows)]))


@dataclass
class Chunk:
    document: str
    page: int
    text: str
    table: Table | None = None
    title: str = ''

    def searchable_text(self):
        return f'{self.title}\n{self.text}' if self.title else self.text


class HTMLTable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.caption = ''
        self.row = None
        self.cell = None
        self.caption_parts = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr':
            self.row = []
        elif tag in ('th', 'td') and self.row is not None:
            span = int(attrs.get('colspan', '1'))
            rowspan = int(attrs.get('rowspan', '1'))
            if not 1 <= span <= 100 or not 1 <= rowspan <= 100:
                raise ValueError('Unsupported table span')
            header = tag == 'th' and attrs.get('scope') not in ('row', 'rowgroup')
            self.cell = ([], header, span, rowspan)
        elif tag == 'caption':
            self.caption_parts = []
        elif tag == 'br' and self.cell is not None:
            self.cell[0].append(' ')

    def handle_endtag(self, tag):
        if tag in ('th', 'td') and self.cell is not None:
            text, header, span, rowspan = self.cell
            self.row.append((''.join(text).strip(), header, span, rowspan))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == 'caption' and self.caption_parts is not None:
            self.caption = ''.join(self.caption_parts).strip()
            self.caption_parts = None

    def handle_data(self, text):
        if self.cell is not None:
            self.cell[0].append(text)
        if self.caption_parts is not None:
            self.caption_parts.append(text)

    def result(self, context):
        # Expand spans into their physical columns. Keep parent labels for each leaf.
        grid = {}
        header_count = 0
        if not any(cell[1] for row in self.rows for cell in row):
            # A table that marks no heading cells at all: the rows above the first row holding a number are its
            # headings. A continuation that opens on a row of values keeps none, and inherits them as before.
            has_number = lambda row: any(BARE_NUMBER.fullmatch(text.replace(' ', '')) for text, *_ in row)
            leading = next((y for y, row in enumerate(self.rows[:5]) if has_number(row)), 0)
            for y in range(leading if leading < 5 else 0):
                self.rows[y] = [(text, True, span, height) for text, _, span, height in self.rows[y]]
        for y, row in enumerate(self.rows):
            # A heading row may start with an empty corner cell written as <td></td>.
            if y == header_count and row and any(cell[1] for cell in row) and all(cell[1] or not cell[0] for cell in row):
                header_count += 1
            x = 0
            for text, _, span, height in row:
                while (y, x) in grid:
                    x += 1
                for dy in range(height):
                    for dx in range(span):
                        if (y + dy, x + dx) in grid:
                            raise ValueError('Overlapping cells')
                        grid[y + dy, x + dx] = text
                x += span
        width = max((x + 1 for _, x in grid), default=0)
        headers = tuple(tuple(dict.fromkeys(grid[y,x] for y in range(header_count) if grid.get((y,x))))
                        for x in range(width)) if header_count else ()
        data = tuple(tuple(grid.get((y,x), '') for x in range(width)) for y in range(header_count,len(self.rows)))
        return Table(self.caption or context, headers, data)


def last_context(text):
    # The caption is the last paragraph before the table; a caption wrapped over several lines stays whole.
    paragraphs = [' '.join(line.strip(' #*') for line in block.splitlines() if line.strip())
                  for block in re.split(r'\n\s*\n', clean(text))]
    paragraphs = [p for p in paragraphs if p]
    return paragraphs[-1] if paragraphs else ''


def markdown_parts(text):
    lines = text.splitlines()
    prose = []
    i = 0
    while i < len(lines):
        if i + 1 < len(lines) and '|' in lines[i] and TABLE_SEPARATOR.match(lines[i + 1]):
            context = last_context('\n'.join(prose))
            if prose:
                yield '\n'.join(prose)
                prose = []
            cells = lambda line: tuple(cell.strip() for cell in line.strip().strip('|').split('|'))
            headers = tuple((cell,) for cell in cells(lines[i]))
            i += 2
            rows = []
            while i < len(lines) and '|' in lines[i] and len(cells(lines[i])) == len(headers):
                rows.append(cells(lines[i]))
                i += 1
            yield Table(context, headers, tuple(rows))
        else:
            prose.append(lines[i])
            i += 1
    if prose:
        yield '\n'.join(prose)


def blocks(text):
    previous = 0
    for match in TABLE_HTML.finditer(text):
        prefix = text[previous:match.start()]
        yield from markdown_parts(prefix)
        parser = HTMLTable()
        try:
            parser.feed(match[0])
            yield parser.result(last_context(prefix))
        except ValueError:
            # A damaged table stays discoverable as prose, with no invented associations.
            yield clean(match[0])
        previous = match.end()
    yield from markdown_parts(text[previous:])


def make_chunks(pages, tokenizer):
    for page in pages:
        title = page.get('title', '')
        budget = CHUNK_TOKENS - len(tokenizer.encode(title, add_special_tokens=False).ids)

        def chunk(text, table=None):
            return Chunk(page['document'], page['page'], text, table, title)

        for block in blocks(page['text']):
            if isinstance(block, Table):
                batch = []
                for row in block.rows:
                    candidate = Table(block.caption, block.headers, (*batch, row))
                    if len(tokenizer.encode(candidate.text()).ids) > budget:
                        if batch:
                            table = Table(block.caption, block.headers, tuple(batch))
                            yield chunk(table.text(), table)
                            batch = []
                        single = Table(block.caption, block.headers, (row,))
                        if len(tokenizer.encode(single.text()).ids) > budget:
                            for text in windows(single.text(), tokenizer, budget):
                                yield chunk(text)
                            continue
                    batch.append(row)
                if batch or block.headers and not block.rows:
                    table = Table(block.caption, block.headers, tuple(batch))
                    yield chunk(table.text(), table)
            else:
                for fragment in windows(clean(block), tokenizer, budget):
                    yield chunk(fragment)


def windows(text, tokenizer, budget):
    offsets = tokenizer.encode(text, add_special_tokens=False).offsets
    for start in range(0,len(offsets),budget-2-OVERLAP):
        end = min(start + budget-2, len(offsets))
        yield text[offsets[start][0]:offsets[end-1][1]]
        if end == len(offsets):
            break


def tokens(text):
    return LEXICAL.findall(key(text))


def hybrid_rank(chunks, questions, model, *, rank_adjust=None):
    terms = [Counter(tokens(chunk.searchable_text())) for chunk in chunks]
    lengths = [sum(counts.values()) for counts in terms]
    mean_length = sum(lengths)/len(lengths)
    postings = defaultdict(list)
    for index, counts in enumerate(terms):
        for word, count in counts.items():
            postings[word].append((index,count))
    dense = np.asarray(list(model.embed(chunk.searchable_text() for chunk in chunks)))
    query_vectors = list(model.query_embed([q['question'] for q in questions]))
    for q, query in zip(questions,query_vectors,strict=True):
        scores = defaultdict(float)
        for word in sorted(set(tokens(q['question']))):
            hits = postings[word]
            idf = math.log(1+(len(chunks)-len(hits)+.5)/(len(hits)+.5))
            for index, count in hits:
                normalizer = 1.2*(.25+.75*lengths[index]/mean_length)
                scores[index] += idf*count*2.2/(count+normalizer)
        lexical = sorted(scores,key=lambda i:(-scores[i],i))
        similarity = dense @ query
        semantic = sorted(range(len(chunks)),key=lambda i:(-similarity[i],i))
        fusion = defaultdict(float)
        for ordering in (lexical[:50],semantic[:50]):
            for rank,index in enumerate(ordering,1):
                fusion[index] += 1/(60+rank)
        if rank_adjust is not None:
            weights = rank_adjust(q, fusion.keys())
            for index, weight in weights.items():
                fusion[index] *= weight
        yield sorted(fusion,key=lambda i:(-fusion[i],i))[:TOP_K]


def table_id(table):
    match = CAPTION.search(table.caption)
    return match[0].upper() if match else None


def contains_cell(value, expected):
    def quantity(text):
        match = QUANTITY.fullmatch(unicodedata.normalize('NFKC', clean(text)).strip())
        if match is None:
            return None
        amount, unit = match.groups()
        unit = re.sub(r'\s+', '', unit).replace('⋅', '·').replace('*', '·')
        if unit.casefold() in ('day', 'days'):
            unit = 'days'
        return Decimal(amount.replace('−', '-')), unit

    wanted = quantity(expected)
    if wanted is not None:
        return quantity(value) == wanted
    return re.sub(r'\s+', '', key(value)) == re.sub(r'\s+', '', key(expected))


def matches_header(path, expected):
    actual = tuple(map(key, path))
    if actual == expected:
        return True
    # Some parsers flatten a grouped header into a single, explicitly labeled column.
    return len(actual) == 1 and re.sub(r'\s*[/›>]\s*', ' ', actual[0]) == ' '.join(expected)


def compact_math(text):
    text = unicodedata.normalize('NFKC', text).casefold().replace('−', '-')
    text = re.sub(r'\\(?:left|right|mathrm|text)\b', '', text)
    return re.sub(r'[\s_]', '', text)


def find_claim(claim, chunks):
    if claim.get('text_required') and not any(key(claim['text_required']) in key(c.text) for c in chunks):
        return []
    if claim['kind'] == 'pair':
        label, value = map(key, (claim['label'], claim['value']))
        variants = {f'{value} — {label}', f'{value} - {label}', f'{label} - {value}',
                    f'{label}: {value}', f'{value}: {label}', f'{label} ({value})', f'{value} ({label})'}
        return [c for c in chunks if any(key(line).strip(' .*|:') in variants for line in c.text.splitlines())
                or c.table and any({key(a), key(b)} == {label, value}
                                   for row in c.table.rows for a, b in zip(row, row[1:]))]
    if claim['kind'] == 'fraction':
        lhs, top, bottom = (re.escape(compact_math(claim[name])) for name in ('lhs','numerator','denominator'))
        # Accept a grouped infix fraction or LaTeX fraction. Slashes without grouping change precedence.
        pattern = re.compile(
            rf'{lhs}=\(\s*{top}\)/\({bottom}\)|{lhs}=\\[dt]?frac\{{\(?{top}\)?\}}\{{\(?{bottom}\)?\}}'
        )
        def expressions(text):
            yield from text.splitlines()
            for match in MATH_BLOCK.finditer(text):
                yield next(value for value in match.groups() if value is not None)

        return [c for c in chunks if any(pattern.fullmatch(compact_math(
            expr.replace('{avg}', 'avg').replace('{1}', '1').replace('{2}', '2')
        ).strip(' .$')) for expr in expressions(c.text))]
    tables = [chunk for chunk in chunks if chunk.table is not None]
    expected_path = tuple(map(key, claim['column']))
    expected_id = claim.get('table_id')
    for chunk in tables:
        table = chunk.table
        if expected_id and table_id(table) != expected_id:
            continue
        # A continuation inherits columns only from an explicitly linked table in the inspected view.
        heads = [chunk] if table.headers else [
            header for header in tables if expected_id and 'continu' in key(table.caption)
            and table_id(header.table) == expected_id and header.table.headers
        ]
        for head in heads:
            headers = head.table.headers
            if claim.get('unit') and not any(key(claim['unit']) in key(c.table.caption) for c in (head,chunk)):
                continue
            matching = [index for index,path in enumerate(headers) if matches_header(path, expected_path)]
            for row in table.rows:
                if len(row) != len(headers) or not all(any(contains_cell(cell,wanted) for cell in row) for wanted in claim['row']):
                    continue
                if any(contains_cell(row[index],claim['value']) for index in matching):
                    return [chunk] if head is chunk else [head,chunk]
    return []


def grade(question, chunks):
    candidates = [c for c in chunks if c.document == question['document']]
    evidence = [find_claim(claim,candidates) for claim in question['required']]
    return all(evidence), [[{'document':c.document,'page':c.page} for c in match] for match in evidence]


def load_model(cache):
    from fastembed import TextEmbedding
    from huggingface_hub import snapshot_download
    from tokenizers import Tokenizer
    directory = snapshot_download(MODEL_REPO, revision=MODEL_REVISION, cache_dir=cache,
                                  allow_patterns=['*.json','model_optimized.onnx'])
    model = TextEmbedding(MODEL_NAME, cache_dir=cache, specific_model_path=directory,
                          local_files_only=True, threads=2)
    return model, Tokenizer.from_file(str(Path(directory)/'tokenizer.json'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dataset', type=Path, required=True)
    cli.add_argument('--model-cache', type=Path, required=True)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--pages', type=Path, help='Omit to use the faithful source transcript')
    args = cli.parse_args()
    questions = read_json(args.dataset/'claims.json')
    cases = read_json(args.dataset/'cases.json')
    titles = {c['id']: f'{c["model"]} revision {c["revision"]} · {c["market"]}' for c in cases}
    if args.pages is None:
        pages = read_json(args.dataset/'reference-pages.json')
    else:
        pages = []
        if not args.pages.is_dir():
            cli.error('--pages must be a directory of normalized page files')
        for case in cases:
            path = args.pages/f'{case["id"]}.json'
            if path.exists():
                seen = set()
                for page in read_json(path):
                    number = page['page']
                    if type(number) is not int or number not in case['pages'] or number in seen:
                        raise ValueError(f'Invalid or duplicate page number in {path}: {number}')
                    seen.add(number)
                    pages.append({**page, 'document':case['id']})
    pages = [{**page, 'title':titles[page['document']]} for page in pages]
    model,tokenizer = load_model(args.model_cache)
    chunks = list(make_chunks(pages,tokenizer))
    rankings = hybrid_rank(chunks,questions,model) if chunks else ([] for _ in questions)
    out=[]
    for q, indices in zip(questions,rankings,strict=True):
        fixed = [c for c in chunks if c.document==q['document'] and c.page in q['evidence_pages']]
        retrieved = [chunks[index] for index in indices]
        fixed_ok, fixed_evidence = grade(q,fixed)
        retrieved_ok, evidence = grade(q,retrieved)
        out.append({'id':q['id'],'layout':q['layout'],'fixed':fixed_ok,'retrieved':retrieved_ok,
                    'fixed_support':fixed_evidence,'retrieved_support':evidence,
                    'top_chunks':[{'id':i,'document':chunks[i].document,'page':chunks[i].page}
                                  for i in indices]})
    summary = {view:sum(row[view] for row in out) for view in ('fixed','retrieved')}
    summary.update(questions=len(out), chunks=len(chunks), top_k=TOP_K, embedding_revision=MODEL_REVISION)
    args.output.write_text(json.dumps({'summary':summary,'items':out},ensure_ascii=False,indent=2)+'\n')
    print(summary)


if __name__ == '__main__':
    main()
