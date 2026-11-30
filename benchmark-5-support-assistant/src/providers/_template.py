"""Template for a new provider. Copy it to providers/<name>.py and check it with
`python run.py <name> <one document id>` before a full run.

Benchmark 5 sends each document to the provider's parsing endpoint, then searches and answers from the text it
returns for each page. The provider chooses the endpoint and settings; cite the page that recommends them for
accuracy-critical work."""
NAME = 'Example'
SETTINGS_SOURCE = 'https://docs.example.com/parse'  # where the settings below are recommended
BASE = 'https://api.example.com'
KEY = 'EXAMPLE_API_KEY'                               # read from .env
CONFIG = {'mode': 'accurate'}                          # sent with every document, saved beside each response
NOTES = {'mode': 'The most accurate mode'}             # what each setting does, shown on the results page; nested
                                                       # settings use dotted names, such as 'tables.format'


def headers(token):
    return {'Authorization': f'Bearer {token}'}


def parse(call, pdf):
    """Submit one PDF and return the provider's final JSON response. `call(stage, method, url, **kwargs)` makes an
    authenticated request and saves nothing; `call.poll(url, done, failed)` polls until a terminal status."""
    raise NotImplementedError


def pages(raw):
    """Yield (page number from 1, text) for every block of returned content. Text may be Markdown, HTML or plain
    text; tables as HTML or Markdown. Several blocks on one page are joined in the order given."""
    raise NotImplementedError
