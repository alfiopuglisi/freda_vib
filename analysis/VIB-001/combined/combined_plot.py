"""VIB-001: camera-case displacement combining the two case axes measured on 15-16 Dec 2026.

Z_F (piston/optical axis) from run 20261215_zcam, Y_F (vertical) from run 20261215_ycam; same sensor
moved between runs, so the two components come from different times at the same PT frequency and AVR
state. Displacement = PT lines k*f, k = 1-6, per line a/(2 pi f)^2, summed in quadrature; combined =
sqrt(Y_F^2 + Z_F^2). Median over states with the same frequency and AVR state."""
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
z = pd.read_csv(os.path.join(HERE, '..', '20261215_zcam', 'analysis', 'sweep_states.csv'))
y = pd.read_csv(os.path.join(HERE, '..', '20261215_ycam', 'analysis', 'sweep_states.csv'))
Z = z.groupby(['pt_Hz', 'avr'])['disp_um_camera_Z_F_ms2'].median().rename('Z_F_um')
Y = y.groupby(['pt_Hz', 'avr'])['disp_um_camera_Y_F_ms2'].median().rename('Y_F_um')
P = pd.concat([z.groupby(['pt_Hz', 'avr'])['pt_power'].median(), y.groupby(['pt_Hz', 'avr'])['pt_power'].median()], axis=1).mean(axis=1).rename('pt_power_W')
T = pd.concat([Z, Y, P], axis=1)
T['combined_um'] = (T.Z_F_um ** 2 + T.Y_F_um ** 2) ** 0.5
T.round(3).to_csv(os.path.join(HERE, 'combined_displacement.csv'))
print(T.round(2))

C = {'on': '#d1495b', 'off': '#3a6ea5'}
# Y_F below 47 Hz was taken with the AVR carried over from 47 Hz (not restarted), unlike Z_F (review 16 Dec):
# do not combine those; show them apart.
CARRIED = [42.0, 43.0, 44.0, 45.0, 46.0]
T['combined_um'] = T.combined_um.where(~(T.index.get_level_values('pt_Hz').isin(CARRIED)))
fig, ax = plt.subplots(1, 2, figsize=(13, 5.8))
for avr in ('off', 'on'):
    t = T.xs(avr, level='avr')
    zz = t.Z_F_um.dropna()
    ax[0].plot(zz.index, zz, 's-', color=C[avr], ms=6, lw=1.6, label=f'Z_F, AVR {avr}' + (' (restarted at each f)' if avr == 'on' else ''))
    yy = t.Y_F_um.dropna()
    ok = yy[~yy.index.isin(CARRIED)]
    ax[0].plot(ok.index, ok, '^', color=C[avr], ms=9, label=f'Y_F, AVR {avr} (restarted)')
    cc = t.combined_um.dropna()
    ax[0].plot(cc.index, cc, 'o', color=C[avr], mfc='white', mew=2.2, ms=12, label=f'Y_F and Z_F combined, AVR {avr}')
yc = T.xs('on', level='avr').Y_F_um.dropna(); yc = yc[yc.index.isin(CARRIED)].sort_index()
ax[0].plot(yc.index, yc, '^--', color='grey', mfc='none', ms=8, lw=1, label='Y_F, AVR on carried over from 47 Hz (not comparable)')
ax[0].axhline(1.0, color='k', lw=.6, ls=':')
ax[0].set_xlabel('PT frequency [Hz]'); ax[0].set_ylabel('camera case displacement from PT lines [um rms]')
ax[0].set_title('(a) case Z_F (sweep) and Y_F; combined only where the AVR state is the same', fontsize=9)
ax[0].grid(alpha=.3); ax[0].legend(fontsize=7, ncol=3, loc='upper center', bbox_to_anchor=(0.5, -0.14))
b = T.loc[[(47.0, 'off'), (47.0, 'on')]].reset_index()
x = range(len(b))
ax[1].bar(x, b.Z_F_um, width=.35, color=[C[a] for a in b.avr], alpha=.45, label='Z_F (piston / focus)')
ax[1].bar([i + .37 for i in x], b.Y_F_um, width=.35, color=[C[a] for a in b.avr], alpha=.95, label='Y_F (vertical)')
for i, r in b.iterrows():
    ax[1].text(i, r.Z_F_um + .02, f'{r.Z_F_um:.2f}', ha='center', fontsize=8)
    ax[1].text(i + .37, r.Y_F_um + .02, f'{r.Y_F_um:.2f}', ha='center', fontsize=8)
    ax[1].text(i + .18, 1.25, f'combined {r.combined_um:.2f} um\n{r.pt_power_W:.1f} W', ha='center', fontsize=8)
ax[1].set_xticks([i + .18 for i in x]); ax[1].set_xticklabels([f'47 Hz AVR {a}' for a in b.avr])
ax[1].set_ylim(0, 1.5); ax[1].set_ylabel('camera case displacement [um rms]')
ax[1].set_title('(b) 47 Hz: the AVR halves Z_F and triples Y_F', fontsize=9); ax[1].grid(alpha=.3, axis='y'); ax[1].legend(fontsize=7, loc='upper center', bbox_to_anchor=(0.5, -0.1), ncol=2)
fig.suptitle('VIB-001, camera case displacement Y_F + Z_F vs PT frequency, runs 20261215_zcam and 20261215_ycam (FREDA #1, 80 K)', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(HERE, 'combined_displacement.png'), dpi=130)
