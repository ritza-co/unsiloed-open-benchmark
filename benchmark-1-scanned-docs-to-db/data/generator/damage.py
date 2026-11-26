"""Realistic, readable scan damage. Each function takes a greyscale page (PIL, 192 dpi) and an rng, and returns
(image, transform) where transform maps an (x, y) point on the clean page to the damaged page, so value
boxes stay exact after skew or perspective."""
import io

import numpy as np
from PIL import Image, ImageFilter


def _jpeg(im, q):
    b = io.BytesIO()
    im.save(b, 'JPEG', quality=q)
    return Image.open(io.BytesIO(b.getvalue())).convert('L')


def _noise(im, rng, sigma):
    a = np.asarray(im, dtype=np.float32) + np.random.default_rng(rng.randrange(1 << 30)).normal(0, sigma, (im.height, im.width))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _rotate(im, deg, fill=255):
    """Rotate about the centre without changing size; returns image and point transform."""
    w, h = im.size
    out = im.rotate(deg, resample=Image.BICUBIC, fillcolor=fill)
    t = np.deg2rad(deg)
    cx, cy = w / 2, h / 2

    def f(x, y):  # PIL rotates counter-clockwise for positive degrees (y axis down)
        dx, dy = x - cx, y - cy
        return cx + dx * np.cos(t) + dy * np.sin(t), cy - dx * np.sin(t) + dy * np.cos(t)
    return out, f


def _homography(src, dst):
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    b = [c for p in dst for c in p]
    h = np.linalg.solve(np.array(A, float), np.array(b, float))
    return np.append(h, 1).reshape(3, 3)


def scan(im, rng):
    """Office flatbed/feeder scan: small skew, grey paper, light noise, mild blur, JPEG."""
    im, f = _rotate(im, rng.uniform(-1.2, 1.2))
    a = np.asarray(im, dtype=np.float32) * 0.93 + 8
    im = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    return _jpeg(_noise(im, rng, 6), 62), f


def phone(im, rng):
    """Phone photo of a page on a desk: perspective, uneven lighting and shadow, softness, JPEG."""
    w, h = im.size
    j = lambda s: rng.uniform(0.01, s)
    dst = [(w * j(0.05), h * j(0.04)), (w * (1 - j(0.04)), h * j(0.05)), (w * (1 - j(0.06)), h * (1 - j(0.03))), (w * j(0.03), h * (1 - j(0.05)))]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    H = _homography(src, dst)
    Hinv = np.linalg.inv(H)
    out = im.transform((w, h), Image.PERSPECTIVE, (Hinv / Hinv[2, 2]).flatten()[:8], Image.BICUBIC, fillcolor=70)
    yy, xx = np.mgrid[0:h, 0:w]
    light = 0.72 + 0.28 * (xx / w) * rng.uniform(0.7, 1) + 0.1 * np.sin(yy / h * 3.1)
    shadow = np.where(xx < w * rng.uniform(0.0, 0.25), 0.78, 1.0)
    a = np.asarray(out, dtype=np.float32) * light * shadow
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))

    def f(x, y):
        p = H @ np.array([x, y, 1.0])
        return p[0] / p[2], p[1] / p[2]
    return _jpeg(_noise(out, rng, 5), 55), f


def fax(im, rng):
    """Fax: ~125 dpi, binarised with speckle, slight skew."""
    w, h = im.size
    im, f = _rotate(im, rng.uniform(-0.8, 0.8))
    small = im.resize((int(w * 0.66), int(h * 0.66)), Image.LANCZOS)
    a = np.asarray(_noise(small, rng, 7), dtype=np.float32)
    b = Image.fromarray(((a > 150) * 255).astype(np.uint8)).resize((w, h), Image.NEAREST)
    return b, f


def lowres(im, rng):
    """Low-resolution scan saved small and enlarged again, with JPEG."""
    w, h = im.size
    s = rng.uniform(0.42, 0.5)
    im = im.resize((int(w * s), int(h * s)), Image.LANCZOS).resize((w, h), Image.BILINEAR)
    return _jpeg(_noise(im, rng, 4), 45), lambda x, y: (x, y)


