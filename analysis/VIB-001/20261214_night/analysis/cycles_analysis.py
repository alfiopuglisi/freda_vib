"""VIB-001 run 20261214_night: AVR off/on cycles at 47 Hz (day 30 min, evening 60 min, night 30 min).

Per state (from state_log.csv): the window starts 2 min after the confirmed switch (AVR transient
excluded) and ends 15 s before the next command. Welch ASD (Hann, 4 s), band RMS 1-1280 Hz, line RMS at
k x 47 Hz (k = 1..6, PSD integrated over +-0.75 Hz around the peak), means of camera telemetry and of the
chiller supply temperature (Condensation Guard log, local time -> UTC). Also 1-min band RMS series for
the whole run. Outputs in this folder: cycles_states.csv, cycles_lines.csv, cycles_minutes.csv,
cycles_psd.npz, cycles_excluded.csv.
Minutes with an abnormal 1-min RMS (any axis > 1.5x the run median for that AVR state, from the 1-min
series of a first pass, cycles_minutes_pass1.csv) are excluded from the state spectra: bumps, handling.

  python cycles_analysis.py [guard_csv]
"""
import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy.signal import welch

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.dirname(HERE)
RUN_ID = 'VIB-001/' + os.path.basename(RUN)
FS = 2560.0
F0 = 47.0
AXES = ['X_F_ms2', 'Y_F_ms2', 'Z_F_ms2', 'camera_Y_F_ms2']
LABEL = {'X_F_ms2': 'bench X_F', 'Y_F_ms2': 'bench Y_F', 'Z_F_ms2': 'bench Z_F (optical axis)',
         'camera_Y_F_ms2': 'camera case Y_F'}
GUARD = sys.argv[1] if len(sys.argv) > 1 else '//192.168.30.92/lauda_data/guard_20261203_104359.csv'
SKIP_S, TAIL_S = 120, 15
NSEG = int(4 * FS)


def states():
    # the free-text note (last column) may contain commas: split on the first 7 only
    with open(os.path.join(RUN, 'state_log.csv')) as fh:
        hdr = fh.readline().strip().split(',')
        log = pd.DataFrame([l.rstrip('\n').split(',', len(hdr) - 1) for l in fh if l.strip()], columns=hdr)
    sw = log[log.event.isin(['avr_on', 'avr_off'])].copy()
    sw['t'] = pd.to_datetime(sw.utc).astype('int64') / 1e9
    end_all = pd.to_datetime(log[log.event == 'avr_cycles_end'].utc).astype('int64').iloc[0] / 1e9 + 3600
    nxt = list(sw.t[1:]) + [end_all]
    out = []
    for i, ((_, r), t1) in enumerate(zip(sw.iterrows(), nxt)):
        dur = (t1 - r.t) / 60
        block = ('pre' if r.t < pd.Timestamp('2026-12-14T12:30Z').timestamp() else
                 'day30' if r.t < pd.Timestamp('2026-12-14T17:59Z').timestamp() else
                 'eve60' if r.t < pd.Timestamp('2026-12-14T23:59Z').timestamp() else
                 'night30' if r.t < pd.Timestamp('2026-12-15T05:59Z').timestamp() else 'post')
        out.append(dict(state=f's{i:02d}', avr='on' if r.event == 'avr_on' else 'off', block=block,
                        t_switch=r.t, a=r.t + SKIP_S, b=t1 - TAIL_S, nominal_min=round(dur)))
    return pd.DataFrame(out)


def line_rms(f, p, fc, half=0.75):
    df = f[1] - f[0]
    s = (f > fc - 1) & (f < fc + 1)
    fp = f[s][np.argmax(p[s])]
    w = (f >= fp - half) & (f <= fp + half)
    return fp, np.sqrt(p[w].sum() * df)


def exclusions(st):
    """Abnormal minutes from the first-pass 1-min RMS series."""
    path = os.path.join(HERE, 'cycles_minutes_pass1.csv')
    if not os.path.exists(path):
        return pd.DataFrame(columns=['t_min', 'avr', 'axes'])
    M = pd.read_csv(path)
    M['avr'] = None
    for _, s in st.iterrows():
        M.loc[(M.t_min + 60 > s.a) & (M.t_min < s.b), 'avr'] = s.avr
    M = M.dropna(subset=['avr'])
    out = []
    for avr, g in M.groupby('avr'):
        med = g[AXES].median()
        for _, r in g.iterrows():
            bad = [ax for ax in AXES if r[ax] > 1.5 * med[ax]]
            if bad:
                out.append(dict(t_min=int(r.t_min), avr=avr, axes=' '.join(bad),
                                **{ax: r[ax] for ax in AXES}))
    return pd.DataFrame(out)


