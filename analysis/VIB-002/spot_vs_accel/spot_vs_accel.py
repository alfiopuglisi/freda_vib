"""VIB-002: spot motion on the detector vs accelerometer displacement, cube by cube.

For every cube <name>.fits (or its cached <name>_centroid.csv) and the accelerometer file accel_<name>.csv recorded
around it, at each pulse-tube line k*f_PT (k = 1..3):
  - spot: centroid x (columns) and y (rows) -> um on the detector (24 um/px);
  - accelerometer: X_F, Y_F, Z_F of the triaxial and the single-axis channel -> displacement (a / w^2);
  - line rms (band +-1.5 Hz minus the local floor from +-8 Hz, as in 20261217_spot/analysis/compare.py);
  - complex amplitude by a least-squares sinusoid at the line frequency measured in each signal, and from it the
    in-plane motion ellipse (semi-axes, orientation) of the spot (x, y) and of the triaxial (X_F, Y_F).
The two instruments have no common clock (accelerometer time ~1 s, cube time from another machine), so phases are
compared only inside each instrument (x vs y, X_F vs Y_F), never spot vs accelerometer.

Frame rate: measured on each cube from the 100 Hz lamp ripple of the spot flux (telemetry says 1737.85 fps, the
17 Dec cubes were ~1000 fps). Falls back to --fps if no ripple is found.

Detector -> FREDA axes (22 Dec, source group rotated in the bench plane moved the spot +114 px along y, 0 along x):
the detector y (row index) is HORIZONTAL in the lab (~X_F), x (column index) is VERTICAL (~Y_F). Signs NOT verified
(DET_SIGN). Before 22 Dec the opposite was assumed (x ~ X_F): the 17 Dec ratios paired the wrong axes.
Amplitudes do not depend on the signs; the ellipse orientation of the spot does.

usage: python spot_vs_accel.py RUN_DIR [--raw RAW] [--cache DIR] [--out DIR] [--fps 1000] [--yx Y X]
  RUN_DIR/raw/<name>.fits + RUN_DIR/raw/accel_<name>.csv; outputs in RUN_DIR/analysis (or --out).
"""
import argparse, glob, os, sys, json
import numpy as np, pandas as pd
from scipy.signal import welch
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

PIX_UM = 24.0
FS_ACC = 2560.0
DET_SIGN = {'x': +1, 'y': +1}          # detector column/row direction vs +X_F/+Y_F: to be checked (scale test)
SPOT_TO_FREDA = {'y': 'X_F', 'x': 'Y_F'}   # detector axis -> FREDA axis (22 Dec rotation test)
HERE = os.path.dirname(os.path.abspath(__file__))
SPOT_LIB = os.path.join(HERE, '..', '20261217_spot', 'analysis')   # centroids() of the 17 Dec analysis


# ---------- spectra and lines ----------
def peak_freq(v, fs, f0, w):
    """Frequency of the largest peak within f0 +- w (zero-padded FFT, Hann)."""
    n = len(v); F = np.fft.rfftfreq(32 * n, 1 / fs)
    A = np.abs(np.fft.rfft((v - v.mean()) * np.hanning(n), 32 * n)); m = np.where(abs(F - f0) < w)[0]
    return F[m[np.argmax(A[m])]], A[m].max() / np.median(A[(F > f0 - 5 * w) & (F < f0 + 5 * w)])


def line_rms(f, P, f0, w=1.5, g=8.0):
    """Line rms: PSD sum within f0 +- w minus the median floor from w < |f - f0| < g (same as compare.py)."""
    df = f[1] - f[0]; m = abs(f - f0) <= w; s = (abs(f - f0) > w) & (abs(f - f0) < g)
    fl = np.median(P[s]) / .7
    return np.sqrt(max(P[m].sum() * df - fl * m.sum() * df, 0)), np.sqrt(fl * m.sum() * df)


def sine_fit(v, fs, f0):
    """Complex amplitude c of v ~ Re(c exp(2 pi i f0 t)) + linear trend; |c| is the peak amplitude."""
    t = np.arange(len(v)) / fs
    M = np.column_stack([np.cos(2 * np.pi * f0 * t), -np.sin(2 * np.pi * f0 * t), np.ones_like(t), t])
    p = np.linalg.lstsq(M, v, rcond=None)[0]
    return p[0] + 1j * p[1]


def ellipse(cx, cy):
    """Ellipse traced by (Re(cx e^iwt), Re(cy e^iwt)): semi-axes (a >= b, peak) and angle of a from the x axis (deg)."""
    M = np.array([[cx.real, -cx.imag], [cy.real, -cy.imag]])
    U, S, _ = np.linalg.svd(M)
    ang = np.degrees(np.arctan2(U[1, 0], U[0, 0]))
    ang = (ang + 90) % 180 - 90
    return S[0], S[1], ang


