"""VIB-001 runs 20261216_triax and 20261216_triax_high (48/49/51/52 Hz): triaxial on the camera case (channels X_F_ms2, Y_F_ms2, Z_F_ms2 = CASE, in the FREDA
frame), single-axis on 1 cm soft foam on the bench (channel camera_Y_F_ms2 = FOAM, noise floor).
Sequence (pt_seq.py): 47 Hz off/on | ramp 47->42 with the AVR left on | 42 Hz on carried over | 42 Hz off, on
(restarted), off 5 min, on (restarted again) | ramp 42->44 | 44 Hz off/on | ramp 44->47 | 47 Hz off/on.

States from state_log.csv (ptfreq_set / avr_on / avr_off / sequence_end). An AVR-on state is 'restarted' if it
began with an avr_on event, 'carried' if it began with a frequency change while the AVR was on.
Per state: last USE_MIN minutes ending GUARD s before the next event (the AVR switch starts 1-6 s before its
logged confirmation); band RMS 1-1280 Hz; PT lines k*f0 (k = 1-6, +-0.75 Hz around k*f0); displacement per line
a_k/(2 pi k f0)^2, quadrature sum; exact frequency of the f0 and 2f0 peaks from a zero-padded FFT of the window;
mean PT telemetry.
  python triax_analysis.py <run_dir>  -> triax_states.csv, triax_lines.csv, triax_summary.png"""
import sys, os, glob, numpy as np, pandas as pd
from scipy.signal import welch
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

RUN = sys.argv[1]; OUT = os.path.dirname(os.path.abspath(__file__))
FS = 2560; USE_MIN = 5; GUARD = 20
CASE = ['X_F_ms2', 'Y_F_ms2', 'Z_F_ms2']; FOAM = 'camera_Y_F_ms2'; AX = CASE + [FOAM]
ts = lambda s: pd.Timestamp(s).timestamp()

rows_ = [l.rstrip('\n').split(',', 7) for l in open(os.path.join(RUN, 'state_log.csv'), encoding='utf-8')][1:]
log = pd.DataFrame([r + [''] * (8 - len(r)) for r in rows_],
                   columns=['utc', 'event', 'ptfrequ_Hz', 'avr', 'ptvibcfg', 'ptvibrms', 'pt_power', 'note'])   # notes contain commas
ev = log[log.event.isin(['ptfreq_set', 'avr_on', 'avr_off', 'sequence_end'])].reset_index(drop=True)
states, f, avr, how, t_prev = [], 47.0, 'on', 'start', None
for _, r in ev.iterrows():
    t = ts(r.utc)
    if t_prev is not None:
        states.append((f, avr, how, t_prev, t))
    if r.event == 'ptfreq_set':
        f = float(r.ptfrequ_Hz); how = 'carried' if avr == 'on' else 'off'
    elif r.event == 'avr_on':
        avr, how = 'on', 'restarted'
    elif r.event == 'avr_off':
        avr, how = 'off', 'off'
    t_prev = t
    if r.event == 'sequence_end':
        break

files = sorted(glob.glob(os.path.join(RUN, 'raw', '*.csv')))
t0 = min(s[3] for s in states) - 60
acc = []
for fn in files:
    d = pd.read_csv(fn, dtype=str, on_bad_lines='skip').apply(pd.to_numeric, errors='coerce').dropna()
    d = d[d.t_unix_s >= t0]
    if len(d):
        acc.append(d)
acc = pd.concat(acc).sort_values('t_unix_s').drop_duplicates('t_unix_s')
tel = pd.concat(pd.read_csv(f) for f in glob.glob(os.path.join(RUN, 'telemetry', '*.csv')))
K = ['pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl', 'temp_cryostat_diode']
tel = tel[tel.name.isin(K)].copy()
tel['t'] = pd.to_datetime(tel.read_utc, utc=True).astype('int64') / 1e9
tel['value'] = pd.to_numeric(tel.value, errors='coerce')


def peak(x, fc, half=0.5):
    """Frequency and amplitude (rms) of the largest peak within fc +- half, from a 16x zero-padded Hann FFT."""
    n = len(x); w = np.hanning(n); N = 16 * n
    X = np.abs(np.fft.rfft((x - x.mean()) * w, N)) * 2 / w.sum() / np.sqrt(2)
    fr = np.fft.rfftfreq(N, 1 / FS); m = np.abs(fr - fc) <= half
    i = np.argmax(X[m]); return fr[m][i], X[m][i]


