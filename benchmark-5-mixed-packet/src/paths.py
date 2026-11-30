"""Where Benchmark 5's inputs and outputs live, and which packets the benchmark runs."""
import pathlib

SRC = pathlib.Path(__file__).parent
BENCH = SRC.parent
DATA = BENCH / 'data'            # what goes in: packets, ground truth, taxonomy, manifest
RESULTS = BENCH / 'results'      # what comes out: raw responses, scores
RUNS = RESULTS / 'runs'
REPO = BENCH.parent

# The packets the benchmark runs: every packet in the dataset.
PACKETS = ['loan-01', 'loan-02', 'claim-01', 'claim-02']
# The pilot: one multi-page document cut out of a packet, sent to each provider to check the pipeline end to end
# before a full run. A 4-page emergency room record whose last page, the discharge instructions, looks like a
# document of its own.
PILOT = {'packet': 'claim-01', 'document': 7}
