import numpy as np, itertools
from scipy.optimize import minimize_scalar
nS, nI = 1.734, 1.443      # sapphire, infrasil @ ~1.65 um
t = np.deg2rad(4.0)
nt = np.array([0, -np.sin(t), np.cos(t)])   # F3 normal (tilt about X, sign arbitrary)
z0 = np.array([0, 0, 1.])
# surfaces: (name, point, normal, n_after)  n_before is previous n_after
S = []
def add(name, z, n_after, nrm=z0, off=0.0):
    S.append((name, np.array([0, 0, z]) + off*nrm, nrm, n_after))
add('Win S1', 0.0, nS); add('Win S2', 2.0, 1.0)
add('F4 S1', 3.63, nI); add('F4 S2', 5.23, 1.0)
add('F3 S1', 6.51, nI, nt); add('F3 S2', 6.51, 1.0, nt, 1.6)
add('F2 S1', 38.90, nI); add('F2 S2', 40.50, 1.0)
add('F1 S1', 41.30, nI); add('F1 S2', 42.90, 1.0)
add('Detector', 45.34, 1.0)
N = len(S); nbefore = [1.0] + [s[3] for s in S[:-1]]
def isect(p, d, s):
    _, q, nrm, _ = s; tt = np.dot(q - p, nrm) / np.dot(d, nrm); return p + tt*d
def refract(d, nrm, n1, n2):
    if np.dot(d, nrm) < 0: nrm = -nrm
    c = np.dot(d, nrm); r = n1/n2; k = 1 - r*r*(1 - c*c)
    return r*d + (np.sqrt(k) - r*c)*nrm
def reflect(d, nrm): return d - 2*np.dot(d, nrm)*nrm
def trace(p, d, path):
    # path: list of (surface index, 'T' or 'R'); medium index tracked
    n = 1.0
    for i, a in path:
        p = isect(p, d, S[i]); nrm = S[i][2]
        if a == 'T':
            n2 = S[i][3] if d[2] > 0 else nbefore[i]
            d = refract(d, nrm, n, n2); n = n2
        else: d = reflect(d, nrm)
    return p
F_NUM = float(__import__("sys").argv[1]) if len(__import__("sys").argv) > 1 else 36.0   # geometric f/# of the lab beam
def rays(zf, F=None, nr=6):
    F = F or F_NUM
    out = []
    for r in np.linspace(0, 1, nr)[1:]:
        for a in np.linspace(0, 2*np.pi, 12, endpoint=False):
            h = r * (zf + 10)/(2*F); p = np.array([h*np.cos(a), h*np.sin(a), -10.])
            d = np.array([0, 0, zf]) - p; out.append((p, d/np.linalg.norm(d)))
    return out + [(np.array([0, 0, -10.]), z0.copy())]
main = [(i, 'T') for i in range(N)]
def spot(path, zf):
    return np.array([trace(p, d, path) for p, d in rays(zf)])
zf = minimize_scalar(lambda z: spot(main, z)[:, :2].std(0).sum(), bounds=(30, 50), method='bounded').x
c0 = spot(main, zf)[:, :2].mean(0)
print('main focus OK, rms um', spot(main, zf)[:, :2].std(0)*1e3)
px = 0.024; res = []
for i, j in itertools.combinations(range(N), 2):
    path = [(k, 'T') for k in range(j)] + [(j, 'R')] + [(k, 'T') for k in range(j-1, i, -1)] + [(i, 'R')] + [(k, 'T') for k in range(i+1, N)]
    sp = spot(path, zf)[:, :2]; c = sp.mean(0) - c0
    diam = 2*np.max(np.linalg.norm(sp - sp.mean(0), axis=1))
    res.append((S[i][0], S[j][0], c[0]/px, c[1]/px, diam/px))
print('%-9s %-9s %7s %7s %7s' % ('refl 2', 'refl 1', 'dX px', 'dY px', 'diam px'))
for r in sorted(res, key=lambda r: abs(r[3])): print('%-9s %-9s %7.1f %7.1f %7.1f' % r)
