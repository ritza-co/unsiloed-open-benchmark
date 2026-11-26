"""One adapter per provider. Each exposes NAME, BOXES (how boxes are produced), schema_for(target),
run(pdf, schema) -> raw response, and flatten(raw) -> {path: (value, [box, ...])}, where a box is
(page, x0, y0, x1, y1) in page fractions, origin top left, pages from 1."""
