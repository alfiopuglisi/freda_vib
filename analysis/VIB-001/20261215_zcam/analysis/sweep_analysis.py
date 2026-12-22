"""VIB-001 PT frequency sweep, 2026-12-15 (single-axis on the case along +Z_F, triaxial on the bench).
States from state_log.csv (ptfreq_set / avr_on / avr_off events); each state uses its last USE_MIN minutes.
Per state: band rms 1-1280 Hz, lines at k*f (k=1..6, +-0.75 Hz), displacement from the lines
(a_k / (2 pi k f)^2), and PT telemetry. Reference states at 47 Hz from the same morning are added.
  python sweep_analysis.py <run_dir>   -> sweep_states.csv, sweep_lines.csv, sweep_summary.png"""
import sys, os, glob, numpy as np, pandas as pd
from scipy.signal import welch
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

RUN = sys.argv[1]; OUT = os.path.dirname(os.path.abspath(__file__)); FS = 2560; USE_MIN = 5
GUARD = 20   # s cut before each logged event: the AVR switch starts 1-6 s before its logged confirmation (review 16 Dec)
AX = ['camera_Z_F_ms2', 'X_F_ms2', 'Y_F_ms2', 'Z_F_ms2']
ts = lambda s: pd.Timestamp(s).timestamp()

log = pd.read_csv(os.path.join(RUN, 'state_log.csv'), header=None, on_bad_lines='skip',
                  names=['utc', 'event', 'f', 'avr', 'cfg', 'rms', 'power', 'note'])
ev = log[log.event.isin(['ptfreq_set', 'avr_on', 'avr_off', 'sweep_end'])]
ev = ev[ev.utc >= '2026-12-15T13:25']
states, cur_f, cur_a, t_prev = [], None, None, None
for _, r in ev.iterrows():          # a new state starts at every frequency change or AVR switch (whoever sent it)
    t = ts(r.utc)
    if t_prev is not None and cur_a is not None:
        states.append((cur_f, cur_a, t_prev, t))
    if r.event == 'ptfreq_set': cur_f = float(r.f)
    elif r.event in ('avr_on', 'avr_off'): cur_a = r.event[4:]; cur_f = float(r.f) if cur_f is None else cur_f
    t_prev = t
if ev.iloc[-1].event in ('avr_on', 'avr_off', 'ptfreq_set') and cur_a is not None:   # state still running
    states.append((cur_f, cur_a, t_prev, pd.Timestamp.now(tz='UTC').timestamp() - 30))
REF = [(47.0, 'on', '2026-12-15T11:29:00Z', '2026-12-15T11:59:45Z'), (47.0, 'off', '2026-12-15T12:02:00Z', '2026-12-15T12:19:45Z'),
       (47.0, 'on', '2026-12-15T12:22:00Z', '2026-12-15T12:37:45Z')]
states = [(f, a, ts(s), ts(e)) for f, a, s, e in REF] + states

files = sorted(glob.glob(os.path.join(RUN, 'raw', '*.csv')))
t0 = min(s[2] for s in states) - 60
keep = []
for fn in files:
    d = pd.read_csv(fn, dtype=str, on_bad_lines='skip').apply(pd.to_numeric, errors='coerce').dropna()
    d = d[d.t_unix_s >= t0]
    if len(d): keep.append(d)
acc = pd.concat(keep).sort_values('t_unix_s').drop_duplicates('t_unix_s')
tel = pd.concat(pd.read_csv(f) for f in glob.glob(os.path.join(RUN, 'telemetry', '*.csv')))
tel = tel[tel.name.isin(['pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl'])].copy()
tel['t'] = pd.to_datetime(tel.read_utc, utc=True).astype('int64') / 1e9
tel['value'] = pd.to_numeric(tel.value, errors='coerce')

rows, lines = [], []
for f0, avr, s, e in states:
    if e - s < 3 * 60: continue
    e = e - GUARD
    a0 = max(s + 30, e - USE_MIN * 60)
    seg = acc[(acc.t_unix_s >= a0) & (acc.t_unix_s < e)]
    if len(seg) < FS * 60: continue
    r = {'pt_Hz': f0, 'avr': avr, 'start_utc': pd.Timestamp(s, unit='s', tz='UTC').strftime('%H:%M'), 'used_min': round((e - a0) / 60, 1)}
    for ax in AX:
        x = seg[ax].to_numpy(); f, p = welch(x - x.mean(), FS, nperseg=4 * FS)
        b = (f >= 1) & (f <= 1280); r[f'rms_{ax}'] = np.sqrt(np.trapezoid(p[b], f[b]))
        disp2 = 0
        for k in range(1, 7):
            m = np.abs(f - k * f0) <= 0.75; a_k = np.sqrt(np.trapezoid(p[m], f[m]))
            lines.append({'pt_Hz': f0, 'avr': avr, 'axis': ax, 'k': k, 'f_Hz': k * f0, 'rms_ms2': a_k})
            disp2 += (a_k / (2 * np.pi * k * f0) ** 2) ** 2
        r[f'disp_um_{ax}'] = 1e6 * np.sqrt(disp2)
    tt = tel[(tel.t >= a0) & (tel.t < e)]
    for k in ('pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl'):
        r[k] = tt[tt.name == k].value.mean()
    rows.append(r)
S = pd.DataFrame(rows); L = pd.DataFrame(lines)
S.to_csv(os.path.join(OUT, 'sweep_states.csv'), index=False); L.to_csv(os.path.join(OUT, 'sweep_lines.csv'), index=False)
G = S.groupby(['pt_Hz', 'avr']).mean(numeric_only=True).reset_index()
pd.set_option('display.width', 200)
print(G[['pt_Hz', 'avr', 'rms_camera_Z_F_ms2', 'disp_um_camera_Z_F_ms2', 'rms_X_F_ms2', 'rms_Y_F_ms2', 'rms_Z_F_ms2', 'disp_um_Z_F_ms2', 'pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl']].round(4).to_string(index=False))
P = L.groupby(['pt_Hz', 'avr', 'axis', 'k']).rms_ms2.mean().unstack('k')
print(P.xs('camera_Z_F_ms2', level='axis').round(4).to_string())
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
for avr, c in (('off', '#2a6fdb'), ('on', '#d9480f')):
    g = G[G.avr == avr]
    ax[0].plot(g.pt_Hz, g.rms_camera_Z_F_ms2, 'o-', c=c, label=f'AVR {avr}')
    ax[1].plot(g.pt_Hz, g.disp_um_camera_Z_F_ms2, 'o-', c=c, label=f'AVR {avr}')
ax[0].set(xlabel='PT frequency [Hz]', ylabel='camera case Z_F, rms 1-1280 Hz [m/s$^2$]', yscale='log')
ax[1].set(xlabel='PT frequency [Hz]', ylabel='camera case Z_F displacement from PT lines [um rms]')
for a in ax: a.grid(alpha=.3); a.legend()
fig.suptitle('VIB-001 PT frequency sweep, 2026-12-15, single-axis on case along +Z_F')
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'sweep_summary.png'), dpi=110)
