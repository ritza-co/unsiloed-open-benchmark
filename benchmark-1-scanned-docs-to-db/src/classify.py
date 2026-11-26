"""Puts every wrong value in one error category with a severity weight, by rules only, so the audit is repeatable.

Every difference from the ground truth is an error. The category says how bad it is for a business that relies on
the data: a comma read as a full stop still identifies the same thing, while a wrong digit in an amount is a
plausible-looking wrong figure that nothing downstream will catch.
"""
import difflib
import re

# category -> (severity weight, one-line reason). Weights are a starting point and are published with the results.
CATEGORIES = {
    'formatting': (0.1, 'Every letter and digit is right; only punctuation or spacing differs'),
    'extra_text': (0.25, 'The whole right value, with nearby printed text (a count or a note) attached'),
    'same_glyph': (0.25, 'Characters that are drawn the same in many fonts (0/O, 1/I/l); a format check catches it'),
    'blank': (0.5, 'Left blank although the document has a value; the gap is visible in the database'),
    'confusable_id': (1.0, 'A different character in an identifier (S/5, Z/2, B/8...): it points to the wrong record'),
    'wrong_id': (1.0, 'An identifier with characters missing, added or replaced'),
    'wrong_text': (1.0, 'Text spelled differently (often "corrected" into a more common word)'),
    'wrong_value': (1.0, 'A different value altogether, such as text from another field or a guess'),
    'invented': (1.0, 'A value filled in where the document is blank'),
    'wrong_number': (1.5, 'A wrong digit in an amount, quantity or date: a valid-looking figure that flows into totals'),
}
SAME_GLYPH = {frozenset('0o'), frozenset('1i'), frozenset('1l'), frozenset('il')}
CONFUSABLE = {frozenset(p) for p in ('s5', 'z2', 'b8', 'g6', 'gc', 'c6', 'd0', 'q0', 'o8', 'e8', 's8', 'b3', '7t', '4a', 'u0', 'uv',
                                     'mn', 'rn', 'hn', 'cl', 'g9', 'c0', 'do', 'ou', 'ju')}


def alnum(s):
    return re.sub(r'[^0-9a-z]', '', str(s).lower())


def is_number(v):
    """A number field in the schema (amount, quantity, mileage). Digit-only strings such as an NPI or a claim number
    are identifiers, so the ground truth's own type decides."""
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_date(v):
    return bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(v)))


def blank(v):
    return v is None or str(v).strip().lower() in ('', 'none', 'null')


def id_like(s):
    """Codes and identifiers: no spaces, made of capitals, digits and separators, with a digit or short (a ticker)."""
    s = str(s).strip()
    return bool(re.fullmatch(r'[A-Z0-9][A-Z0-9\-./]*', s)) and (bool(re.search(r'\d', s)) or len(s) <= 6)


def classify(truth, value, page_text=''):
    """-> category key for a value already scored wrong."""
    if blank(truth):
        return 'invented'
    if blank(value):
        return 'blank'
    if is_number(truth) or is_date(truth):
        return 'wrong_number'  # same digits in another place (18.17 read as 181.7) is still a wrong amount
    t, v = alnum(truth), alnum(value)
    if t == v:
        return 'formatting'
    if t and t in v:
        return 'extra_text'
    if len(t) == len(v):
        pairs = {frozenset((a, b)) for a, b in zip(t, v) if a != b}
        if pairs and pairs <= SAME_GLYPH:
            return 'same_glyph'
        if pairs and pairs <= SAME_GLYPH | CONFUSABLE and id_like(truth):
            return 'confusable_id'
    ratio = difflib.SequenceMatcher(None, t, v).ratio()
    if id_like(truth):
        return 'wrong_id' if ratio >= 0.6 else 'wrong_value'
    return 'wrong_text' if ratio >= 0.75 else 'wrong_value'


def severity(category):
    return CATEGORIES[category][0]
