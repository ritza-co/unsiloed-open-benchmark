"""Score explicit links in parsed pages. Never repair a link using the answer key."""
from dataclasses import dataclass, field
from decimal import Decimal
from difflib import SequenceMatcher
import html
from pathlib import Path
import re
import sys
import unicodedata
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tables import Table, blocks as split_tables

OUTCOMES = ('correct', 'value_missing', 'wrong_association', 'reading_order', 'formula_lost', 'unscoreable')
NUMBER = re.compile(r'(?<![\w.])[-−+]?(?:\d+\.\d+|\d+)(?!\w|\.\d)')
MARK = r'[†‡§¶¹²]'
MATH = re.compile(r'\$\$(.*?)\$\$|(?<!\$)\$([^$]+)\$(?!\$)|\\\[(.*?)\\\]|\\\((.*?)\\\)|(<math\b.*?</math>)', re.S | re.I)
TAG = re.compile(r'</?(?:p|div|h[1-6]|ol|ul|li|section|strong|em|span|b|i)\b[^>]*>', re.I)


def plain(value):
    value = re.sub(r'<br\s*/?>|</(?:p|div|h[1-6]|li)>', '\n', value, flags=re.I)
    value = html.unescape(TAG.sub('', value)).replace('−', '-')
    return re.sub(r'(?m)^(\s*(?:#+\s*)?)_([^\n]+)_\s*$', r'\1\2', value)


def norm(value):
    # º (ordinal sign) is a common misreading of the degree sign; NFKC would turn it into a letter o.
    return ' '.join(unicodedata.normalize('NFKC', plain(value).replace('º', '°')).casefold().split())


def words(haystack, needle):
    return bool(re.search(r'(?<![\w.])' + re.escape(norm(needle)) + r'(?!\w|\.\d)', norm(haystack)))


def unit_matches(source, unit):
    source = re.sub(r'-\s+', '-', plain(source))  # a unit broken across lines at a hyphen: "Btu/hr-\nft2-°F"
    # "Ib" is the usual misreading of "lb" (capital I for lower-case l).
    squeezed = re.sub(r'\s+', '', source)  # spaces inside a unit: "(in .- lb)"
    return (words(source, unit) or (unit == 'GBP' and '£' in source) or (unit == 'lb' and words(source, 'Ib'))
            or ('(' + re.sub(r'\s+', '', unit) + ')') in squeezed)


def distance(a, b):
    previous = list(range(len(b) + 1))
    for i, char in enumerate(a, 1):
        row = [i]
        for j, other in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (char != other)))
        previous = row
    return previous[-1]


def nearest(text, expected):
    if NUMBER.fullmatch(expected):
        candidates = NUMBER.findall(text)
    else:
        candidates = re.findall(r'[^\W_]+(?:[_-][^\W_]+)*', plain(text))
        size = len(expected.split())
        if size > 1:
            candidates = [' '.join(candidates[i:i + size]) for i in range(len(candidates) - size + 1)]
    return min(set(candidates), key=lambda x: (distance(norm(x), norm(expected)),
               -SequenceMatcher(None, norm(x), norm(expected)).ratio(), x), default='')


@dataclass
class Page:
    tables: list = field(default_factory=list)
    passages: list = field(default_factory=list)
    unsupported: list = field(default_factory=list)

    @property
    def text(self):
        return '\n\n'.join([*self.passages, *(t.text() for t in self.tables)])


def grid_from_json(block):
    if not isinstance(block.get('rows'), list):
        raise ValueError('Unsupported JSON table rows')
    columns = block.get('headers', [])
    rows = block['rows']
    if not all(isinstance(row, list) for row in [columns, *rows]):
        raise ValueError('Expected JSON cell arrays')
    paths = tuple(tuple(map(str, cell)) if isinstance(cell, list) else (str(cell),) for cell in columns)
    data = tuple(tuple(map(str, row)) for row in rows)
    return Table(str(block.get('caption', '')), paths, data)


