"""Ghost 1: does it carry its own shot noise? Per-pixel temporal variance vs mean, after removing per-frame
per-column offsets (median of rows far from the spot). Own photons: excess variance = g * mean, with the same slope g
as the spot pixels. Electronic copy with coefficient c: excess variance = c^2 * var(source) ~ c * g * mean * c,
i.e. a slope ~c (0.03) times smaller.
usage: python ghost_ptc.py cube.fits yc xc -> printed slopes, ghost_ptc.png"""
import sys, numpy as np
from astropy.io import fits
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
p, yc, xc = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
with fits.open(p, memmap=False) as h:
    d = h[0].data
    d = d[d[:, 2:, :].reshape(len(d), -1).std(1) > 0]
    far = np.r_[max(2, yc - 100):yc - 40, yc + 40:min(256, yc + 100)]
    c = np.asarray(d[:, yc - 12:yc + 13, :], np.float32)
    ref = np.median(np.asarray(d[:, far, :], np.float32), axis=1)[:, None, :]
c -= ref
c = c - c.mean(0)[None] * 0                 # keep mean for the PTC
m = c.mean(0); v = c.var(0)
# read-noise variance per column from rows 12 px above/below the ghost box edges (no signal)
base = np.median(np.r_[v[:3], v[-3:]], 0)[None, :]
ex = v - base
# spot pixels: within 3 px of the spot; ghost pixels: within 2.5 px of x+31
Y, X = np.mgrid[yc - 12:yc + 13, :320]
sp = (np.hypot(Y - yc, X - xc) <= 3) & (m > 500)
gh = np.hypot(Y - yc, X - xc - 31) <= 2.5
gs = np.polyfit(m[sp], ex[sp], 1)[0]
gg = np.sum(ex[gh] * m[gh]) / np.sum(m[gh] ** 2)          # slope through the origin
# reference: same columns as the ghost, mirror rows of the halo at the same mean? use pixels at x-31 (halo) too
print(f'spot pixels: slope {gs:.3f} ADU^2/ADU (n={sp.sum()}); ghost pixels: slope {gg:.3f} (n={gh.sum()}), '
      f'ghost mean {m[gh].min():.0f}-{m[gh].max():.0f} ADU, excess var {ex[gh].min():.0f}-{ex[gh].max():.0f} ADU^2; '
      f'expected own photons {gs:.3f}, electronic copy ~{0.028*gs:.4f}')
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
ax[0].plot(m[sp], ex[sp], 'o', ms=3, label='spot pixels'); xx = np.linspace(0, m[sp].max(), 10); ax[0].plot(xx, gs * xx, 'k-', lw=.8)
ax[0].set(xlabel='mean [ADU]', ylabel='excess temporal variance [ADU$^2$]', title='spot core'); ax[0].legend()
ax[1].plot(m[gh], ex[gh], 'o', ms=4, color='C3', label='ghost 1 pixels'); xx = np.linspace(0, m[gh].max() * 1.1, 10)
ax[1].plot(xx, gs * xx, 'k-', lw=.8, label=f'own photons (spot slope {gs:.2f})'); ax[1].plot(xx, 0.028 * gs * xx, 'k--', lw=.8, label='electronic copy (x0.028)')
ax[1].set(xlabel='mean [ADU]', ylabel='excess temporal variance [ADU$^2$]', title='ghost 1 (+31 px)'); ax[1].legend(fontsize=8)
fig.suptitle(p.split('/')[-1] + ': photon transfer of the spot and of ghost 1', fontsize=10); fig.tight_layout(); fig.savefig('ghost_ptc.png', dpi=100)
