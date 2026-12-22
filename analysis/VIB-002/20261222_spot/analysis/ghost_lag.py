"""Noise transfer spot -> ghost 1 with a time lag: k(dx, lag) = <s(t) g(t+lag)> / <s^2>, per-pixel residuals after
removing per-frame column offsets and the spot flux/centroid common modes (as noise_transfer.py). An electronic
copy delayed by L frames gives k = c at lag L; an optical ghost gives 0 at every lag.
usage: python ghost_lag.py cube.fits yc xc"""
import sys, numpy as np
from astropy.io import fits
p, yc, xc = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
with fits.open(p, memmap=False) as h:
    d = h[0].data; d = d[d[:, 2:, :].reshape(len(d), -1).std(1) > 0]
    c = np.asarray(d[:, yc - 10:yc + 11, :], np.float64)
    far = np.r_[max(2, yc - 100):yc - 40, yc + 40:min(256, yc + 100)]
    c -= np.median(np.asarray(d[:, far, :], np.float64), axis=1)[:, None, :]
    dk = np.asarray(d[:, far[:21], :], np.float64); dk -= np.median(np.asarray(d[:, far, :], np.float64), axis=1)[:, None, :]
n = len(c); y0 = 10
box = c[:, y0 - 8:y0 + 9, xc - 8:xc + 9]; F = box.sum((1, 2)); yy, xx = np.mgrid[-8:9, -8:9]
cx = (box * xx).sum((1, 2)) / F; cy = (box * yy).sum((1, 2)) / F
Q, _ = np.linalg.qr(np.c_[np.ones(n), F, cx, cy, cx**2, cy**2, cx * cy])
res = lambda t: t - Q @ (Q.T @ t)
core = [(a, b) for a in range(-2, 3) for b in range(-2, 3)]
S = {q: res(c[:, y0 + q[0], xc + q[1]]) for q in core}; den = sum((s * s).sum() for s in S.values())
Sd = {q: res(dk[:, 10 + q[0], xc + q[1]]) for q in core}
def k(dx, lag):
    num = numd = 0
    for q in core:
        g = res(c[:, y0 + q[0], (xc + q[1] + dx) % 320]); gd = res(dk[:, 10 + q[0], (xc + q[1] + dx) % 320])
        if lag > 0: num += (S[q][:-lag] * g[lag:]).sum(); numd += (Sd[q][:-lag] * gd[lag:]).sum()
        elif lag < 0: num += (S[q][-lag:] * g[:lag]).sum(); numd += (Sd[q][-lag:] * gd[:lag]).sum()
        else: num += (S[q] * g).sum(); numd += (Sd[q] * gd).sum()
    return (num - numd) / den
neutral = [d for d in range(45, 121, 7)]
for lag in (-2, -1, 0, 1, 2, 3, 5):
    e = np.std([k(d, lag) for d in neutral])
    print(f'lag {lag:+d} frames: k(+31) {k(31, lag):+.4f}  k(+32) {k(32, lag):+.4f}  k(+30) {k(30, lag):+.4f}   (err {e:.4f})')