def stacked_markdown_text(match):
    """Keep a pipe table with separate header rows when it has a consistent grid."""
    lines = match[0].splitlines()
    if len(lines) < 5 or not re.fullmatch(r'[|:\- \t]+', lines[1]) or '-' not in lines[1]:
        return match[0]
    rows = [[cell.strip() for cell in line.strip()[1:-1].split('|')] for line in lines]
    content = rows[:1] + rows[2:]
    width = len(content[-1])

    def first_number(row):
        return next((i for i, cell in enumerate(row) if NUMBER.fullmatch(cell)), len(row))

    body_at = next((i for i, row in enumerate(content) if first_number(row) < len(row)), 0)
    if body_at < 2 or any(len(row) != width for row in content[body_at:]):
        return match[0]
    labels = first_number(content[body_at])
    if not 1 <= labels <= 2 or any(
            first_number(row) != labels or not all(NUMBER.fullmatch(v) for v in row[labels:]) for row in content[body_at:]):
        return match[0]
    head = content[:body_at]
    if any(not width - labels < len(row) <= width for row in head):
        return match[0]
    paths = [[] for _ in range(width)]
    for row in head:
        offset = width - len(row)
        if not row[labels - offset]:
            return match[0]
        group = ''
        parent = None
        for i in range(labels, width):
            current = tuple(paths[i])
            if current != parent:
                group = ''
            parent = current
            group = row[i - offset] or group
            if not group:
                return match[0]
            paths[i].append(group)
    parent = ''
    body = []
    for row in content[body_at:]:
        if labels == 2:
            parent = row[0] or parent
            if not parent or not row[1]:
                return match[0]
            row[0] = parent
        body.append('<tr>' + ''.join(f'<td>{html.escape(cell)}</td>' for cell in row) + '</tr>')
    headers = ''.join(f'<th>{html.escape(" > ".join(path))}</th>' for path in paths)
    return '<table><thead><tr>' + headers + '</tr></thead><tbody>' + ''.join(body) + '</tbody></table>\n'


def normalize(raw):
    page = Page()

    def add(text):
        text = re.sub(r'<sup>\s*([12†‡§¶*+#])\s*</sup>',
                      lambda m: {'1': '¹', '2': '²'}.get(m[1], m[1]), text, flags=re.I)
        text = re.sub(r'(?m)(?:^[ \t]*\|[^\n]*\|[ \t]*(?:\n|$))+', stacked_markdown_text, text)
        if len(re.findall(r'<table\b', text, re.I)) != len(re.findall(r'</table\s*>', text, re.I)):
            page.unsupported.append('Incomplete HTML table')
        for part in split_tables(text):
            if isinstance(part, Table):
                page.tables.append(part)
            elif part.strip():
                page.passages.append(part)

    if isinstance(raw, str):
        add(raw)
        return page
    if not isinstance(raw, list):
        page.unsupported.append('Unknown page output')
        return page
    for block in raw:
        if not isinstance(block, dict):
            page.unsupported.append('Unknown block')
            continue
        kind = str(block.get('type', '')).lower()
        try:
            if kind == 'diagram':
                continue  # Supplemental figures are outside scored claims.
            if kind == 'table' and 'rows' in block:
                page.tables.append(grid_from_json(block))
            else:
                text = block.get('markdown') or block.get('html') or block.get('text') or block.get('content')
                if isinstance(text, str):
                    add(text)
                elif kind in ('figure', 'image'):
                    continue
                else:
                    page.unsupported.append(kind or 'Unknown block type')
        except (TypeError, ValueError, KeyError):
            page.unsupported.append(kind or 'Invalid block')
    return page


def clean_label(text):
    # Dotted leaders around a label ("1 grain .....", ". . . .", ".8-36...") are not part of it, and a label broken
    # across lines at a hyphen ("1/4-<br>28") is one label.
    text = re.sub(r'(?:\s*[.·…]){2,}', ' ', text)
    text = re.sub(r'(?:^|(?<=\s))[.·…_]+(?=\d|\s|$)|[\s_]+$', ' ', text)
    text = re.sub(r'-\s+', '-', text)
    return ' '.join(text.split())


def label_path(path):
    return tuple(clean_label(norm(x)) for part in path for x in re.split(r'\s+(?:>|/|›)\s+', part) if clean_label(norm(x)))


def same_column(path, expected, unit):
    unit_level = norm(unit)
    cleaned = tuple(re.sub(r'\s*\(' + re.escape(norm(unit)) + r'\)$|\s+' + re.escape(norm(unit)) + r'$', '', part)
                    for part in label_path(path) if part not in (unit_level, f'({unit_level})'))
    # A heading that wraps onto two lines may come back as two levels: same words, same order.
    return cleaned == label_path(expected) or (len(cleaned) != len(label_path(expected)) and ' '.join(cleaned) == ' '.join(label_path(expected)))


