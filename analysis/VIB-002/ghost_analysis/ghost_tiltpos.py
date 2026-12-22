"""Rev. 2: ghosts of a 4 deg tilted filter placed close to the detector (F2 position of the
02D13 stack instead of F3), and their behaviour vs beam tilt and through focus.
Reuses the planar ray trace of ghost_model.py (not OpticStudio). f/47 by default.

Usage: python -I ghost_tiltpos.py [F2|F1] [f#]
"""
import sys
import os
import numpy as np
from scipy.optimize import minimize_scalar

which = sys.argv[1] if len(sys.argv) > 1 else "F2"
FN = float(sys.argv[2]) if len(sys.argv) > 2 else 47.0
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ghost_model.py")).read()
src = src.replace('F_NUM = float(__import__("sys").argv[1]) if len(__import__("sys").argv) > 1 else 36.0',
                  f"F_NUM = {FN}")
stack = {
    "F2": """add('F3 S1', 6.51, nI); add('F3 S2', 8.11, 1.0)
add('F2 S1', 38.90, nI, nt); add('F2 S2', 38.90, 1.0, nt, 1.6)
add('F1 S1', 41.30, nI); add('F1 S2', 42.90, 1.0)""",
    "F1": """add('F3 S1', 6.51, nI); add('F3 S2', 8.11, 1.0)
add('F2 S1', 38.90, nI); add('F2 S2', 40.50, 1.0)
add('F1 S1', 41.30, nI, nt); add('F1 S2', 41.30, 1.0, nt, 1.6)"""}[which]
src = src.replace("""add('F3 S1', 6.51, nI, nt); add('F3 S2', 6.51, 1.0, nt, 1.6)
add('F2 S1', 38.90, nI); add('F2 S2', 40.50, 1.0)
add('F1 S1', 41.30, nI); add('F1 S2', 42.90, 1.0)""", stack)
src = src[:src.index("px = 0.024")]
g = {}
exec(compile(src, "ghost_model", "exec"), g)
S, N, trace, spot, main, zf = g["S"], g["N"], g["trace"], g["spot"], g["main"], g["zf"]
names = [s[0] for s in S]
px = 0.024


def gpath(i, j):
    return ([(k, 'T') for k in range(j)] + [(j, 'R')] + [(k, 'T') for k in range(j - 1, i, -1)]
            + [(i, 'R')] + [(k, 'T') for k in range(i + 1, N)])


def rays_t(z, ang, nr=6):
    """Converging bundle whose chief ray is tilted by ang (deg) in the tilt plane."""
    yf = np.tan(np.deg2rad(ang)) * (z + 10)
    out = []
    for r in np.linspace(0, 1, nr)[1:]:
        for b in np.linspace(0, 2 * np.pi, 12, endpoint=False):
            h = r * (z + 10) / (2 * FN); p = np.array([h * np.cos(b), h * np.sin(b), -10.])
            d = np.array([0, yf, z]) - p; out.append((p, d / np.linalg.norm(d)))
    return out


tilted = which
print(f"Tilted 4 deg filter at {which} position, f/{FN:.0f}. Ghosts involving it, normal incidence:")
print("%-9s %-9s %7s %7s" % ("refl 2", "refl 1", "dY px", "diam px"))
c0 = spot(main, zf)[:, :2].mean(0)
near = []
for i in range(N):
    for j in range(i + 1, N):
        if tilted not in names[i] + names[j]:
            continue
        sp = spot(gpath(i, j), zf)[:, :2]; c = (sp.mean(0) - c0) / px
        dia = 2 * np.max(np.linalg.norm(sp - sp.mean(0), axis=1)) / px
        if abs(c[1]) < 100:
            near.append((i, j)); print("%-9s %-9s %7.1f %7.1f" % (names[i], names[j], c[1], dia))

print("\nGhost offset [px] vs chief-ray tilt in the tilt plane (spot re-centred):")
print("tilt deg " + "".join(f"{names[i][:5]}-{names[j][:5]:>8s}" for i, j in near))
for ang in (-3, -1.5, -0.5, 0, 0.5, 1.5, 3):
    m0 = np.array([trace(p, d, main) for p, d in rays_t(zf, ang)])[:, :2].mean(0)
    vals = [(np.array([trace(p, d, gpath(i, j)) for p, d in rays_t(zf, ang)])[:, :2].mean(0) - m0)[1] / px
            for i, j in near]
    print(f"{ang:+6.1f}  " + "".join(f"{v:14.2f}" for v in vals))

print("\nGhost best focus relative to spot focus [mm]:")
for i, j in near:
    bz = minimize_scalar(lambda z: spot(gpath(i, j), z)[:, :2].std(0).sum(),
                         bounds=(zf - 8, zf + 8), method="bounded").x
    print(f"  {names[i]}-{names[j]}: {bz - zf:+.2f}")
