"""python words.py [doc ids...]
Every printed word's box on the damaged pages, for the "other words in the highlight" count. The damaged PDFs
are images with no text layer, so each document is rendered again from its seed with word capture on, and the
same damage transform is replayed onto the word boxes. As a check, the value boxes this produces must equal the
ones in Benchmark 1's ground truth exactly, or the document is rejected. Needs Benchmark 1's generator dependencies.
Writes data/words/<id>.json: {"pages": [[w, h], ...], "words": [[page, x0, y0, x1, y1, text], ...]}
with x and y as fractions of the damaged page, origin top left, pages from 1."""
import json
import random
import sys

from PIL import Image

from common import B1_DATA, DATA

args = sys.argv[1:]
src = B1_DATA
sys.path.insert(0, str(B1_DATA / 'generator'))
import damage  # noqa: E402  (Benchmark 1's generator)
import generate  # noqa: E402
import render  # noqa: E402


def main():
    manifest = json.load(open(src / 'manifest.json'))
    out_dir = DATA / 'words'
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = DATA / '_render'
    counter, bad = {}, []
    for m in manifest:  # manifest order is generation order, which fixes each type's index (handwriting cycle)
        idx = counter.setdefault(m['type'], 0)
        counter[m['type']] += 1
        if args and m['id'] not in args:
            continue
        out = out_dir / f"{m['id']}.json"
        if out.exists():
            continue
        tpl = m['template']
        stem, truth, boxes, npages, info = render.render(src / 'generator' / 'templates' / f'{tpl}.html.j2', m['seed'], tmp,
                                                         generate.hand_for(m['type'], idx, tpl, m['damage']), words=True)
        gt = json.load(open(src / 'ground_truth' / f"{m['id']}.json"))
        rng = random.Random(m['seed'])
        sizes, got_boxes, words = [], [], []
        for p in range(1, npages + 1):
            clean = Image.open(tmp / f'{stem}-p{p}.png').convert('L')
            dmg, f = damage.KINDS[m['damage']](clean, rng)
            W, H = dmg.size
            sizes.append([W, H])
            got_boxes += [{**b, 'box': damage.box_after(f, b['box'])} for b in boxes if b['page'] == p]
            for w in info['words']:
                if w['page'] == p:
                    x0, y0, x1, y1 = damage.box_after(f, w['box'])
                    words.append([p, round(x0 / W, 5), round(y0 / H, 5), round(x1 / W, 5), round(y1 / H, 5), w['text']])
        if got_boxes != gt['boxes']:
            diff = next((a, b) for a, b in zip(got_boxes, gt['boxes']) if a != b) if len(got_boxes) == len(gt['boxes']) else 'count'
            bad.append(m['id'])
            print(m['id'], 'MISMATCH with ground-truth boxes:', str(diff)[:200], flush=True)
            continue
        json.dump({'pages': sizes, 'words': words}, open(out, 'w'))
        print(f"{m['id']:24} pages {npages}  words {len(words):5}  value boxes match", flush=True)
    if bad:
        raise SystemExit(f'{len(bad)} documents did not reproduce: {bad}')


if __name__ == '__main__':
    main()