def matching_row(row, expected, labels=None):
    # Row labels are the cells under the row-heading span; an empty spacer cell among them is ignored.
    cells = [c for c in row[:labels] if c.strip()] if labels else row[:len(expected)]
    return label_path(cells[:len(expected)]) == label_path(expected)


def registered(table, claim):
    return words(table.caption, claim['table_id']) or words(table.caption, claim['table_title'])


def prepare_table(table, claim):
    headers = table.headers
    caption = plain(table.caption)
    rows = table.rows

    def is_caption(label):
        return words(label, claim['table_id']) or words(label, claim['table_title'])

    if headers and all(path and path[0] == headers[0][0] for path in headers):
        label = headers[0][0]
        if is_caption(label):
            caption = label
            headers = tuple(path[1:] for path in headers)
            if not any(headers):
                headers = ()
    if not headers and rows:
        label, *other_cells = rows[0]
        if other_cells and is_caption(label) and all(norm(cell) == norm(label) for cell in other_cells):
            caption = label
            rows = rows[1:]
    if headers and len(headers[0]) == 1 and rows:
        label, = headers[0]
        if is_caption(label) and all(len(row) == len(headers) and norm(row[0]) == norm(label) for row in rows):
            caption = label
            headers = headers[1:]
            rows = tuple(row[1:] for row in rows)
    # A banner row spanning every column (a caution or a units line) is not a column heading.
    while headers and len(headers) > 1 and all(len(h) > 1 for h in headers):
        level = next((k for k in range(min(len(h) for h in headers)) if len({h[k] for h in headers}) == 1), None)
        if level is None:
            break
        headers = tuple(h[:level] + h[level + 1:] for h in headers)
    return Table(caption, headers, rows)


def continuation_headers(anchor):
    # Ignore a column that has no data on any row, including a displaced row-label heading.
    return tuple(path for i, path in enumerate(anchor.headers)
                 if any(i < len(row) and row[i].strip() for row in anchor.rows))


def join_split_captions(tables, side_blocks=True):
    """A caption returned as its own table (with no headers and at most one row, such as a gamma line) belongs to
    the grid right after it, unless that grid names a different table. With side_blocks, a bare block beside a
    continued one also takes its caption (the scorer's page-level view; the plain chunker passes False)."""
    tables = list(tables)
    for i in range(len(tables) - 1):
        head, grid = tables[i], tables[i + 1]
        fragment = not head.rows and len(head.headers) == 1  # a lone line such as "γ = 1.30" read as a heading
        if head.caption and (not head.headers or fragment) and len(head.rows) <= 1 and not re.search(r'\btable\b', grid.caption, re.I):
            tables[i + 1] = Table(' '.join(filter(None, [head.caption, *(h for path in head.headers for h in path), *(c for r in head.rows for c in r), grid.caption])),
                                  grid.headers, grid.rows)
            tables[i] = Table(head.caption, (), ())
    # Continued rows printed as blocks side by side: a bare headerless block beside a continued one is the same table.
    for i in range(1, len(tables) if side_blocks else 0):
        if not tables[i].caption and not tables[i].headers and re.search(r'continu', tables[i - 1].caption, re.I):
            tables[i] = Table(tables[i - 1].caption, (), tables[i].rows)
    return [t for t in tables if t.rows or t.headers]