# ---------- inputs ----------
def find_spot(path, nfr=50):
    from astropy.io import fits
    with fits.open(path, memmap=False) as h:                      # BZERO: astropy refuses memmap
        m = h[0].data[:nfr].astype(np.float32).mean(0)
    m = m - np.median(m, 0, keepdims=True)
    m[:2] = 0; m[-2:] = 0                                           # edge rows: 65535 artefacts in row 0 (22 Dec)
    from scipy.ndimage import uniform_filter
    y, x = np.unravel_index(np.argmax(uniform_filter(m, 5)), m.shape)
    return int(y), int(x)


def spot_series(name, raw, cache, out, yx):
    for d in (out, cache):
        if d and os.path.exists(os.path.join(d, name + '_centroid.csv')):
            return pd.read_csv(os.path.join(d, name + '_centroid.csv')), 'cache ' + d
    sys.path.insert(0, SPOT_LIB); from spot_jitter import centroids
    p = os.path.join(raw, name + '.fits')
    yc, xc = yx if yx else find_spot(p)
    x, y, F, s, hd = centroids(p, yc=yc, xc=xc)
    d = pd.DataFrame(dict(frame=np.arange(len(x)), x_px=x, y_px=y, flux_ADU=F))
    d.to_csv(os.path.join(out, name + '_centroid.csv'), index=False)
    return d, f'cube, spot at y {yc} x {xc}, mode {hd.get("ESO DET READOUT MODE")}, lost REC {hd.get("FREDA ACQ LOST FRAMES REC")}'


def cube_fps(flux, fallback):
    f, snr = peak_freq(np.asarray(flux, float), 1.0, 0.1, 0.006)      # 100 Hz ripple in cycles per frame
    return (100.0 / f, snr) if snr > 8 else (fallback, snr)


def crop_to_cube(q, fits_path, dur, pad=2.0, min_s=6.0):
    """Keep the accelerometer samples within DATE-OBS - pad .. DATE-OBS + dur + pad (ELT clock vs lab PC clock:
    agreed within ~2 s on 17 Dec). If the cube header is not available or the overlap is short, keep everything."""
    if not os.path.exists(fits_path):
        return q, 'accel not cropped (no cube header)'
    from astropy.io import fits
    t0 = pd.Timestamp(fits.getheader(fits_path)['DATE-OBS'], tz='UTC').timestamp()
    m = (q.t_unix_s >= t0 - pad) & (q.t_unix_s <= t0 + dur + pad)
    if m.sum() / FS_ACC < min_s:
        return q, f'accel NOT cropped: only {m.sum() / FS_ACC:.1f} s overlap with the cube'
    return q[m].reset_index(drop=True), f'accel cropped to the cube +-{pad:g} s ({m.sum() / FS_ACC:.1f} s)'


