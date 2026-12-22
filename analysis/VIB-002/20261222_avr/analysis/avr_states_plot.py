"""Spot vs case, AVR off vs on (22 Dec, 47 Hz): ASD per state and line amplitudes per cube."""
import sys, glob, os, numpy as np, pandas as pd
sys.path.insert(0, r'G:/Shared drives/MORFEO-OAA/FREDA/FREDA LAB/vibration test/VIB-002/spot_vs_accel')
from scipy.signal import welch
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
T = pd.read_csv('spot_vs_accel_lines.csv'); RAW = '../raw'
st = lambda c: 'AVR off' if c.startswith('avroff') else 'AVR on'
fig, ax = plt.subplots(2, 2, figsize=(13, 8.5)); g = np.arange(5, 300, .25)
pairs = (('spot_x', 'acc_Y_F', 'vertical: spot x (columns) vs case Y_F'), ('spot_y', 'acc_X_F', 'horizontal: spot y (rows) vs case X_F'))
for i, (sp, ac, title) in enumerate(pairs):
    for state, col in (('AVR off', 'C3'), ('AVR on', 'C0')):
        A, B = [], []
        for nm in sorted(T.cube.unique()):
            if st(nm) != state: continue
            fs = T[(T.cube == nm) & (T.signal == sp)].fs.iloc[0]
            d = pd.read_csv(f'{nm}_centroid.csv'); u = d[sp[-1] + '_px'].to_numpy() * 24; u -= u.mean()
            f, P = welch(u, fs, nperseg=2048, detrend='linear'); A.append(np.interp(g, f, np.sqrt(P)))
            q = pd.read_csv(f'{RAW}/accel_{nm}.csv'); v = q[ac[4:] + '_ms2'].to_numpy(); f, P = welch(v - v.mean(), 2560, nperseg=5120)
            B.append(np.interp(g, f, np.sqrt(P * 1e12 / (2 * np.pi * np.maximum(f, 1)) ** 4)))
        ax[0, i].loglog(g, np.mean(B, 0), col, lw=.8, alpha=.5, label=f'case, {state}')
        ax[0, i].loglog(g, np.mean(A, 0), col, lw=1.4, label=f'spot, {state}')
    ax[0, i].set(title=title, xlabel='frequency [Hz]', ylabel='displacement ASD [um/sqrt(Hz)]'); ax[0, i].grid(alpha=.3, which='both'); ax[0, i].legend(fontsize=8)
    for k, mk in ((1, 'o'), (2, 's')):
        for state, col in (('AVR off', 'C3'), ('AVR on', 'C0')):
            s = T[(T.signal == sp) & T.cube.map(st).eq(state)].set_index('cube')[f'L{k}_um']
            c = T[(T.signal == ac) & T.cube.map(st).eq(state)].set_index('cube')[f'L{k}_um']
            ax[1, i].plot(c.loc[s.index], s, mk, color=col, ms=7, mfc='none' if k == 2 else col, label=f'{k} f_PT, {state}')
    xx = np.array([0.01, 2]); [ax[1, i].plot(xx, r * xx, 'k:', lw=.7) for r in (0.01, 0.05, 0.2)]
    for r in (0.01, 0.05, 0.2): ax[1, i].text(1.5, 1.5 * r, f'x{r:g}', fontsize=7)
    ax[1, i].set(xscale='log', yscale='log', xlim=(0.03, 2), ylim=(5e-4, 0.2), xlabel='case line rms [um]', ylabel='spot line rms [um]')
    ax[1, i].grid(alpha=.3, which='both'); ax[1, i].legend(fontsize=7, ncol=2)
fig.suptitle('22 Dec, PT 47 Hz, no iris, 9 cubes (3 AVR on, 3 off, 3 on): spot on the detector vs triaxial on the case (accelerometer cropped to each cube)', fontsize=10)
fig.tight_layout(); fig.savefig('avr_states.png', dpi=100)