def table_cells(page, claim, header_page):
    tables = [prepare_table(raw, claim) for raw in join_split_captions(page.tables)]
    for i in range(1, len(tables)):  # a caption found inside the first block (a spanning heading row) also covers a bare block beside it
        if not tables[i].caption and not tables[i].headers and re.search(r'continu', tables[i - 1].caption, re.I):
            tables[i] = Table(tables[i - 1].caption, (), tables[i].rows)
    # A named table scopes the question even when a nearby grid has the same labels.
    named_tables = [table for table in tables if words(table.caption, claim['table_title']) or
                    (words(table.caption, claim['table_id']) and unit_matches(table.caption, claim['unit']))]
    others = [t for t in tables if not any(t is n for n in named_tables)]
    # Named tables first; if the name matched only a caption, the other grids on the page next.
    order = [(t, True) for t in named_tables] + [(t, False) for t in (others if named_tables else [])] if named_tables else [(t, True) for t in tables]
    found = False
    for table, first_pass in order:
        if not first_pass and found:
            break
        columns = table.headers
        continued = claim.get('header_page', claim['page']) != claim['page']
        anchor = table
        # A continued table may carry its "Continued" caption as a heading line above the grid instead of a caption.
        # Continued rows may also print as several blocks side by side, only the first carrying the caption.
        # Several headingless blocks under one "Continued" heading line are all part of the continued table.
        page_lines = [line for passage in page.passages for line in plain(passage).splitlines()]
        page_names = any(words(t.caption, 'continued') for t in page.tables) or any(
            words(line, 'continued') and (words(line, claim['table_id']) or words(line, claim['table_title'])) for line in page_lines) or (
            len(page.tables) == 1 and any(words(line, 'continued') or words(line, claim['table_title']) for line in page_lines))
        if not columns and continued and header_page and (registered(table, claim) or words(table.caption, 'continued') or page_names):
            raw = join_split_captions(header_page.tables)
            candidates = [prepare_table(candidate, claim) for candidate in raw if candidate.headers and candidate.rows]
            named = [candidate for candidate in candidates if registered(candidate, claim)]
            if len(named or candidates) == 1:
                anchor, = named or candidates
                columns = continuation_headers(anchor)
        context = header_page if anchor is not table else page
        caption_lines = [line for passage in context.passages for line in plain(passage).splitlines()
                         if (words(line, claim['table_id']) or words(line, claim['table_title']))
                         and unit_matches(line, claim['unit'])]
        caption = ' '.join(caption_lines) if len(context.tables) == 1 else ''
        caption += ' ' + anchor.caption
        seen = set()
        for i, path in enumerate(columns):
            if not same_column(path, claim['column'], claim['unit']):
                continue
            # Row-label columns come before the first data column (the first column with the full header depth).
            depth = max(len(p) for p in columns)
            span = next((k for k, p in enumerate(columns) if len(p) == depth and (depth > 1 or p != columns[0])), 0)
            for r, row in enumerate(table.rows):
                if len(row) == len(columns) and matching_row(row, claim['row'], span if span > len(claim['row']) else None):
                    units = ' '.join([table.caption, *path])
                    # Colspan expansion may repeat an identical cell on the same row.
                    identity = r, row[i], units
                    if identity not in seen:
                        seen.add(identity)
                        found = True
                        yield row[i], units, caption


def without_marks(text):
    text = re.sub(MARK, ' ', text)
    return re.sub(r'(?:<sup>\s*\d+\s*</sup>|\[\^\d+\])', '', text)


def identifies_value(text, expected):
    return words(without_marks(text), expected)


def numeric_cell_matches(cell, expected, unit):
    cleaned = norm(without_marks(cell))
    value = re.fullmatch(r'£?\s*([-+]?\d+(?:\.\d+)?)\s*(.*)', cleaned)
    return bool(value and Decimal(value[1]) == Decimal(expected) and value[2] in ('', norm(unit)))


def note_marker(cell):
    cell = plain(cell).strip()
    # A mark may also come back as a plain digit after a space ("35.2 1"); note_matches still requires a note
    # line that starts with that digit and carries the answer and condition.
    match = re.search(r'(?<=\d)\s*(?:([†‡§¶¹²*+#])|\[\^(\d+)\])$|(?<=\d)\s+([12])$', cell)
    if not match:
        return cell, ''
    return cell[:match.start()].strip(), norm(match[1] or match[2] or match[3])


