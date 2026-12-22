import sys, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
b = np.load('b.npy'); x0, y0 = 160.87, 116.48
fig, ax = plt.subplots(2, 1, figsize=(9, 7), gridspec_kw={'height_ratios': [1, 1.2]})
ax[0].imshow(np.arcsinh(b[96:137, 130:250]/50), origin='lower', extent=(129.5, 249.5, 95.5, 136.5), cmap='magma')
for xg, lab, dy in ((x0+31, 'ghost 1: integer +31 px copy of the spot (~3%)', 14), (176.5, 'ghost 2: cols 176-177, 2 px wide (~0.3%)', -16)):
    ax[0].annotate(lab, (xg, y0+(3 if dy > 0 else -3)), (xg+4, y0+dy), color='c', fontsize=8, arrowprops=dict(color='c', arrowstyle='->'))
for xb in (160, 192, 224):
    ax[0].axvline(xb-0.5, color='w', ls=':', lw=0.8)
ax[0].text(192.5, 97, '32-col block boundaries', color='w', fontsize=7)
ax[0].set_title('VIB-002 look_00, mean of 100 frames, column bg removed (asinh)'); ax[0].set_xlabel('x [px]'); ax[0].set_ylabel('y [px]')
loc = np.r_[b[88:100], b[134:146]].mean(0)   # local per-column background, rows 88-99 and 134-145
p = (b[110:124] - loc).sum(0); x = np.arange(320)
ax[1].semilogy(x-x0, np.clip(p, 1, None), 'k', lw=1, label='measured, sum of rows 110-123, local bg removed')
ax[1].semilogy(x-x0, np.clip(-p, 1, None), color='0.6', lw=1, label='same, negative part (trail x=197-223)')
ax[1].axvline(6.4, color='g', ls='--', label='nominal 3rd filter internal ghost (6.4 px, along Zemax Y)')
for xb in (192, 224): ax[1].axvline(xb-0.5-x0, color='b', ls=':', lw=1)
ax[1].text(224-x0+1, 2e4, 'block\nboundary\nx=224', color='b', fontsize=7.5)
ax[1].set_xlim(-30, 80); ax[1].set_xlabel('offset from spot along row [px]'); ax[1].set_ylabel('signal [ADU, sum of 14 rows]'); ax[1].legend(fontsize=7.5, loc='lower left'); ax[1].grid(alpha=.3)
ax[1].text(-29, 1.5e5, 'all other nominal ghosts (f/36): on the spot (dx=0, halos 2-98 px diam.) or >=212 px away (off detector)', fontsize=7.5)
fig.tight_layout(); fig.savefig(sys.argv[1], dpi=110)
