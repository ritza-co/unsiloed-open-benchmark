"""Provider adapters. Each module exposes NAME, SIGNAL, run(pdf_path, schema) -> raw dict and
flatten(raw) -> {path: (value, confidence)}. Add a provider by adding a module and listing it here."""
from . import extend, llama, reducto, unsiloed

PUBLISHED = {'unsiloed': unsiloed, 'reducto': reducto, 'llama': llama, 'extend': extend}
