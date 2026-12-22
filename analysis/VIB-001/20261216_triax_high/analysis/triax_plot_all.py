"""VIB-001, 16 Dec 2026: case displacement vs PT frequency 42-52 Hz from runs 20261216_triax (42-47 Hz) and
20261216_triax_high (48-52 Hz), triaxial on the camera case.  -> triax_all_by_frequency.png, triax_all_states.csv"""
import os, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
A = pd.read_csv(os.path.join(HERE, '..', '..', '20261216_triax', 'analysis', 'triax_states.csv')); A['run'] = '20261216_triax'
B = pd.read_csv(os.path.join(HERE, 'triax_states.csv')); B['run'] = '20261216_triax_high'
S = pd.concat([A, B], ignore_index=True)
S['locked'] = S.pt_vibration_rms < 0.02
def state(r):
    if r.avr == 'off': return 'off'
    if r.how == 'restarted': return 'restarted, locked' if r.locked else 'restarted, not locked'
    return 'kept on, locked' if r.locked else 'kept on, not locked'
S['state'] = S.apply(state, axis=1)
S.to_csv(os.path.join(HERE, 'triax_all_states.csv'), index=False)
ST = {'off': ('AVR off', '#3a6ea5', 's', True),
      'restarted, locked': ('AVR restarted at this frequency, locked (ptvibrms < 0.02)', '#2a9d8f', 'o', True),
      'restarted, not locked': ('AVR restarted at this frequency, not locked', '#d1495b', 'o', True),
      'kept on, locked': ('AVR kept on from the previous frequency, locked (ramp steps)', '#2a9d8f', '^', False),
      'kept on, not locked': ('AVR kept on from the previous frequency, not locked', '#888888', 'v', False)}
PAN = [('disp_um_case_3axis', '(a) all three axes combined'), ('disp_um_X_F_ms2', '(b) X_F, horizontal'),
       ('disp_um_Y_F_ms2', '(c) Y_F, vertical'), ('disp_um_Z_F_ms2', '(d) Z_F, optical / piston axis')]
fig, axs = plt.subplots(2, 2, figsize=(13, 9), sharex=True)
for (col, title), ax in zip(PAN, axs.ravel()):
    for k, (lab, c, m, fill) in ST.items():
        d = S[S.state == k]
        ax.plot(d.pt_Hz, d[col], m, color=c, mfc=c if fill else 'white', mew=1.8, ms=9, ls='none', label=lab, alpha=.9)
    g = S[S.state == 'off'].groupby('pt_Hz')[col].mean()
    ax.plot(g.index, g.values, '-', color='#3a6ea5', lw=1, alpha=.5)
    ax.axhline(1, color='k', ls=':', lw=.8); ax.text(42, 1.03, '1 um, for scale only (case, not detector)', fontsize=7, color='#555')
    ax.set_title(title, fontsize=10); ax.grid(alpha=.3); ax.set_ylim(0, max(2.7, S[col].max() * 1.1))
    ax.set_ylabel('case displacement [um rms]')
for ax in axs[1]: ax.set_xlabel('PT frequency [Hz]')
axs[0, 0].set_xticks(range(42, 53))
for f0, st, txt, dy in ((42, 'restarted, locked', 'best', -12), (47, 'restarted, not locked', 'default', 8)):
    d = S[(S.pt_Hz == f0) & (S.state == st)]
    axs[0, 0].annotate(f'{txt}: {d.disp_um_case_3axis.mean():.2f} um', (f0, d.disp_um_case_3axis.mean()), textcoords='offset points',
                       xytext=(10, dy), fontsize=8)
ax2 = axs[0, 0].twinx(); P = S[S.how != 'carried'].groupby('pt_Hz').pt_power.mean()   # 15-min states only (ramp steps are not steady)
ax2.plot(P.index, P.values, '-', color='#e9a23b', lw=1.5); ax2.set_ylabel('PT power [W]', color='#e9a23b'); ax2.set_ylim(40, 80)
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=2, fontsize=9, frameon=False)
fig.suptitle('VIB-001, 16 Dec 2026: camera case displacement from the PT lines vs PT frequency and AVR state, triaxial on the case\n'
             '(runs 20261216_triax and 20261216_triax_high, FREDA #1 at 80 K; 5-min windows; orange: PT power of the 15-min states)', fontsize=10)
fig.tight_layout(rect=(0, .08, 1, 1)); fig.savefig(os.path.join(HERE, 'triax_all_by_frequency.png'), dpi=120)
print(S.groupby(['pt_Hz', 'state']).disp_um_case_3axis.agg(['mean', 'count']).round(2).to_string())
