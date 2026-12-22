"""Spot jitter from CDS cubes: centroid per frame (background-subtracted centre of gravity, radius 6 px),
scaled by 24 um/px on the detector. Frame rate and lost frames are checked on the data.
python spot_jitter.py cube1.fits ...  -> <name>_centroid.csv, spot_jitter.png, spot_lines.csv"""
import sys, os, numpy as np, pandas as pd
from astropy.io import fits
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); PIX = 24.0; FPS = 1000.0   # measured on the data (100 Hz lamp ripple, PT lines); telemetry says 1737.85

def centroids(path, yc=116, xc=161, h=20, rad=6):
    with fits.open(path, memmap=False) as h_:
        d = h_[0].data[:, yc-h:yc+h+1, xc-h-3:xc+h-2].astype(np.float32); hd = h_[0].header
    x0 = xc-h-3
    blank = d.std((1, 2)) == 0                                     # frames filled by the software (raw zeros)
    d[blank] = d[~blank].mean(0)
    Y, X = np.mgrid[yc-h:yc+h+1, x0:x0+d.shape[2]].astype(float)
    bk = np.r_[0:6, d.shape[1]-6:d.shape[1]]                       # rows far from the spot
    d = d - d[:, bk].mean(1, keepdims=True)                        # per frame, per column: removes amplifier offsets
    cx, cy = float(xc), float(yc)
    for _ in range(3):                                             # fixed soft window centred on the mean position
        r = np.hypot(X-cx, Y-cy); w = np.clip(rad+.5-r, 0, 1)
        F = (d*w).sum((1, 2)); x = (d*w*X).sum((1, 2))/F; y = (d*w*Y).sum((1, 2))/F; cx, cy = np.median(x), np.median(y)
    s = np.sqrt((d.mean(0)*w*(X-cx)**2).sum()/(d.mean(0)*w).sum())
    g = np.arange(len(x)); ok = ~blank
    for v in (x, y, F): v[blank] = np.interp(g[blank], g[ok], v[ok])
    print('  blank frames', np.where(blank)[0])
    return x, y, F, s, hd

def spec(v, fs, n):
    from scipy.signal import welch
    return welch(v, fs, nperseg=n, noverlap=n//2, detrend='linear')

def peakf(v, fs, f0, w=2):
    n = len(v); F = np.fft.rfftfreq(16*n, 1/fs); A = np.abs(np.fft.rfft((v-v.mean())*np.hanning(n), 16*n)); m = np.where(abs(F-f0) < w)[0]
    return F[m[np.argmax(A[m])]]

if __name__ == '__main__':
    rows = []; fig, ax = plt.subplots(2, 2, figsize=(13, 8)); PS = {'x': [], 'y': []}
    for p in sys.argv[1:]:
        x, y, F, s, hd = centroids(p); n = len(x); nm = os.path.basename(p)[:-5]
        t = np.arange(n)/FPS
        pd.DataFrame({'frame': np.arange(n), 'x_px': x, 'y_px': y, 'flux_ADU': F}).to_csv(os.path.join(HERE, nm+'_centroid.csv'), index=False)
        print(nm, n, 'centre', np.round([np.median(x), np.median(y)], 3), 'sigma px %.2f' % s, 'flux %.0f std %.2f%%' % (F.mean(), 100*F.std()/F.mean()), 'lost in rec', hd.get('FREDA ACQ LOST FRAMES REC'))
        for c, v in (('x', x), ('y', y)):
            u = (v-v.mean())*PIX; u = u-np.polyval(np.polyfit(t, u, 1), t)
            f, P = spec(u, FPS, 2048); df = f[1]; PS[c].append(P)
            L = lambda a, b: np.sqrt(P[(f >= a) & (f <= b)].sum()*df)
            noise = np.sqrt(np.median(P[f > 600])*FPS/2)
            rows.append(dict(cube=nm, axis=c, rms_total=u.std(), r5_800=L(5, 800), l47=L(45, 49), l94=L(91, 97), l141=L(139, 143), l50=L(49.2, 51.2), low_5_40=L(5, 40), mid_100_600=L(100, 600), noise_white=noise, p2p=np.ptp(u), f1=peakf(u, FPS, 47), f2=peakf(u, FPS, 94)))
            ax[0 if c == 'x' else 1, 0].plot(t[:700], u[:700], lw=.8, label=nm)
    T = pd.DataFrame(rows); pd.set_option('display.width', 220); print(T.round(4).to_string()); T.to_csv(os.path.join(HERE, 'spot_lines.csv'), index=False)
    for i, c in enumerate('xy'):
        P = np.mean(PS[c], 0); ax[i, 1].loglog(f[1:], np.sqrt(P[1:])); ax[i, 1].set(xlabel='frequency [Hz]', ylabel=f'spot {c} ASD [um/sqrt(Hz)]'); ax[i, 1].grid(alpha=.3, which='both')
        ax[i, 0].set(xlabel='time [s]', ylabel=f'spot {c} on the detector [um]'); ax[i, 0].grid(alpha=.3)
    fig.suptitle('FREDA spot position, 47 Hz AVR on, gain 1, ~1000 fps (x = columns, y = rows; 24 um/px)'); fig.tight_layout(); fig.savefig(os.path.join(HERE, 'spot_jitter.png'), dpi=100)
