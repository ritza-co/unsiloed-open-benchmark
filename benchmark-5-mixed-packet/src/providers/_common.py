"""Helpers shared by provider adapters."""
import re
import time

TIMEOUT = 60 * 60  # per-job ceiling, seconds


def poll(fetch, done, failed, every=5, limit=TIMEOUT):
    """Call fetch() until done(result) or failed(result); returns the last result."""
    t0 = time.time()
    while True:
        d = fetch()
        if failed(d):
            raise RuntimeError('provider reported a failed job')
        if done(d):
            return d
        if time.time() - t0 > limit:
            raise TimeoutError('job did not finish in time')
        time.sleep(every)


def walk(node, path, out, leaf):
    """Generic walker. leaf(node) returns (value, confidence) for a leaf node, a child node to descend
    into in its place, or None if node is not a leaf wrapper. Paths look like a.b[0].c."""
    r = leaf(node)
    if isinstance(r, tuple):
        out[path] = r
        return out
    if r is not None:
        return walk(r, path, out, leaf)
    if isinstance(node, dict):
        for k, v in node.items():
            walk(v, f'{path}.{k}' if path else k, out, leaf)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, f'{path}[{i}]', out, leaf)
    else:
        out[path] = (node, None)
    return out


def get_path(obj, path):
    for tok in re.findall(r'[^.\[\]]+|\[\d+\]', path):
        if tok.startswith('['):
            i = int(tok[1:-1])
            obj = obj[i] if isinstance(obj, list) and i < len(obj) else None
        else:
            obj = obj.get(tok) if isinstance(obj, dict) else None
        if obj is None:
            return None
    return obj
