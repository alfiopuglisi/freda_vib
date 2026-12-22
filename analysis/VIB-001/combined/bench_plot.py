"""VIB-001: bench triaxial displacement (X_F, Y_F, Z_F, all measured together) vs PT frequency and AVR.

Main data: run 20261215_zcam (sweep 42-52 Hz, AVR off 10 min then on 10 min at each frequency, so the
AVR re-adapts at every frequency). Comparison: run 20261215_ycam (AVR kept on while stepping 47 -> 42 Hz).
Displacement = PT lines k*f, k = 1-6, per line a/(2 pi k f)^2, quadrature sum; combined = 3 axes."""
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
AX = ['X_F', 'Y_F', 'Z_F']
def load(run):
    s = pd.read_csv(os.path.join(HERE, '..', run, 'analysis', 'sweep_states.csv'))
    g = s.groupby(['pt_Hz', 'avr'])[[f'disp_um_{a}_ms2' for a in AX] + ['pt_vibration_rms']].median()
    g.columns = AX + ['ptvibrms']
    g['combined'] = (g[AX] ** 2).sum(axis=1) ** 0.5
    return g
Z, Y = load('20261215_zcam'), load('20261215_ycam')
out = pd.concat({'zcam_AVR_restarted': Z, 'ycam_AVR_kept_on': Y}, names=['run'])
(out * 1000).round(2).rename(columns=lambda c: c if c == 'ptvibrms' else c + '_nm').assign(ptvibrms=out.ptvibrms.round(4)).to_csv(os.path.join(HERE, 'bench_displacement.csv'))
print((out[AX + ['combined']] * 1000).round(1).assign(ptvibrms=out.ptvibrms.round(3)).to_string())

C = {'on': '#d1495b', 'off': '#3a6ea5'}
M = {'X_F': ('v', ':'), 'Y_F': ('^', '--'), 'Z_F': ('s', '-.')}
fig, ax = plt.subplots(1, 2, figsize=(12.5, 5.4))
for avr in ('off', 'on'):
    t = Z.xs(avr, level='avr') * 1000
    ax[0].plot(t.index, t.combined, 'o-', color=C[avr], lw=2.2, ms=8, label=f'AVR {avr}: X_F, Y_F, Z_F combined')
    for a in AX:
        m, ls = M[a]
        ax[0].plot(t.index, t[a], marker=m, ls=ls, color=C[avr], alpha=.55, ms=5, lw=1, label=f'AVR {avr}: {a}')
ax[0].set_xlabel('PT frequency [Hz]'); ax[0].set_ylabel('bench displacement from PT lines [nm rms]')
ax[0].set_title('(a) bench triaxial, sweep with AVR restarted at each frequency (15 Dec)', fontsize=9)
ax[0].grid(alpha=.3); ax[0].legend(fontsize=7, ncol=4, loc='upper center', bbox_to_anchor=(0.5, -0.14))
for run, g, mk, fc in (('Z_F sweep: AVR restarted at each f', Z, 'o', None), ('Y_F run: AVR kept on while stepping', Y, 'D', 'none')):
    t = g.xs('on', level='avr')
    ax[1].scatter(t.ptvibrms, t.Z_F * 1000, s=55, marker=mk, facecolors=fc or C['on'], edgecolors=C['on'], label=run)
    for f, r in t.iterrows():
        ax[1].annotate(f'{f:.0f}', (r.ptvibrms, r.Z_F * 1000), textcoords='offset points', xytext=(5, 3), fontsize=7)
ax[1].set_xlabel('ptvibrms (camera AVR sensor)'); ax[1].set_ylabel('bench Z_F displacement, AVR on [nm rms]')
ax[1].set_title('(b) same frequency, different AVR state: bench Z_F follows ptvibrms', fontsize=9)
ax[1].grid(alpha=.3); ax[1].legend(fontsize=7)
fig.suptitle('VIB-001, bench triaxial displacement vs PT frequency and AVR, runs 20261215_zcam / 20261215_ycam (FREDA #1, 80 K)', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(HERE, 'bench_displacement.png'), dpi=130)