def thermal(im, rng):
    """Faded thermal receipt photographed: low contrast, uneven fade, slight rotation, softness."""
    im, f = _rotate(im, rng.uniform(-2.5, 2.5))
    w, h = im.size
    yy = np.mgrid[0:h, 0:w][0]
    fade = 0.45 + 0.25 * np.sin(yy / h * rng.uniform(2, 5) + rng.uniform(0, 3))
    a = 255 - (255 - np.asarray(im, dtype=np.float32)) * fade
    out = Image.fromarray(np.clip(a * 0.95, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    return _jpeg(_noise(out, rng, 5), 60), f



def _motion(im, k):
    """Horizontal camera shake: average k shifted copies."""
    a = np.asarray(im, dtype=np.float32)
    out = sum(np.roll(a, s, axis=1) for s in range(-(k // 2), k - k // 2)) / k
    return Image.fromarray(out.astype(np.uint8))


def fax_hard(im, rng):
    """Poor fax line: ~90 dpi, harsher threshold, speckle and dropped scan lines."""
    w, h = im.size
    im, f = _rotate(im, rng.uniform(-1.2, 1.2))
    small = im.resize((int(w * 0.48), int(h * 0.48)), Image.LANCZOS)
    a = np.asarray(_noise(small, rng, 10), dtype=np.float32)
    b = (a > 160) * 255
    r = np.random.default_rng(rng.randrange(1 << 30))
    for y in r.choice(b.shape[0], size=b.shape[0] // 90, replace=False):  # thin white dropouts
        b[y, :] = 255
    b[r.random(b.shape) < 0.004] = 0  # pepper
    return Image.fromarray(b.astype(np.uint8)).resize((w, h), Image.NEAREST), f


def photo_blur(im, rng):
    """Hand-held phone photo: perspective, shadow, out of focus and a little shake."""
    out, f = phone(im, rng)
    out = out.filter(ImageFilter.GaussianBlur(1.6))
    return _jpeg(_motion(out, rng.choice([3, 4, 5])), 50), f


def copy3(im, rng):
    """Copy of a copy of a copy: thickened, grainy strokes, toner speckle, dark edges, skew."""
    im, f = _rotate(im, rng.uniform(-1.8, 1.8))
    w, h = im.size
    # each generation spreads the toner a little: blur, then a contrast boost that pulls the grey fringe into the
    # stroke (about half a pixel per side at 192 dpi; a full MinFilter(3) closed up small sans-serif digits entirely)
    thick = np.asarray(im.filter(ImageFilter.MinFilter(3)), dtype=np.float32)
    a = 0.5 * thick + 0.5 * np.asarray(im, dtype=np.float32)  # half the thickening of a full MinFilter(3)
    a = np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32)
    a = np.clip((a - 55) * 1.5, 0, 255)
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / (0.06 * min(w, h))
    a = a * np.clip(0.6 + 0.4 * edge, 0, 1)
    r = np.random.default_rng(rng.randrange(1 << 30))
    a[r.random(a.shape) < 0.0025] = 30
    return _jpeg(_noise(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), rng, 9), 50), f


def faded(im, rng):
    """Printer low on toner: pale text with vertical bands where it almost drops out."""
    im, f = _rotate(im, rng.uniform(-0.8, 0.8))
    w, h = im.size
    xx = np.mgrid[0:h, 0:w][1]
    band = 0.32 + 0.24 * np.sin(xx / w * rng.uniform(9, 16) + rng.uniform(0, 6)) ** 2
    a = 255 - (255 - np.asarray(im, dtype=np.float32)) * band
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    return _jpeg(_noise(out, rng, 6), 55), f


def thermal_hard(im, rng):
    """Old thermal receipt: much paler and creased, photographed slightly soft."""
    out, f = thermal(im, rng)
    a = 255 - (255 - np.asarray(out, dtype=np.float32)) * 0.62
    w, h = out.size
    yy = np.mgrid[0:h, 0:w][0]
    crease = 1 - 0.18 * np.exp(-((yy - h * rng.uniform(0.3, 0.7)) / 6) ** 2)
    out = Image.fromarray(np.clip(a * crease, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))
    return _jpeg(out, 50), f


KINDS = {'scan': scan, 'phone': phone, 'fax': fax, 'lowres': lowres, 'thermal': thermal, 'fax_hard': fax_hard,
         'photo_blur': photo_blur, 'copy3': copy3, 'faded': faded, 'thermal_hard': thermal_hard}


def box_after(f, box):
    xs, ys = zip(*(f(x, y) for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))))
    return [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]
