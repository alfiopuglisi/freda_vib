"""Spot/case line-amplitude ratio per cube and AVR state, 47 and 94 Hz."""
import pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d = pd.read_csv('spot_vs_accel_lines.csv')
order = [f'avron_0{i}' for i in range(3)] + [f'avroff_0{i}' for i in range(3)] + [f'avron2_0{i}' for i in range(3)]
g = lambda c, s, k: d[(d.cube == c) & (d.signal == s)][k].iloc[0]
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for a, (k, fl, lab) in zip(ax, [('L1_um', 'floor1_um', '47 Hz'), ('L2_um', 'floor2_um', '94 Hz')]):
    for s, c, col in [('spot_x', 'acc_Y_F', 'C0'), ('spot_y', 'acc_X_F', 'C1')]:
        r = [g(o, s, k) / g(o, c, k) for o in order]
        lo = [g(o, s, fl) / g(o, c, k) for o in order]
        a.plot(range(9), r, 'o-', color=col, label=f'{s} / case {c[4:]}')
        a.plot(range(9), lo, ':', color=col, alpha=.6, label=f'spot floor / case {c[4:]}')
    a.axvspan(2.5, 5.5, color='0.9'); a.text(4, 1.5, 'AVR off', ha='center')
    a.set_yscale('log'); a.set_ylim(3e-3, 3); a.set_xticks(range(9)); a.set_xticklabels(order, rotation=45, fontsize=7)
    a.set_title(f'{lab}: spot / case displacement'); a.grid(alpha=.3, which='both'); a.legend(fontsize=7)
fig.tight_layout(); fig.savefig('ratio_spot_case.png', dpi=100)