def note_matches(page, claim, marker):
    if not marker:
        return False
    tag = re.escape(marker)
    if marker == '*':  # a single asterisk, not the start of a **bold** label
        tag = r'\*(?!\*)'
    if marker in '12':
        printed = {'1': '¹', '2': '²'}[marker]
        tag = rf'(?:{tag}(?=\D)|{printed}|\[\^{tag}\]:)'
    start = re.compile(r'^\s*' + tag + r'\s*[:.)]?\s*(.*)$')
    any_mark = r'(?:[†‡§¶¹²*]|[12]\s)'
    notes = set()
    passages = [re.sub(r'(?m)^[ \t]*\[\^([^\[\]]+)\][ \t]*$', r'\1', plain(p)).replace('\\*', '*') for p in page.passages]
    for index, text in enumerate(passages):
        # Notes run together on one line ("… is used. 2 Use 425 lb …") are split at the sentence end before the mark.
        text = re.sub(r'(?<=\.)[ \t]+(?=' + tag + r'\s)', '\n', text)
        lines = text.splitlines()
        for at, line in enumerate(lines):
            match = start.match(line)
            if not match:
                continue
            body = match[1].strip()
            follow = lines[at + 1:]
            if not body:  # the mark on its own line: the note is the next non-empty line, here or in the next passage
                follow = [l for l in follow if l.strip()] or ([l for l in passages[index + 1].splitlines() if l.strip()]
                                                             if index + 1 < len(passages) else [])
                body = follow.pop(0).strip() if follow and not start.match(follow[0]) else ''
            while follow and follow[0].strip() and not re.match(r'^\s*' + any_mark, follow[0]) and not body.endswith('.'):
                # A note wrapped over lines: rejoin, keeping a hyphen at the break ("firewall-⏎forward").
                body = body + ('' if body.endswith('-') else ' ') + follow.pop(0).strip()
            body = re.sub(r'(?<=[a-z])- (?=[a-z])', '-', body)
            if unit_matches(body, claim['unit']):
                notes.add(norm(body).rstrip('.'))
    return len(notes) == 1 and ordered(next(iter(notes)), [claim['value'], claim['qualifier']])


def ordered(text, pieces):
    remainder = norm(text)
    for piece in pieces:
        match = re.search(r'(?<![\w.])' + re.escape(norm(piece)) + r'(?!\w|\.\d)', remainder)
        if not match:
            return False
        remainder = remainder[match.end():]
    return True


class Formula:
    """Parse explicit fractions and roots, preserving operator order and subscripts."""

    def __init__(self, latex):
        source = unicodedata.normalize('NFC', latex.strip())
        # An equation number or condition tag printed beside a formula is not part of it: (1-20), (47), [isen, perf].
        source = re.sub(r'\\tag\*?\s*\{[^{}]*\}|\\eqno\b', '', source)
        source = source.replace('\\cdot', '-').replace('꜀', '_c')  # (3·21) for (3-21); a look-alike letter for subscript c
        source = re.sub(r'\\(?:qquad|quad)\b|\\[,;!]', ' ', source)
        source = re.sub(r'\\(?:text(?:bf|rm|it)?|mathrm|mathit|operatorname)\s*\{([^{}]*)\}', r'\1', source)
        source = re.sub(r'\\(?:qquad|quad|[,;!:~ ])|~', ' ', source)
        source = re.sub(r'(?:\s*(?:\(\s*[\d ]+(?:[-·.][\d ]+)?\)|\[[a-z,. ]+\]))+\s*$', '', source)
        source = re.sub(r'\\(?:left|right|displaystyle|mathrm|textstyle)\b', '', source)
        source = source.replace('−', '-').replace(r'\Delta', 'Δ').replace(r'\dfrac', r'\frac').replace(r'\tfrac', r'\frac')
        source = source.replace('△', 'Δ')
        source = re.sub(r'Δ\s+([A-Za-z])', r'Δ\1', source)
        source = re.sub(r'\s*_\s*(?:\{\s*([A-Za-z0-9][A-Za-z0-9 ]*?)\s*\}|([A-Za-z0-9]+))',
                        lambda m: '_' + (m[1] or m[2]).replace(' ', ''), source)  # spaced LaTeX: A _ { c u }
        source = re.sub('[₀-₉ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥ]+',
                        lambda m: '_' + unicodedata.normalize('NFKC', m[0]), source)
        self.tokens = re.findall(r'\\frac|\\sqrt|√|[A-Za-zΔ][A-Za-z0-9]*(?:_[A-Za-z0-9]+)?|[{}()/=-]|[^\s]', source)
        self.position = 0

    def peek(self):
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def take(self, expected=None):
        token = self.peek()
        if token is None or (expected and token != expected):
            raise ValueError('Incomplete expression')
        self.position += 1
        return token

    def atom(self):
        token = self.take()
        if token in '{(':
            result = self.expression()
            self.take('}' if token == '{' else ')')
            return result
        if token == r'\frac':
            return ('fraction', self.atom(), self.atom())
        if token in (r'\sqrt', '√'):
            return ('sqrt', self.atom())
        if re.fullmatch(r'[A-Za-zΔ][A-Za-z0-9]*(?:_[A-Za-z0-9]+)?', token):
            return token
        raise ValueError('Unsupported formula')

    def expression(self):
        term = self.atom()
        while self.peek() == '/':
            self.take()
            term = ('fraction', term, self.atom())
        while self.peek() == '-':
            self.take()
            term = ('-', term, self.expression_product())
        return term

    def expression_product(self):
        term = self.atom()
        while self.peek() == '/':
            self.take()
            term = ('fraction', term, self.atom())
        return term

    def parse(self):
        if '=' in self.tokens:
            self.position = self.tokens.index('=') + 1
        result = self.expression()
        if self.peek() is not None:
            raise ValueError('Unsupported formula suffix')
        return result