def runs(mask):
    """(start, stop) index pairs of the contiguous True runs of a boolean array."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1))


def main():
    st = states()
    st = st[st.block != 'post'].reset_index(drop=True)
    X = exclusions(st)
    X.to_csv(os.path.join(HERE, 'cycles_excluded.csv'), index=False)
    xmin = set(X.t_min) if len(X) else set()
    print(f'{len(X)} abnormal minutes excluded', flush=True)
    acc = {s: {ax: None for ax in AXES} for s in st.state}
    nseg = {s: 0 for s in st.state}
    minutes = []
    files = sorted(glob.glob(os.path.join(RUN, 'raw', '*.csv')))
    for k, fpath in enumerate(files):
        try:
            d = pd.read_csv(fpath, dtype=np.float64)
        except ValueError:                       # a corrupted row: coerce and drop it, keep a count
            d = pd.read_csv(fpath, dtype=str, on_bad_lines='skip').apply(pd.to_numeric, errors='coerce')
            bad = int(d.isna().any(axis=1).sum())
            d = d.dropna().sort_values('t_unix_s')
            print(f'  {os.path.basename(fpath)}: {bad} corrupted row(s) dropped', flush=True)
        if len(d) < NSEG:
            continue
        t = d.t_unix_s.to_numpy()
        # 1-min band RMS (mean removed per minute)
        m = (t // 60).astype(np.int64)
        for mm in np.unique(m):
            sel = m == mm
            if sel.sum() < 0.8 * 60 * FS:
                continue
            row = {'t_min': mm * 60}
            for ax in AXES:
                x = d[ax].to_numpy()[sel]
                row[ax] = np.sqrt(np.mean((x - x.mean()) ** 2))
            minutes.append(row)
        # Welch per state, weighted by number of segments
        for _, s in st.iterrows():
            sel = (t >= s.a) & (t < s.b) & ~np.isin((t // 60).astype(np.int64) * 60, list(xmin))
            for i0, i1 in runs(sel):
                n = i1 - i0
                if n < NSEG:
                    continue
                ns = n // (NSEG // 2) - 1
                for ax in AXES:
                    f, p = welch(d[ax].to_numpy()[i0:i1], fs=FS, nperseg=NSEG, window='hann', detrend='constant')
                    acc[s.state][ax] = p * ns if acc[s.state][ax] is None else acc[s.state][ax] + p * ns
                nseg[s.state] += ns
        print(f'{k + 1}/{len(files)} {os.path.basename(fpath)}', flush=True)

    # telemetry
    tel = pd.concat([pd.read_csv(p) for p in sorted(glob.glob(os.path.join(RUN, 'telemetry', '*.csv')))])
    tel['t'] = pd.to_datetime(tel.read_utc).astype('int64') / 1e9
    tel['value'] = pd.to_numeric(tel.value, errors='coerce')
    g = pd.read_csv(GUARD)
    g['t'] = (pd.to_datetime(g.time).dt.tz_localize('Europe/Rome').dt.tz_convert('UTC')).astype('int64') / 1e9

    rows, lines, psd = [], [], {}
    band = (f >= 1) & (f <= 1280)
    for _, s in st.iterrows():
        if nseg[s.state] == 0:
            continue
        r = dict(state=s.state, avr=s.avr, block=s.block,
                 start_utc=pd.Timestamp(s.t_switch, unit='s').strftime('%Y-%m-%dT%H:%M:%SZ'),
                 used_min=round(nseg[s.state] * 2 / 60, 1))
        for ax in AXES:
            p = acc[s.state][ax] / nseg[s.state]
            psd[f'{s.state}|{ax}'] = p
            r[f'rms_{ax}'] = np.sqrt(p[band].sum() * (f[1] - f[0]))
            for kk in range(1, 7):
                fp, a = line_rms(f, p, kk * F0)
                lines.append(dict(state=s.state, avr=s.avr, block=s.block, axis=ax, k=kk, f_Hz=fp, rms_ms2=a))
        w = tel[(tel.t >= s.a) & (tel.t < s.b)]
        for nm in ['pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl', 'temp_cryostat_diode', 'temp_water']:
            v = w[w.name == nm].value
            r[f'{nm}_mean'], r[f'{nm}_std'] = v.mean(), v.std()
        gw = g[(g.t >= s.a) & (g.t < s.b)]
        r['chiller_pv_mean'], r['chiller_pv_min'], r['chiller_pv_max'] = gw.pv.mean(), gw.pv.min(), gw.pv.max()
        r['room_T_mean'] = gw.T1.mean()
        rows.append(r)
    S = pd.DataFrame(rows)
    L = pd.DataFrame(lines)
    M = pd.DataFrame(minutes).groupby('t_min').mean().reset_index()
    S.to_csv(os.path.join(HERE, 'cycles_states.csv'), index=False)
    L.to_csv(os.path.join(HERE, 'cycles_lines.csv'), index=False)
    M.to_csv(os.path.join(HERE, 'cycles_minutes.csv'), index=False)
    np.savez_compressed(os.path.join(HERE, 'cycles_psd.npz'), f=f, **{k: v for k, v in psd.items()})
    print(S[['state', 'avr', 'block', 'start_utc', 'used_min', 'rms_camera_Y_F_ms2', 'rms_Z_F_ms2',
             'pt_vibration_rms_mean', 'chiller_pv_mean']].round(4).to_string())


if __name__ == '__main__':
    main()
