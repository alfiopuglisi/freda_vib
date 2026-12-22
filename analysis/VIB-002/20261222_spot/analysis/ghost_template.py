"""Ghost 1 as a shifted, blurred, scaled copy of the spot: fit on the background-subtracted mean frame
    g(y, x) = k * blur_sigma( spot(y - dy, x - dx) ) + plane
in a 21 x 17 px box around x_spot + 31. Spot = same mean frame within 8 px of the spot centre (rest set to 0),
sub-pixel shift by cubic spline. A readout copy gives an integer dx (31.00), dy = 0, sigma = 0; an optical ghost can
have any sub-pixel offset and a defocus blur.
usage: python ghost_template.py cube.fits [...] -> ghost_template.csv, ghost_template.png"""
import sys, os, numpy as np, pandas as pd
from astropy.io import fits
from scipy import ndimage as nd, optimize as op
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

def meanframe(p):
    with fits.open(p, memmap=False) as h:
        d = h[0].data
        good = d[:, 2:, :].reshape(len(d), -1).std(1) > 0
        m = d[good].astype(np.float32).mean(0)
    m[:2] = np.nan
    yc, xc = np.unravel_index(np.nanargmax(nd.uniform_filter(np.nan_to_num(m), 3)), m.shape)
    far = np.r_[max(2, yc-110):max(2, yc-40), min(256, yc+40):min(256, yc+110)]
    return m - np.nanmedian(m[far], 0)[None, :], yc, xc

rows, figs = [], []
for p in sys.argv[1:]:
    b, yc, xc = meanframe(p); nm = os.path.basename(p)[:-5]
    Y, X = np.mgrid[:256, :320]
    w = np.hypot(Y - yc, X - xc) <= 8
    S = np.where(w, np.nan_to_num(b), 0.0)
    ys_, xs_ = slice(yc - 10, yc + 11), slice(xc + 31 - 8, xc + 31 + 9)
    G = b[ys_, xs_].astype(float); Yb, Xb = Y[ys_, xs_] - yc, X[ys_, xs_] - xc - 31
    def model(q):
        dx, dy, sig = q
        T = nd.shift(S, (dy, dx), order=3, mode='constant')
        if sig > 0.05: T = nd.gaussian_filter(T, sig)
        T = T[ys_, xs_]
        M = np.column_stack([T.ravel(), np.ones(T.size), Yb.ravel(), Xb.ravel()])
        c, *_ = np.linalg.lstsq(M, G.ravel(), rcond=None)
        return (M @ c).reshape(G.shape), c
    cost = lambda q: np.sum((G - model(q)[0])**2)
    best = None
    for dx0 in (30.5, 31.0, 31.5):
        for s0 in (0.3, 1.0):
            r = op.minimize(cost, [dx0, 0.0, s0], method='Nelder-Mead', options=dict(xatol=1e-3, fatol=1e-3, maxiter=600))
            if best is None or r.fun < best.fun: best = r
    dx, dy, sig = best.x; Mod, c = model(best.x)
    # integer-copy model for comparison
    Mi, ci = model([31.0, 0.0, 0.0]); rms_i = np.std(G - Mi); rms_b = np.std(G - Mod)
    # spot centroid (r = 4) for the sub-pixel phase
    v = np.where(np.hypot(Y - yc, X - xc) <= 4, np.nan_to_num(b), 0); F = v.sum()
    sx, sy = (v * X).sum() / F, (v * Y).sum() / F
    rows.append(dict(cube=nm, spot_x=sx, spot_y=sy, dx=dx, dy=dy, sigma_px=abs(sig), k_pct=100 * c[0],
                     rms_free=rms_b, rms_integer31=rms_i, k_int_pct=100 * ci[0]))
    figs.append((nm, G, Mod, G - Mod, Mi, dx, dy, sig))
T = pd.DataFrame(rows); pd.set_option('display.width', 220); print(T.round(3).to_string(index=False))
T.to_csv('ghost_template.csv', index=False)
fig, ax = plt.subplots(len(figs), 4, figsize=(12, 3.0 * len(figs)), squeeze=False)
for i, (nm, G, Mod, R, Mi, dx, dy, sig) in enumerate(figs):
    v = np.nanpercentile(np.abs(G - np.median(G)), 99.5)
    for a, im, t in zip(ax[i], (G, Mod, R, G - Mi),
                        ('data', f'fit: dx {dx:.2f} dy {dy:+.2f} sigma {abs(sig):.2f}', 'data - free fit', 'data - integer +31 copy')):
        a.imshow(im - (np.median(im) if t == 'data' or t.startswith('fit') else 0), origin='lower', cmap='RdBu_r', vmin=-v, vmax=v)
        a.set_title(f'{nm}: {t}', fontsize=8); a.set_xticks([]); a.set_yticks([])
fig.tight_layout(); fig.savefig('ghost_template.png', dpi=95)