def mathml_latex(source):
    tree = ElementTree.fromstring(re.sub(r'&minus;', '−', source))

    def emit(node):
        tag = node.tag.rsplit('}', 1)[-1]
        if tag in ('mi', 'mn', 'mo'):
            return (node.text or '').strip()
        children = [emit(child) for child in node]
        if tag in ('math', 'mrow'):
            return ' '.join(children)
        if tag == 'mfrac' and len(children) == 2:
            return r'\frac{' + children[0] + '}{' + children[1] + '}'
        if tag == 'msqrt':
            return r'\sqrt{' + ' '.join(children) + '}'
        if tag == 'msub' and len(children) == 2:
            return children[0] + '_{' + children[1] + '}'
        raise ValueError(f'Unsupported MathML {tag}')
    return emit(tree)


def as_tuple(expr):
    return tuple(map(as_tuple, expr)) if isinstance(expr, list) else expr


def operands(expr):
    if isinstance(expr, str):
        return {expr}
    return set().union(*(operands(part) for part in expr[1:]))


def formula_sources(text):
    for match in MATH.finditer(text):
        source = next(group for group in match.groups() if group is not None)
        yield source
    # Lines outside math delimiters: always when the section has none, and LaTeX lines even when it has some.
    outside = MATH.sub(' ', text)
    for line in plain(outside).splitlines():
        if re.search(r'\\frac|\\sqrt', line) or (not MATH.search(text) and re.search(r'[=√/]|\S\s*[−-]\s*\S', line)):
            yield line


def sections(text, titles, *, inline=False, steps=False):
    # A label may come back with a hyphen for a space ("Nozzle-velocity").
    choices = '|'.join(re.escape(title).replace(r'\ ', r'[ \-]') for title in sorted(titles, key=len, reverse=True))
    prefix = r'^[ \t]*(?:#{1,6}[ \t]+)?(?:\*{1,2}|_{1,2})?(' + choices + ')'
    end = r'[ \t]*[:*_.]*[ \t]*$'  # a label line may end with a full stop: "Heat rate."
    if inline:
        end = r'(?:[ \t]*(?:\*\*)?:[ \t]*(?:\*\*)?[ \t]*|' + end + ')'
    if steps:  # a procedure heading may run straight into its first numbered step: "Cable inspection (1) Move ..."
        end = r'(?:[ \t]+(?=\(?\d+[).])|' + end + ')'
    pattern = re.compile(prefix + end, re.I | re.M)
    matches = list(pattern.finditer(text))
    return [(match[1], text[match.end():matches[i + 1].start()] if i + 1 < len(matches)
             else text[match.end():]) for i, match in enumerate(matches)]


def formula_matches(actual, expected, role):
    if not isinstance(actual, tuple) or actual[0] != 'fraction':
        return False
    _, numerator, denominator = actual
    if role == 'denominator':
        return denominator == expected[2] and (
            not isinstance(expected[1], tuple) or expected[1][0] != 'sqrt'
            or (isinstance(numerator, tuple) and numerator[0] == 'sqrt'))
    if role == 'subtrahend':
        return isinstance(numerator, tuple) and numerator[0] == '-' and numerator[2] == expected[1][2]
    # The numerator question asks for the numerator; a misread in the denominator is scored by its own question.
    return numerator == expected[1]


