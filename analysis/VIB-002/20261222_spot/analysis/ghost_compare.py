"""Spot and ghosts in several cubes: mean frame, column background from rows far from the spot, centre of gravity
and flux (r = 4 px) of the spot, saturation, and the row profile through the spot normalised to the spot flux.
Ghost 1 is measured at the same offset as in the first cube (dx ~ +31 px), whether or not a peak is found there.
usage: python ghost_compare.py A.fits B.fits [C.fits ...]   -> ghost_compare.png, ghost_compare.csv"""
import sys, os, numpy as np, pandas as pd
from astropy.io import fits
from scipy import ndimage as nd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

def cog(b, y, x, r=4, it=5):
    Y, X = np.mgrid[:b.shape[0], :b.shape[1]]
    for _ in range(it):
        w = np.hypot(Y-y, X-x) <= r; v = np.where(w, b, 0); F = np.nansum(v)
        if F <= 0: break
        y, x = np.nansum(v*Y)/F, np.nansum(v*X)/F
    return y, x, F

def aper(b, y, x, r=3):
    Y, X = np.mgrid[:b.shape[0], :b.shape[1]]; return np.nansum(np.where(np.hypot(Y-y, X-x) <= r, b, 0))

res, img = [], []
for p in sys.argv[1:]:
    d = fits.getdata(p, memmap=False)
    blank = d[:, 2:, :].reshape(len(d), -1).std(1) == 0; d = d[~blank]     # blank frames (all pixels equal)
    nsat_frames = int((d[:, 2:, :] >= 65535).any((1, 2)).sum())
    m = d.astype(np.float32).mean(0); m[:2] = np.nan; pk = d[:, 2:, :].max((1, 2))
    y0, x0 = np.unravel_index(np.nanargmax(nd.uniform_filter(np.nan_to_num(m), 3)), m.shape)
    far = np.r_[max(2, y0-110):max(2, y0-30), min(256, y0+30):min(256, y0+110)]
    b = m - np.nanmedian(m[far], 0)[None, :]; b -= np.nanmedian(b[far])
    ys, xs, Fs = cog(b, y0, x0)
    Y, X = np.mgrid[:256, :320]; r2 = np.hypot(Y-ys, X-xs)
    prof = [np.nansum(np.where((r2 >= a) & (r2 < a+1), b, 0))/max(1, ((r2 >= a) & (r2 < a+1)).sum()) for a in range(15)]
    fwhm = 2*np.interp(.5, (np.array(prof)/prof[0])[::-1], np.arange(15)[::-1])
    nm = os.path.basename(p)[:-5]
    if not res:
        g = cog(b, ys, xs+31, r=3); gdx, gdy = g[1]-xs, g[0]-ys
    g1 = aper(b, ys+gdy, xs+gdx, 3)
    mir = aper(b, ys-gdy, xs-gdx, 3)                               # mirror position: spot halo at the same radius
    floor = np.nanstd([aper(b, ys+gdy+dy, xs+gdx, 3) for dy in (-20, -14, 14, 20)])
    res.append(dict(cube=nm, spot_x=xs, spot_y=ys, flux_r4=Fs, peak_med=np.median(pk), peak_max=pk.max(),
                    sat_frames=nsat_frames, fwhm_px=fwhm, blank=int(blank.sum()), ghost1_r3=g1, ghost1_pct=100*g1/Fs, mirror_pct=100*mir/Fs, excess_pct=100*(g1-mir)/Fs, ghost1_floor_pct=100*floor/Fs))
    img.append((nm, b, ys, xs, Fs))
T = pd.DataFrame(res); pd.set_option('display.width', 220); print(T.round(3).to_string(index=False))
print(f'ghost 1 measured at dx {gdx:+.2f} dy {gdy:+.2f} px from the spot (from {T.cube[0]})')
T.to_csv('ghost_compare.csv', index=False)
n = len(img); fig = plt.figure(figsize=(12, 3.2*n+3.5)); gs = fig.add_gridspec(n+1, 1)
for i, (nm, b, ys, xs, Fs) in enumerate(img):
    a = fig.add_subplot(gs[i]); v = np.arcsinh(np.nan_to_num(b)/(1e-4*Fs))
    a.imshow(v, origin='lower', cmap='magma', vmin=0, vmax=np.arcsinh(1e-2/1e-4)*1.3)
    a.set_xlim(xs-60, xs+80); a.set_ylim(ys-25, ys+25); a.plot(xs+gdx, ys+gdy, 'c+', ms=14, mew=1)
    a.set_title(f'{nm}: spot x {xs:.1f} y {ys:.1f}, flux {Fs:.3g} ADU, ghost 1 {T.ghost1_pct[i]:.2f} %, minus mirror {T.excess_pct[i]:.2f} % (cyan +), asinh scale relative to spot flux', fontsize=9)
a = fig.add_subplot(gs[n])
for i, (nm, b, ys, xs, Fs) in enumerate(img):
    band = np.nansum(b[int(round(ys))-3:int(round(ys))+4], 0)
    a.semilogy(np.arange(320) - xs, np.clip(band/Fs, 1e-5, None), lw=.9, label=nm)
a.axvline(gdx, color='c', lw=.6, ls='--'); a.axvline(-gdx, color='grey', lw=.6, ls=':'); a.set(xlabel='x - x_spot [px]', ylabel='7-row band / spot flux', xlim=(-60, 80))
a.grid(alpha=.3, which='both'); a.legend(fontsize=8)
fig.tight_layout(); fig.savefig('ghost_compare.png', dpi=95)