rows, lines = [], []
for f0, a, h, s, e in states:
    e = e - GUARD
    if e - s < 3 * 60:
        continue
    a0 = max(s + 30, e - USE_MIN * 60)
    seg = acc[(acc.t_unix_s >= a0) & (acc.t_unix_s < e)]
    if len(seg) < FS * 60:
        continue
    r = {'pt_Hz': f0, 'avr': a, 'how': h, 'start_utc': pd.Timestamp(s, unit='s', tz='UTC').strftime('%H:%M:%S'),
         'win_start_utc': pd.Timestamp(a0, unit='s', tz='UTC').strftime('%H:%M:%S'), 'used_min': round((e - a0) / 60, 2),
         'gap_s': round((e - a0) - len(seg) / FS, 1)}
    for ax in AX:
        x = seg[ax].to_numpy()
        fq, p = welch(x - x.mean(), FS, nperseg=4 * FS)
        b = (fq >= 1) & (fq <= 1280); r[f'rms_{ax}'] = np.sqrt(np.trapezoid(p[b], fq[b]))
        d2 = 0
        for k in range(1, 7):
            m = np.abs(fq - k * f0) <= 0.75; ak = np.sqrt(np.trapezoid(p[m], fq[m]))
            lines.append({'pt_Hz': f0, 'avr': a, 'how': h, 'start_utc': r['start_utc'], 'axis': ax, 'k': k, 'rms_ms2': ak,
                          'disp_um': 1e6 * ak / (2 * np.pi * k * f0) ** 2})
            d2 += (ak / (2 * np.pi * k * f0) ** 2) ** 2
        r[f'disp_um_{ax}'] = 1e6 * np.sqrt(d2)
        if ax in CASE:
            r[f'f1_Hz_{ax}'], _ = peak(x, f0)
            r[f'f2_Hz_{ax}'], r[f'a2_ms2_{ax}'] = peak(x, 2 * f0)
    r['disp_um_case_3axis'] = np.sqrt(sum(r[f'disp_um_{ax}'] ** 2 for ax in CASE))
    r['disp_um_case_XY'] = np.sqrt(r['disp_um_X_F_ms2'] ** 2 + r['disp_um_Y_F_ms2'] ** 2)
    r['f2_offset_Hz'] = r['f2_Hz_Y_F_ms2'] - 2 * r['f1_Hz_Y_F_ms2']
    tt = tel[(tel.t >= a0) & (tel.t < e)]
    for k in K:
        r[k] = tt[tt.name == k].value.mean()
    rows.append(r)
S = pd.DataFrame(rows); L = pd.DataFrame(lines)
S.to_csv(os.path.join(OUT, 'triax_states.csv'), index=False); L.to_csv(os.path.join(OUT, 'triax_lines.csv'), index=False)
pd.set_option('display.width', 250)
print(S[['pt_Hz', 'avr', 'how', 'start_utc', 'used_min', 'disp_um_X_F_ms2', 'disp_um_Y_F_ms2', 'disp_um_Z_F_ms2',
         'disp_um_case_3axis', 'disp_um_case_XY', 'rms_Y_F_ms2', 'f2_offset_Hz', 'disp_um_camera_Y_F_ms2',
         'pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl']].round(3).to_string(index=False))

# summary figure: one bar group per state, X/Y/Z displacement; markers for ptvibrms
lab = [f"{r.pt_Hz:.0f} Hz\n{r.avr}" + ('' if r.avr == 'off' else f"\n{r.how}") for r in S.itertuples()]
x = np.arange(len(S)); w = 0.27
fig, ax = plt.subplots(2, 1, figsize=(15, 8.5), sharex=True, gridspec_kw={'height_ratios': [3, 1.3]})
for i, (c, col) in enumerate(zip(CASE, ['#6c8ebf', '#d1495b', '#82b366'])):
    ax[0].bar(x + (i - 1) * w, S[f'disp_um_{c}'], w, color=col, label=c.replace('_ms2', ''))
ax[0].plot(x, S.disp_um_case_3axis, 'k_', ms=22, mew=2, label='3 axes combined')
ax[0].axhline(1, color='k', ls=':', lw=.8)
ax[0].set_ylabel('camera case displacement from PT lines [um rms]'); ax[0].legend(ncol=4, fontsize=9); ax[0].grid(alpha=.3, axis='y')
ax[0].set_title('VIB-001 run 20261216_triax: triaxial on the camera case, FREDA #1 at 80 K, PT frequency and AVR state', fontsize=11)
ax[1].bar(x, S.pt_vibration_rms, .5, color='grey'); ax[1].set_ylabel('ptvibrms'); ax[1].grid(alpha=.3, axis='y')
a2 = ax[1].twinx(); a2.plot(x, S.f2_offset_Hz, 'o', color='#d1495b'); a2.set_ylabel('2f line - 2 x f1 [Hz] (case Y_F)', color='#d1495b')
a2.axhline(0, color='#d1495b', lw=.6)
ax[1].set_xticks(x); ax[1].set_xticklabels(lab, fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'triax_summary.png'), dpi=120)
