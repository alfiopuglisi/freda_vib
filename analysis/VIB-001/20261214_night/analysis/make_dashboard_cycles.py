"""JSON datasets of the 20261214_night AVR cycles for the VIB-001 dashboard (rows + meta with this code)."""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'dashboard')
CODE = open(os.path.abspath(__file__), encoding='utf-8').read()
AXES = ['X_F_ms2', 'Y_F_ms2', 'Z_F_ms2', 'camera_Y_F_ms2']
os.makedirs(OUT, exist_ok=True)


def clean(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 6)
    if isinstance(v, np.integer):
        return int(v)
    return v


def save(name, df, note):
    rows = [{k: clean(v) for k, v in r.items()} for r in df.to_dict('records')]
    meta = {'run': 'VIB-001/20261214_night', 'note': note,
            'inputs': ['cycles_states.csv', 'cycles_lines.csv', 'cycles_minutes.csv', 'cycles_psd.npz',
                       'cycles_excluded.csv (from cycles_analysis.py)'], 'code': CODE}
    json.dump({'rows': rows, 'meta': meta}, open(os.path.join(OUT, name + '.json'), 'w'), separators=(',', ':'))
    print(name, len(rows))


S = pd.read_csv(os.path.join(HERE, 'cycles_states.csv'))
L = pd.read_csv(os.path.join(HERE, 'cycles_lines.csv'))
M = pd.read_csv(os.path.join(HERE, 'cycles_minutes.csv'))
X = pd.read_csv(os.path.join(HERE, 'cycles_excluded.csv'))
Z = np.load(os.path.join(HERE, 'cycles_psd.npz'))
f = Z['f']

save('cyc_states', S, 'One row per AVR state; window = switch + 2 min to next command - 15 s, abnormal minutes excluded.')
L['key'] = L.state + '|' + L.axis + '|' + L.k.astype(str)
save('cyc_lines', L, 'Line RMS at k x 47 Hz per state and axis (PSD integrated over +-0.75 Hz).')

# 1-min series with AVR state
M['avr'] = None
for _, s in S.iterrows():
    t0 = pd.Timestamp(s.start_utc).timestamp()
    M.loc[M.t_min >= t0, 'avr'] = s.avr
M['utc'] = pd.to_datetime(M.t_min, unit='s').dt.strftime('%Y-%m-%dT%H:%M:%SZ')
M['excluded'] = M.t_min.isin(X.t_min)
save('cyc_minutes', M[['utc', 'avr', 'excluded'] + AXES], '1-min RMS (mean removed) of each axis over the whole run.')

# mean ASD per block and AVR state, 20-300 Hz
band = (f >= 20) & (f <= 300)
rows = []
for (blk, avr), g in S[S.block.isin(['day30', 'eve60', 'night30'])].groupby(['block', 'avr']):
    for ax in AXES:
        p = np.mean([Z[f'{s}|{ax}'] for s in g.state], axis=0)
        for fi, pi in zip(f[band], p[band]):
            rows.append(dict(block=blk, avr=avr, axis=ax, f_Hz=fi, asd=np.sqrt(pi)))
save('cyc_spectra', pd.DataFrame(rows), 'Mean PSD over the states of each block and AVR state, as ASD [m/s^2/sqrt(Hz)].')
X['utc'] = pd.to_datetime(X.t_min, unit='s').dt.strftime('%Y-%m-%dT%H:%M:%SZ')
save('cyc_excluded', X, 'Minutes with any axis > 1.5x the run median for that AVR state.')

# chiller cycle vs vibration, per state (1-min RMS vs Lauda supply temperature, abnormal minutes excluded)
GUARD = '//192.168.30.92/lauda_data/guard_20261203_104359.csv'
g = pd.read_csv(GUARD)
g['t'] = (pd.to_datetime(g.time).dt.tz_localize('Europe/Rome').dt.tz_convert('UTC')).astype('int64') / 1e9
Mi = M[~M.excluded].copy()
Mi['pv'] = np.interp(Mi.t_min + 30, g.t, g.pv)
rows = []
for _, s in S[S.block != 'pre'].iterrows():
    t0 = pd.Timestamp(s.start_utc).timestamp()
    w = Mi[(Mi.t_min >= t0 + 120) & (Mi.t_min < t0 + s.used_min * 60 + 100)]
    if len(w) > 8:
        rows.append(dict(state=s.state, avr=s.avr, block=s.block, minutes=len(w), pv_min=w.pv.min(), pv_max=w.pv.max(),
                         r_camera=np.corrcoef(w.pv, w.camera_Y_F_ms2)[0, 1], r_bench_Z=np.corrcoef(w.pv, w.Z_F_ms2)[0, 1],
                         cam_spread_pct=100 * w.camera_Y_F_ms2.std() / w.camera_Y_F_ms2.mean()))
save('cyc_chiller', pd.DataFrame(rows), 'Per state: correlation of 1-min RMS with the chiller supply temperature.')
