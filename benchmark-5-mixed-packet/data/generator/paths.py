"""Where things are. Benchmark 5 reuses Benchmark 1's record helpers, templates and damage, read-only."""
import pathlib

HERE = pathlib.Path(__file__).parent
DATA = HERE.parent
REPO = DATA.parent.parent
B1_GENERATOR = REPO / 'benchmark-1-scanned-docs-to-db' / 'data' / 'generator'
BUILD = HERE / '_build'