def formula_grade(page, claim):
    expression = as_tuple(claim['expression'])
    required = operands(expression)
    title, = claim['row']
    role, = claim['column']
    text = plain('\n\n'.join(page.passages))
    heading_sections = sections(text, claim['headings'], inline=True)
    by_heading = [(heading, source) for heading, section in heading_sections
                  for source in formula_sources(section)]
    same = lambda a, b: norm(a).replace('-', ' ') == norm(b).replace('-', ' ')
    own_sections = [section for heading, section in heading_sections if same(heading, title)]
    parsed = []
    unsupported = False
    for heading, source in by_heading:
        try:
            formula = mathml_latex(source) if source.lstrip().startswith('<math') else source
            parsed.append((heading, Formula(formula).parse()))
        except (ValueError, ElementTree.ParseError):
            if norm(heading) == norm(title):
                unsupported |= bool(re.search(r'<math|\\(?:begin|operatorname|overset|underbrace|stackrel)|\[formula\]', source, re.I))
    matches = {norm(heading).replace('-', ' ') for heading, actual in parsed if formula_matches(actual, expression, role)}
    if norm(title).replace('-', ' ') in matches:
        return 'correct'
    if matches:
        return 'wrong_association'
    for source in own_sections:
        tokens = set(Formula(source).tokens)
        # Compare operand spelling without underscores only when classifying a lost subscript.
        if {op.replace('_', '') for op in required} <= {token.replace('_', '') for token in tokens}:
            return 'formula_lost'
    if unsupported:
        return 'unscoreable'
    if required <= set(Formula(text).tokens):
        return 'wrong_association'
    return 'value_missing'


def step_text(text):
    return ' '.join(re.findall(r'[^\W_]+', plain(text).casefold()))


def step_in_order(section, before, target, intervening):
    before = ' ' + step_text(before) + ' '
    target = ' ' + step_text(target) + ' '
    section = ' ' + step_text(section) + ' '
    a = section.find(before)
    b = section.find(target, a + len(before) - 1)
    if a < 0 or b < 0:
        return False
    between = section[a + len(before) - 1:b + 1]
    return not any(words(between, step_text(other)) for other in intervening)


def grade(claim, page, header_page=None):
    if page is None:
        return 'unscoreable', '', 'No completed output'
    kind = claim['kind']
    if kind == 'legend':
        raise ValueError('Diagram questions are supplemental')
    value = claim['value']
    text = page.text
    if kind == 'formula':
        outcome = formula_grade(page, claim)
    elif kind == 'order':
        stage, = claim['row']
        # The question names one step and asks for the next: those two must follow each other under the procedure's
        # heading with no other step between. Earlier steps are not required.
        pieces = [stage, claim['before'], value]
        passages = '\n\n'.join(page.passages)
        own = [part for heading, part in sections(plain(passages), claim['headings'], steps=True) if norm(heading) == norm(stage)]
        actions = claim.get('other_actions', [claim['decoy']])
        correct = any(step_in_order(part, claim['before'], value, actions) for part in own)
        present = [words(step_text(text), step_text(piece)) for piece in pieces]
        if correct:
            outcome = 'correct'
        elif all(present):
            outcome = 'reading_order'
        else:
            outcome = 'wrong_association' if present[-1] else 'value_missing'
    else:
        cells = list(table_cells(page, claim, header_page))
        matching = []
        for cell, units, context in cells:
            unit_ok = unit_matches(' '.join([cell, units, context]), claim['unit'])
            if claim['qualifier']:
                base, marker = note_marker(cell)
                # The answer is the note's value; note_matches requires the note itself to state the unit.
                if numeric_cell_matches(base, claim['base_value'], claim['unit']) and note_matches(page, claim, marker):
                    matching.append(cell)
                elif unit_ok and ordered(cell, [value, claim['qualifier']]):
                    matching.append(cell)
            elif unit_ok and numeric_cell_matches(cell, value, claim['unit']):
                matching.append(cell)
        # An empty duplicate column is not a conflict; two different values under the same labels are.
        if len(cells) > 1 and matching and len({norm(cell) for cell, _, _ in cells if norm(cell)}) > 1:
            return 'unscoreable', '', 'Conflicting cells with the same row and column labels'
        if matching and len({norm(cell) for cell, _, _ in cells if norm(cell)}) == 1:
            outcome = 'correct'
        elif any(identifies_value(row, value) for row in text.splitlines()):
            outcome = 'wrong_association'
        else:
            outcome = 'value_missing'
    if outcome != 'correct' and page.unsupported:
        return 'unscoreable', '', ', '.join(page.unsupported)
    return outcome, nearest(text, value) if outcome == 'value_missing' else '', ''
