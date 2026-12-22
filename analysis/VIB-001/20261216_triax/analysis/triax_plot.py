"""Clear summary plot of run 20261216_triax: case displacement vs PT frequency, one colour per AVR state.
  python triax_plot.py   (reads triax_states.csv) -> triax_by_frequency.png"""
import os, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
S = pd.read_csv(os.path.join(HERE, 'triax_states.csv'))
S['state'] = S.avr.where(S.avr == 'off', 'on, ' + S.how)
# carried states: stepping down from 47 Hz (before the first AVR restart at 42 Hz) or up from the locked 42 Hz state
S.loc[(S.state == 'on, carried') & (S.start_utc < '13:13'), 'state'] = 'on, carried down'
S.loc[S.state == 'on, carried', 'state'] = 'on, carried up'
ST = {'off': ('AVR off', '#3a6ea5', 's', 'full'),
      'on, restarted': ('AVR on, restarted at this frequency', '#2a9d8f', 'o', 'full'),
      'on, carried down': ('AVR kept on from 47 Hz (not locked)', '#888888', 'v', 'none'),
      'on, carried up': ('AVR kept on from 42 Hz (locked); ramp steps, 4-5 min, PT settling', '#2a9d8f', '^', 'none')}
PAN = [('disp_um_case_3axis', '(a) all three axes combined'), ('disp_um_X_F_ms2', '(b) X_F, horizontal'),
       ('disp_um_Y_F_ms2', '(c) Y_F, vertical'), ('disp_um_Z_F_ms2', '(d) Z_F, optical / piston axis')]
fig, axs = plt.subplots(2, 2, figsize=(12, 8.5), sharex=True)
for (col, title), ax in zip(PAN, axs.ravel()):
    for k, (lab, c, m, fill) in ST.items():
        d = S[S.state == k]
        ax.plot(d.pt_Hz, d[col], m, color=c, mfc=c if fill == 'full' else 'white', mew=1.8, ms=10 if col == 'disp_um_case_3axis' else 8,
                ls='none', label=lab, alpha=.9)
        g = d.groupby('pt_Hz')[col].mean()
        if k == 'off' and len(g) > 1:          # no line for AVR on: no restarted point at 45-46 Hz
            ax.plot(g.index, g.values, '-', color=c, lw=1.2, alpha=.6)
    ax.axhline(1, color='k', ls=':', lw=.8); ax.text(42.0, 1.03, '1 um, for scale only (case, not detector)', fontsize=7, color='#555')
    ax.set_title(title, fontsize=10); ax.grid(alpha=.3); ax.set_ylim(0, max(2.7, S[col].max() * 1.1))
    ax.set_ylabel('case displacement [um rms]')
for ax in axs[1]: ax.set_xlabel('PT frequency [Hz]')
axs[0, 0].set_xticks([42, 43, 44, 45, 46, 47])
# annotate the key states in panel (a)
for f0, st, txt in ((47, 'on, restarted', 'default'), (42, 'on, restarted', 'best'), (42, 'on, carried down', 'AVR kept on\nfrom 47 Hz')):
    d = S[(S.pt_Hz == f0) & (S.state == st)]
    if len(d):
        axs[0, 0].annotate(f'{txt}: {d.disp_um_case_3axis.mean():.2f} um', (f0, d.disp_um_case_3axis.mean()),
                           textcoords='offset points', xytext=(12, -4 if st != 'on, carried down' else -14), fontsize=8)
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=2, fontsize=9, frameon=False)
fig.suptitle('VIB-001 run 20261216_triax: camera case displacement from the PT lines vs PT frequency and AVR state\n'
             '(triaxial on the case, FREDA #1 at 80 K; 15-min states, last 5 min; repeated states shown as separate points)', fontsize=10)
fig.tight_layout(rect=(0, .07, 1, 1)); fig.savefig(os.path.join(HERE, 'triax_by_frequency.png'), dpi=120)
