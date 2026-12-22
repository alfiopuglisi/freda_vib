"""VIB-002 ghost 1 (+31 px): optical image or electronic copy? Noise-transfer test (rev. 2).

An electronic crosstalk copies the source pixel value, shot noise included, frame by frame.
An optical ghost is made of its own photons: its shot noise is independent of the source.

Per frame: per-column background = median of dark rows 200-255 (removes per-column/channel
offsets of each frame). Per pixel time series: common modes regressed out (spot flux,
centroid x/y and their quadratic terms). Estimator over the 5x5 spot core:
    k(dx) = sum_t s_xy(t) g_{x+dx,y}(t) / sum_t s_xy(t)^2
minus the same covariance measured between dark pixels at the same dx (generic correlated
read noise, which is not signal dependent). Electronic copy with coefficient c -> k = c.
Error: scatter of k over 'neutral' offsets dx in 40..120 (not multiples of 16).
Injection test: add a synthetic 2.8 % copy at +31 and recover it.

Usage: python -I noise_transfer.py <raw dir> [out.npz]
"""
import sys
import glob
import os
import numpy as np
from astropy.io import fits

RAW = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else "noise_transfer.npz"
Y0R, X0 = 116, 161          # spot peak pixel (centroid 160.87, 116.48)
R0 = 96                     # first row of the stripe
DX = list(range(25, 38)) + [15, 16, 17, -31, -32]
NEUTRAL = [d for d in range(40, 121) if d % 16 not in (0, 15, 1)]
CORE = [(a, b) for a in range(-2, 3) for b in range(-2, 3)]


def load(fn):
    with fits.open(fn, memmap=True, do_not_scale_image_data=True) as h:
        d = h[0].data
        bs, bz = h[0].header.get("BSCALE", 1), h[0].header.get("BZERO", 0)
        cube = np.asarray(d[:, R0:R0 + 40, :], dtype=np.float32) * bs + bz
        dark = np.asarray(d[:, 200:256, :], dtype=np.float32) * bs + bz
    b = np.median(dark, axis=1)[:, None, :]
    cube -= b; dark -= b
    # drop empty/bad frames (e.g. f47_avron_00 contains frames with no spot)
    f = cube[:, Y0R - R0 - 3:Y0R - R0 + 4, X0 - 3:X0 + 4].sum((1, 2))
    good = f > 0.5 * np.median(f)
    if (~good).any():
        print(f"  {os.path.basename(fn)}: dropped {(~good).sum()} bad frames", flush=True)
    return cube[good], dark[good]


def estimator(cube, dark, shifts):
    nf = cube.shape[0]
    y0 = Y0R - R0
    box = cube[:, y0 - 8:y0 + 9, X0 - 8:X0 + 9].astype(np.float64)
    F = box.sum((1, 2)); yy, xx = np.mgrid[-8:9, -8:9]
    cx = (box * xx).sum((1, 2)) / F; cy = (box * yy).sum((1, 2)) / F
    Q, _ = np.linalg.qr(np.c_[np.ones(nf), F, cx, cy, cx**2, cy**2, cx * cy])

    def res(t):
        t = t.astype(np.float64)
        return t - Q @ (Q.T @ t)

    S = {q: res(cube[:, y0 + q[0], X0 + q[1]]) for q in CORE}
    Sd = {q: res(dark[:, 20 + q[0], X0 + q[1]]) for q in CORE}
    den = sum((s * s).sum() for s in S.values())
    out = {}
    for dx in shifts:
        num = sum((S[q] * res(cube[:, y0 + q[0], (X0 + q[1] + dx) % 320])).sum() for q in CORE)
        numd = sum((Sd[q] * res(dark[:, 20 + q[0], (X0 + q[1] + dx) % 320])).sum() for q in CORE)
        out[dx] = (num - numd) / den
    # photon transfer on the core: excess variance vs mean
    m = cube[:, y0 - 2:y0 + 3, X0 - 2:X0 + 3].mean(0).ravel()
    v = np.array([S[q].var() for q in CORE]); vd = np.mean([Sd[q].var() for q in CORE])
    ptc = np.polyfit(m, v - vd, 1)[0]
    return out, ptc, F.mean()


files = sorted(glob.glob(os.path.join(RAW, "*.fits")))
rows = []
for i, fn in enumerate(files):
    cube, dark = load(fn)
    nf = cube.shape[0]
    k, ptc, flux = estimator(cube, dark, DX + NEUTRAL)
    err = np.std([k[d] for d in NEUTRAL])
    line = dict(file=os.path.basename(fn), nf=nf, ptc=ptc, err=err, **{f"k{d}": k[d] for d in DX})
    if nf >= 1000 and not any("inj31" in r for r in rows):   # injection test on the first long file
        inj = cube.copy(); inj[:, :, 31:] += 0.028 * cube[:, :, :-31]
        ki, _, _ = estimator(inj, dark, DX)
        line.update(inj31=ki[31], inj32=ki[32], inj30=ki[30])
        del inj
    rows.append(line)
    print(f"{line['file']:22s} nf={nf:5d} ptc={ptc:.3f}  k+31={k[31]:+.4f} k+32={k[32]:+.4f} "
          f"k+30={k[30]:+.4f} k+16={k[16]:+.4f}  err={err:.4f}"
          + (f"  [inj 0.028@+31 -> {line['inj31']:+.4f}]" if "inj31" in line else ""), flush=True)
    del cube, dark

# weighted mean over files with >= 1000 frames
sel = [r for r in rows if r["nf"] >= 1000]
for d in (30, 31, 32, 16):
    w = np.array([1 / r["err"]**2 for r in sel]); x = np.array([r[f"k{d}"] for r in sel])
    # files are independent; err per file from neutral offsets
    print(f"weighted mean k({d:+d}) = {np.sum(w * x) / w.sum():+.4f} +- {1 / np.sqrt(w.sum()):.4f}  (N={len(sel)})")
np.savez(OUT, rows=np.array(rows, dtype=object), DX=np.array(DX))
