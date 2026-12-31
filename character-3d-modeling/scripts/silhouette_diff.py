"""Lay a model render over its reference picture and measure how far the outlines are apart.

  python silhouette_diff.py REF.png MODEL.png OUT.png [--mm-per-px 0.11] [--align none|shift|scale]
                            [--ignore x0,y0,x1,y1 ...] [--bg-tol 30] [--rows 24]

Both pictures must show the same pose from the same camera. A picture with transparency uses its alpha;
otherwise the background colour is taken from the top corners. --align only moves (and scales) the model
picture as a whole: use it for a camera offset, never to hide a wrong shape. What it did is printed.
OUT.png: reference grey, model outline red where it sticks out, blue where it falls short, green within 1 px.
Needs numpy, pillow, scipy.
"""
import argparse
import numpy as np
from PIL import Image
from scipy import ndimage as nd


def mask(path, tol):
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        a = np.asarray(im.convert("RGBA"))[..., 3]
        if a.min() < 128:
            return clean(a > 127), im.convert("RGB")
    rgb = np.asarray(im.convert("RGB")).astype(float)
    k = max(4, min(rgb.shape[:2]) // 40)
    bg = np.median(np.concatenate([rgb[:k, :k].reshape(-1, 3), rgb[:k, -k:].reshape(-1, 3)]), 0)
    return clean(np.abs(rgb - bg).sum(2) > tol), im.convert("RGB")


def clean(m):
    m = nd.binary_fill_holes(nd.binary_closing(m, iterations=1) | m)
    lab, n = nd.label(m)
    if n == 0:
        raise SystemExit("no figure found: check the background or --bg-tol")
    size = nd.sum(m, lab, range(1, n + 1))
    return np.isin(lab, 1 + np.where(size > size.max() * .02)[0])   # specks go, separate parts stay


def edge(m):
    return m & ~nd.binary_erosion(m, border_value=1)                 # cuts at the picture border are not outline


def signed(ref, model):
    """distance of every model outline pixel to the reference outline, + = model sticks out"""
    e, r = edge(model), edge(ref)
    d = nd.distance_transform_edt(~r)
    y, x = np.where(e)
    return y, x, np.where(ref[y, x], -1, 1) * d[y, x] + 0.


def bbox(m):
    y, x = np.where(m)
    return x.min(), y.min(), x.max(), y.max()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ref"); p.add_argument("model"); p.add_argument("out")
    p.add_argument("--mm-per-px", type=float); p.add_argument("--align", choices=("none", "shift", "scale"), default="none")
    p.add_argument("--ignore", nargs="*", default=[]); p.add_argument("--bg-tol", type=float, default=30); p.add_argument("--rows", type=int, default=24)
    a = p.parse_args()
    R, rim = mask(a.ref, a.bg_tol); M, _ = mask(a.model, a.bg_tol)
    if R.shape != M.shape:
        raise SystemExit(f"sizes differ: {R.shape[::-1]} and {M.shape[::-1]}. Render the model at the size of the reference.")
    if a.align != "none":
        rb, mb = bbox(R), bbox(M); s = (rb[3] - rb[1]) / max(1, mb[3] - mb[1]) if a.align == "scale" else 1.
        best = None; cx, cy = (mb[0] + mb[2]) / 2, (mb[1] + mb[3]) / 2; ox, oy = (rb[0] + rb[2]) / 2 - cx, (rb[1] + rb[3]) / 2 - cy
        def move(dx, dy): return nd.affine_transform(M.astype(float), [1 / s, 1 / s], offset=[cy - (cy + dy) / s, cx - (cx + dx) / s], order=1) > .5
        for st in (8, 4, 2, 1):
            c = [(ox + i * st, oy + j * st) for i in (-1, 0, 1) for j in (-1, 0, 1)]
            best = min(c, key=lambda q: np.logical_xor(move(*q), R).sum()); ox, oy = best
        M = move(ox, oy); print(f"aligned the model picture: scale {s:.4f}, shift {ox:.0f}, {oy:.0f} px")
    keep = np.ones_like(R)
    for q in a.ignore:
        x0, y0, x1, y1 = map(int, q.split(",")); keep[y0:y1, x0:x1] = False
    y, x, d = signed(R, M); k = keep[y, x]; y, x, d = y[k], x[k], d[k]
    y2, x2, d2 = signed(M, R); k = keep[y2, x2]; back = np.abs(d2[k])  # parts of the reference that the model lacks
    u = a.mm_per_px or 1.; n = "mm" if a.mm_per_px else "px"; f = lambda v: f"{v * u:.2f}"
    for name, v in (("model -> reference", np.abs(d)), ("reference -> model", back)):
        print(f"{name}: median {f(np.median(v))}  p95 {f(np.percentile(v, 95))}  max {f(v.max())} {n}")
    print(f"ignored regions: {len(a.ignore)} (say so in the report)" if a.ignore else "nothing ignored")
    print(f"by height ({n}, + = model sticks out; the largest one on each side of the figure)")
    mid = (bbox(R)[0] + bbox(R)[2]) / 2; ys = np.linspace(y.min(), y.max() + 1, a.rows + 1)
    big = lambda v: f"{v[np.abs(v).argmax()] * u + 0.:+7.2f}" if len(v) else "      -"
    for t, b in zip(ys, ys[1:]):
        r = (y >= t) & (y < b); print(f"  y {t:5.0f}-{b:5.0f}  left {big(d[r & (x < mid)])}  right {big(d[r & (x >= mid)])}")
    print("largest places:"); left = np.ones(len(d), bool)
    for _ in range(6):
        if not left.any(): break
        i = np.where(left)[0][np.abs(d[left]).argmax()]; print(f"  x {x[i]} y {y[i]}  {d[i] * u:+.2f} {n}"); left &= np.hypot(x - x[i], y - y[i]) > max(R.shape) / 20
    im = np.asarray(rim.convert("L").convert("RGB")).astype(float) * .5 + 110; w = max(1, max(R.shape) // 700)
    for yy, xx, dd in zip(y, x, d):
        im[max(0, yy - w):yy + w + 1, max(0, xx - w):xx + w + 1] = (40, 170, 70) if abs(dd) <= 1 else (225, 40, 30) if dd > 0 else (40, 80, 230)
    Image.fromarray(im.clip(0, 255).astype(np.uint8)).save(a.out); print("wrote", a.out)


if __name__ == "__main__":
    main()
