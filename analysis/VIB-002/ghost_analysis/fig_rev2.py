"""Rev. 2 figure: (a) noise transfer vs column offset, (b) ghost vs spot profiles,
(c) ray-traced ghost offset vs chief-ray tilt (tilted filter near the detector).

Usage (from the folder with noise_transfer.npz):
    python -I fig_rev2.py <raw dir>
"""
import sys
import os
import io
import contextlib
import numpy as np
from astropy.io import fits
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAW = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
Y0R, X0, R0 = 116, 161, 96

# (a) noise transfer
z = np.load("noise_transfer.npz", allow_pickle=True)
rows = [r for r in z["rows"] if r["nf"] >= 1000 and np.isfinite(r["k31"])]
dxs = list(range(25, 38))
K = np.array([[r[f"k{d}"] for d in dxs] for r in rows])
E = np.array([r["err"] for r in rows])
w = 1 / E**2
km = (K * w[:, None]).sum(0) / w.sum(); ke = 1 / np.sqrt(w.sum())
inj = [r for r in rows if "inj31" in r][0]

# (b) profiles from the mean frame of one long recording
with fits.open(os.path.join(RAW, "f47_avroff_00.fits"), memmap=True, do_not_scale_image_data=True) as h:
    d = h[0].data; bs, bz = h[0].header.get("BSCALE", 1), h[0].header.get("BZERO", 0)
    m = np.asarray(d[:, R0:R0 + 40, :], dtype=np.float64).mean(0) * bs + bz
    dk = np.asarray(d[:, 200:256, :], dtype=np.float64).mean(0) * bs + bz
m -= np.median(dk, 0)[None, :]
y0 = Y0R - R0
H, W = m.shape
yy, xx = np.mgrid[0:H, 0:W]
my, mx = 2 * y0 - yy, 2 * X0 - xx
ok = (my >= 0) & (my < H) & (mx >= 0) & (mx < W)
pm = np.zeros_like(m); pm[ok] = m[my[ok], mx[ok]]
clean = m - pm   # removes the spot's point-symmetric wings under the ghost

# (c) ray trace vs chief-ray tilt
sys.argv = ["ghost_tiltpos.py", "F2", "47"]
g = {"__file__": os.path.join(HERE, "ghost_tiltpos.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(open(g["__file__"]).read(), "ghost_tiltpos", "exec"), g)
angs = np.linspace(-3, 3, 13)
curves = {}
for (i, j) in g["near"]:
    nm = f"{g['names'][i]} / {g['names'][j]}"
    if "F2 S1" in nm and "F2 S2" in nm:
        continue
    vals = []
    for a in angs:
        m0 = np.array([g["trace"](p, dd, g["main"]) for p, dd in g["rays_t"](g["zf"], a)])[:, :2].mean(0)
        c = np.array([g["trace"](p, dd, g["gpath"](i, j)) for p, dd in g["rays_t"](g["zf"], a)])[:, :2].mean(0)
        vals.append(abs((c - m0)[1] / 0.024))
    curves[nm] = vals

fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
a = ax[0]
for r in rows:
    a.plot(dxs, [r[f"k{d}"] for d in dxs], color="0.75", lw=0.8)
a.errorbar(dxs, km, yerr=ke, fmt="o-", color="k", ms=4, label=f"measured, mean of {len(rows)} recordings")
a.plot([31], [inj["inj31"]], "r*", ms=13, label="synthetic 2.8 % electronic copy at +31")
a.axhline(0.028, color="r", ls=":", lw=1); a.axhline(0, color="0.5", lw=0.6)
a.set_xlabel("column offset from source pixel [px]"); a.set_ylabel("noise transfer coefficient k")
a.set_title("(a) frame-by-frame noise copied from the spot")
a.legend(fontsize=8, loc="upper left"); a.set_ylim(-0.01, 0.04)

b = ax[1]
o = np.arange(-6, 9)
# raw mean frame (dark-row column background removed), rows y0 and y0+1 summed: spot peak on
# column 161, ghost peak on column 191 (+30, last column of the 160-191 readout block)
sr = m[y0:y0 + 2].sum(0); sc = m[:, X0 - 1:X0 + 1].sum(1); gc = m[:, X0 + 29:X0 + 31].sum(1)
b.plot(o, sr[X0 + o] / sr[X0], "k-o", ms=3, label="spot, row (x - 161)")
b.plot(o, sr[X0 + 30 + o] / sr[X0 + 30], "r-o", ms=3, label="ghost 1, row (x - 191)")
b.plot(o[:13], sc[y0 + o[:13]] / sc[y0], "k--", label="spot, column")
b.plot(o[:13], gc[y0 + o[:13]] / gc[y0], "r--", label="ghost 1, column")
b.axvline(0.5, color="b", ls=":", lw=1)
b.text(0.6, 0.93, "block boundary\n(ghost row only)", color="b", fontsize=7)
b.set_xlabel("offset from peak pixel [px]"); b.set_ylabel("normalised to peak")
b.set_title("(b) ghost 1 is not a copy of the spot"); b.legend(fontsize=7, loc="upper left"); b.grid(alpha=0.3)

c = ax[2]
for nm, v in curves.items():
    c.plot(angs, v, label=nm)
c.axhline(31, color="k", lw=2, ls="--", label="electronic copy: fixed +31")
c.set_xlabel("chief-ray tilt in the filter tilt plane [deg]"); c.set_ylabel("|ghost offset| [px]")
c.set_title("(c) model: 4° filter at F2 position, f/47"); c.legend(fontsize=7); c.grid(alpha=0.3)
fig.tight_layout()
fig.savefig("ghost_rev2.png", dpi=110)
print("weighted mean k:", {d: round(float(v), 4) for d, v in zip(dxs, km)}, "+-", round(float(ke), 4))
print("injection:", inj["inj31"])
