"""Test of the 'copy at +31 columns' hypothesis: in a box around the ghost, fit
   b(y, x) = k * b(y, x - s) + plane(y, x)
with s an integer column shift (s = 31 by default, scanned 28..34), on the background-subtracted mean frame.
An electronic copy reproduces every feature of the spot, including its CDS saturation hole; an optical ghost does not.
usage: python ghost_copyfit.py cube.fits [...] -> ghost_copyfit.png"""
import sys, os, numpy as np
from astropy.io import fits
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

def meanbg(p):
    d = fits.getdata(p, memmap=False); d = d[d[:, 2:, :].reshape(len(d), -1).std(1) > 0].astype(np.float32)
    m = d.mean(0); m[:2] = np.nan
    yc, xc = np.unravel_index(np.nanargmax(np.nan_to_num(m)), m.shape)
    far = np.r_[max(2, yc-110):max(2, yc-40), min(256, yc+40):min(256, yc+110)]
    return m - np.nanmedian(m[far], 0)[None, :], yc, xc

def fit(b, yc, xs, s, h=10, w=8):
    ys_, xs_ = slice(yc-h, yc+h+1), slice(xs+s-w, xs+s+w+1)
    B = b[ys_, xs_]; S = b[ys_, xs_.start-s:xs_.stop-s]
    Y, X = np.mgrid[ys_, xs_]
    M = np.column_stack([S.ravel(), np.ones(B.size), Y.ravel()-yc, X.ravel()-xs-s])
    p, *_ = np.linalg.lstsq(M, B.ravel(), rcond=None); R = B - (M @ p).reshape(B.shape)
    return p[0], R, B, S, p

rows = []; out = []
for p in sys.argv[1:]:
    b, yc, xc = meanbg(p); nm = os.path.basename(p)[:-5]
    # spot centre column: use the flux-weighted column of the central rows
    xs = int(round(np.nansum(b[yc-5:yc+6, xc-15:xc+16] * np.arange(xc-15, xc+16)) / np.nansum(b[yc-5:yc+6, xc-15:xc+16])))
    scan = {s: fit(b, yc, xs, s) for s in range(28, 35)}
    chi = {s: np.nanstd(v[1]) for s, v in scan.items()}
    sb = min(chi, key=chi.get); k, R, B, S, pp = scan[31]
    k0, R0, *_ = fit(b, yc, xs, 31)[0], None
    # residual with k forced to 0 (plane only): how much structure the copy explains
    Y, X = np.mgrid[yc-10:yc+11, xs+31-8:xs+31+9]
    M0 = np.column_stack([np.ones(B.size), Y.ravel()-yc, X.ravel()-xs-31]); q, *_ = np.linalg.lstsq(M0, B.ravel(), rcond=None)
    Rplane = B - (M0 @ q).reshape(B.shape)
    print(f'{nm}: spot row {yc} col {xs}; k(31) = {100*k:.3f} %; rms residual: plane only {np.std(Rplane):.1f}, '
          f'copy+plane {np.std(R):.1f} ADU; best shift {sb} (rms by shift: ' + ', '.join(f'{s}:{c:.0f}' for s, c in chi.items()) + ')')
    out.append((nm, B, k*S, R, k))
fig, ax = plt.subplots(len(out), 3, figsize=(10, 3.4*len(out)), squeeze=False)
for i, (nm, B, KS, R, k) in enumerate(out):
    v = np.nanpercentile(np.abs(B - np.median(B)), 99)
    for a, im, t in zip(ax[i], (B - np.median(B), KS - np.median(KS), R), ('data around +31 px', f'copy model {100*k:.2f} % x spot shifted 31 col', 'data - copy - plane')):
        h = a.imshow(im, origin='lower', cmap='RdBu_r', vmin=-v, vmax=v); a.set_title(f'{nm}: {t}', fontsize=8); a.set_xticks([]); a.set_yticks([])
    fig.colorbar(h, ax=ax[i].tolist(), shrink=.8, label='ADU (mean frame)')
fig.savefig('ghost_copyfit.png', dpi=100, bbox_inches='tight')