# ---------- main ----------
def analyse(run, raw, cache, out, fps0, yx, kmax=3):
    names = sorted(os.path.basename(p)[6:-4] for p in glob.glob(os.path.join(raw, 'accel_*.csv')))
    names = [n for n in names if os.path.exists(os.path.join(raw, n + '.fits')) or
             any(d and os.path.exists(os.path.join(d, n + '_centroid.csv')) for d in (out, cache))]
    if not names:
        raise SystemExit('no cube/accelerometer pairs in ' + raw)
    rows, ell, ASD = [], [], {}
    for nm in names:
        d, src = spot_series(nm, raw, cache, out, yx)
        fps, snr = cube_fps(d.flux_ADU, fps0)
        q = pd.read_csv(os.path.join(raw, f'accel_{nm}.csv'))
        q, crop = crop_to_cube(q, os.path.join(raw, nm + '.fits'), len(d) / fps)
        acc ={c.replace('_ms2', ''): q[c].to_numpy(float) for c in q.columns if c.endswith('_ms2')}
        # PT fundamental from the triaxial (best SNR), refined per signal below
        fpt, _ = peak_freq(acc['X_F'] + acc['Y_F'] + acc['Z_F'], FS_ACC, 47, 6)
        if snr <= 8:                       # no lamp ripple: frame rate from the PT line seen in the spot vs the accelerometer
            v = (d.x_px - d.x_px.mean()).to_numpy(float)
            fsp, s2 = peak_freq(v, fps0, fpt * fps0 / 1000.0, 3)
            if s2 > 8:
                fps, snr = fps0 * fpt / fsp, -s2          # negative SNR flags "from the PT line"
        print(f'{nm}: {len(d)} frames, {fps:.2f} fps (ripple SNR {snr:.0f}), accel {len(q) / FS_ACC:.1f} s, '
              f'PT line {fpt:.3f} Hz [{src}; {crop}]')
        sig = {}
        for a in 'xy':
            u = DET_SIGN[a] * d[a + '_px'].to_numpy(float) * PIX_UM
            sig['spot_' + a] = (u - u.mean(), fps, 'um')
        for k, v in acc.items():
            sig['acc_' + k] = (v - v.mean(), FS_ACC, 'm/s2')
        C = {}
        for s, (v, fs, unit) in sig.items():
            nper = 2048 if s.startswith('spot') else 5120
            f, P = welch(v, fs, nperseg=min(nper, len(v)), detrend='linear')
            if unit == 'm/s2':
                P = P * 1e12 / (2 * np.pi * np.maximum(f, 1)) ** 4                 # -> um^2/Hz
            ASD.setdefault(s, []).append((f, np.sqrt(P)))
            r = dict(cube=nm, signal=s, fs=fs, n=len(v))
            for k in range(1, kmax + 1):
                fk, _ = peak_freq(v, fs, k * fpt, 0.6)
                L, fl = line_rms(f, P, fk)
                c = sine_fit(v, fs, fk)
                if unit == 'm/s2':
                    c = -c * 1e6 / (2 * np.pi * fk) ** 2                              # displacement, um
                C[s, k] = c
                r.update({f'f{k}': fk, f'L{k}_um': L, f'floor{k}_um': fl, f'fit{k}_um': abs(c) / np.sqrt(2)})
            r['PT_um'] = np.sqrt(sum(r[f'L{k}_um'] ** 2 for k in range(1, kmax + 1)))
            rows.append(r)
        for k in range(1, kmax + 1):
            for who, (sx, sy) in (('spot (X_F-like, Y_F-like)', ('spot_y', 'spot_x')), ('case X_F/Y_F', ('acc_X_F', 'acc_Y_F'))):
                A, B, ang = ellipse(C[sx, k], C[sy, k])
                ell.append(dict(cube=nm, k=k, who=who, a_rms_um=A / np.sqrt(2), b_rms_um=B / np.sqrt(2), angle_deg=ang,
                                phase_y_minus_x_deg=np.degrees(np.angle(C[sy, k] / C[sx, k]))))
    T = pd.DataFrame(rows); E = pd.DataFrame(ell)
    T.to_csv(os.path.join(out, 'spot_vs_accel_lines.csv'), index=False)
    E.to_csv(os.path.join(out, 'spot_vs_accel_ellipses.csv'), index=False)

    # summary: spot vs case on the image-motion axes
    pd.set_option('display.width', 250, 'display.max_columns', 30)
    W = T.pivot(index='cube', columns='signal', values=['L1_um', 'L2_um', 'PT_um'])
    S = pd.DataFrame(index=W.index)
    for a, F in SPOT_TO_FREDA.items():
        for k in ('L1_um', 'L2_um', 'PT_um'):
            S[f'spot_{a} {k[:-3]}'] = W[k]['spot_' + a]
            S[f'case_{F} {k[:-3]}'] = W[k]['acc_' + F]
        S[f'ratio {a}/{F} PT'] = S[f'spot_{a} PT'] / S[f'case_{F} PT']
    extra = [c for c in T.signal.unique() if c.startswith('acc_') and c[4:] not in ('X_F', 'Y_F')]
    for c in extra:
        S[c[4:] + ' PT'] = W['PT_um'][c]
    S.to_csv(os.path.join(out, 'spot_vs_accel_summary.csv'))
    print('\nLine rms [um] (k=1: f_PT, k=2: 2 f_PT; PT = quadrature k=1..3; floor subtracted)')
    print(S.round(4).to_string())
    print('\nIn-plane motion ellipses at f_PT and 2 f_PT (rms semi-axes [um], angle of the major axis from x/X_F [deg])')
    print(E[E.k <= 2].round(3).to_string(index=False))

    # figure: ASD overlay per image axis + ellipse table
    fig, ax = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
    for i, (a, F) in enumerate(SPOT_TO_FREDA.items()):
        for s, col, lab in (('spot_' + a, 'C0', f'spot {a} (detector, vs bench optics)'),
                            ('acc_' + F, 'C3', f'case {F} (triaxial)')):
            g = np.arange(2, 480, .25)
            m = np.mean([np.interp(g, f, A) for f, A in ASD[s]], 0)
            ax[i].loglog(g, m, col, lw=.9, label=lab)
        for c in extra:
            g = np.arange(2, 480, .25)
            ax[i].loglog(g, np.mean([np.interp(g, f, A) for f, A in ASD[c]], 0), 'C7', lw=.7, label=c[4:] + ' (single-axis)')
        ax[i].set_ylabel(f'{a} / {F}  displacement ASD\n[um/sqrt(Hz)]'); ax[i].grid(alpha=.3, which='both'); ax[i].legend(fontsize=8)
    ax[1].set_xlabel('frequency [Hz]')
    fig.suptitle(f'{os.path.basename(os.path.abspath(run))}: spot on the detector vs case accelerometer, mean of {len(names)} cubes', fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'spot_vs_accel.png'), dpi=110)
    json.dump(dict(cubes=names, det_sign=DET_SIGN, note='phases only within each instrument'),
              open(os.path.join(out, 'spot_vs_accel_meta.json'), 'w'), indent=1)
    return T, E, S


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run'); ap.add_argument('--raw'); ap.add_argument('--cache'); ap.add_argument('--out')
    ap.add_argument('--fps', type=float, default=1000.0); ap.add_argument('--yx', type=int, nargs=2)
    a = ap.parse_args()
    raw = a.raw or os.path.join(a.run, 'raw'); out = a.out or os.path.join(a.run, 'analysis')
    os.makedirs(out, exist_ok=True)
    analyse(a.run, raw, a.cache, out, a.fps, a.yx)
