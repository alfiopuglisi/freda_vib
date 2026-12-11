"""Accelerometer data in the FREDA interface coordinate system.

FREDA frame (ESO CAD-146118 rev 2.1 "FREDA Camera Design Volume", [AD4] of the FREDA technical requirements,
REQ-FRE-039):
  origin  point A, centre of the detector image surface (50 +/- 0.5 mm behind the camera front surface);
  Z_F     optical axis, positive along the light (from the entrance window into the camera);
  Y_F     vertical, normal to the bottom mounting plate, positive up;
  X_F     horizontal in the detector plane; right-handed (X_F x Y_F = Z_F): positive to the left for an observer in
          front of the window looking into the camera.
REQ-FRE-033 limits the vibration of the detector w.r.t. the front flange along X_F and Y_F (< 1 um rms each): these
are the image-motion axes, Z_F is focus.

Arcetri lab layout (checked 2026-12-11):
  triaxial on the bench in front of the camera:  x -> Z_F, y -> X_F, z -> Y_F, x arrow towards the camera;
  single-axis on top of the camera case (M5 stud), vertical -> Y_F.
The triaxial is right-handed, so with z = +Y_F the signs of x and y are tied: x = s Z_F, y = s X_F, with
s = BENCH_X_SIGN (+1: x arrow towards the camera). Amplitude spectra do not depend on s; signed samples, phases and
cross-spectra do. Re-check s whenever the sensor is moved.

Use:
  python freda_frame.py convert D:\\freda_vib_data\\20261211\\raw_*.csv --out D:\\freda_vib_frame
      raw_*.csv (t_unix_s, ax/ay/az_ms2, camera_ms2) and spectrum_*.csv (x/y/z/total_ms2, camera_ms2) from the
      Save data checkbox -> same files with FREDA columns (X_F_ms2, Y_F_ms2, Z_F_ms2, camera_Y_F_ms2).
  python freda_frame.py live --seconds 10 [--out file.csv]
      reads the last seconds of the running WebDAQ job, read only (GET requests only: it never starts, stops or
      changes the job, so it can run next to vibspec), prints RMS and main lines per FREDA axis.
  from freda_frame import load_raw;  d = load_raw('D:/freda_vib_data/20261211/raw_*.csv')   # dict of arrays
"""
import argparse
import glob
import os
import re
import time

import numpy as np

G = 9.80665                       # m/s^2 per g (WebDAQ channels are in g)
BENCH_X_SIGN = +1                 # +1: triaxial x arrow points towards the camera (checked 2026-12-11)
SENSOR_TO_FREDA = {'x': 'Z_F', 'y': 'X_F', 'z': 'Y_F'}   # triaxial axis -> FREDA axis (signs in matrix())
CAMERA_AXIS = 'Y_F'               # single-axis: FREDA axis its +direction (base -> top) points to; '-Z_F' etc.
                                  # on top of the case: Y_F; on the back face (top pointing back): Z_F
CAMERA_NAMES = ('camera', 'chiller')   # name of the single-axis channel (it was called "chiller" before)


def matrix(sign=BENCH_X_SIGN):
    """3x3 rotation, rows (X_F, Y_F, Z_F), columns (sensor x, y, z): v_freda = M @ v_sensor."""
    if sign not in (1, -1):
        raise ValueError('sign must be +1 or -1')
    return np.array([[0, sign, 0], [0, 0, 1], [sign, 0, 0]], float)


def to_freda(xyz, sign=BENCH_X_SIGN):
    """(n, 3) samples in sensor x, y, z -> (n, 3) in X_F, Y_F, Z_F (same unit)."""
    return np.asarray(xyz, float) @ matrix(sign).T


def convert_columns(names, data, sign=BENCH_X_SIGN, camera_axis=CAMERA_AXIS):
    """Rename/rotate the columns of a vibspec CSV. Returns (new names, new data).
    raw:      ax/ay/az_<u> (signed samples, rotated as a vector) -> X_F/Y_F/Z_F_<u>
    spectrum: x/y/z_<u>, psdx/psdy/psdz_<u> (amplitudes: permuted, the sign does not apply) -> X_F_<u>, psdX_F_<u>
    single-axis channel (camera, chiller) -> camera_<axis>_<u> (camera_axis, e.g. 'Y_F' or '-Z_F': the sign flips
    raw samples only); other columns (time, f_Hz, total) unchanged."""
    cam_sign, cam_axis = (-1, camera_axis[1:]) if camera_axis.startswith('-') else (1, camera_axis)
    if cam_axis not in ('X_F', 'Y_F', 'Z_F'):
        raise ValueError(f'camera_axis must be [-]X_F, Y_F or Z_F, got {camera_axis!r}')
    cam_cols = []
    data = np.asarray(data, float)
    names = list(names)
    out_names, out = list(names), data.copy()
    raw = {}
    for i, n in enumerate(names):
        m = re.fullmatch(r'a([xyz])_(.+)', n)
        if m:
            raw.setdefault(m.group(2), {})[m.group(1)] = i
            continue
        m = re.fullmatch(r'(psd)?([xyz])_(.+)', n)
        if m:
            out_names[i] = f'{m.group(1) or ""}{SENSOR_TO_FREDA[m.group(2)]}_{m.group(3)}'
            continue
        m = re.fullmatch(r'(psd)?(%s)_(.+)' % '|'.join(CAMERA_NAMES), n)
        if m:
            out_names[i] = f'{m.group(1) or ""}camera_{cam_axis}_{m.group(3)}'
            cam_cols.append(i)
    for unit, idx in raw.items():
        if set(idx) != {'x', 'y', 'z'}:
            raise ValueError(f'raw columns for unit {unit}: need ax, ay, az, got {sorted(idx)}')
        cols = [idx['x'], idx['y'], idx['z']]
        out[:, cols] = to_freda(data[:, cols], sign)
        for c, ax in zip(cols, ('X_F', 'Y_F', 'Z_F')):
            out_names[c] = f'{ax}_{unit}'
    if raw and cam_sign < 0:                       # signed samples only, not spectrum amplitudes
        out[:, cam_cols] *= -1
    return out_names, out


def read_csv(path):
    with open(path) as f:
        names = f.readline().strip().split(',')
    try:
        import pandas as pd
        data = pd.read_csv(path, dtype=np.float64).to_numpy()
    except ImportError:
        data = np.loadtxt(path, delimiter=',', skiprows=1, ndmin=2)
    return names, data


def write_csv(path, names, data):
    fmt = ['%.6f' if n.startswith('t_') else '%.6g' for n in names]
    np.savetxt(path, data, delimiter=',', header=','.join(names), comments='', fmt=fmt)


def convert_file(path, out_dir, sign=BENCH_X_SIGN, camera_axis=CAMERA_AXIS):
    names, data = read_csv(path)
    names, data = convert_columns(names, data, sign, camera_axis)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, os.path.basename(path).replace('.csv', '_freda.csv'))
    write_csv(out, names, data)
    return out


def _paths(paths):
    if isinstance(paths, str):
        paths = [paths]
    out = []
    for p in paths:
        out += sorted(glob.glob(p)) if any(c in p for c in '*?[') else [p]
    return out


def load_raw(paths, sign=BENCH_X_SIGN, t0=None, t1=None, camera_axis=CAMERA_AXIS):
    """Raw vibspec CSV files (glob or list) -> dict name -> array, in the FREDA frame, sorted by time, optionally cut
    to t0 <= t_unix_s < t1. Keys: t_unix_s, X_F_ms2, Y_F_ms2, Z_F_ms2 and camera_Y_F_ms2 if present."""
    parts, names = [], None
    for p in _paths(paths):
        n, d = convert_columns(*read_csv(p), sign=sign, camera_axis=camera_axis)
        if names is None:
            names = n
        elif n != names:
            d = np.column_stack([d[:, n.index(k)] if k in n else np.full(len(d), np.nan) for k in names])
        parts.append(d)
    if not parts:
        raise FileNotFoundError(f'no files: {paths}')
    d = np.concatenate(parts)
    t = d[:, names.index('t_unix_s')]
    keep = np.ones(len(t), bool)
    if t0 is not None:
        keep &= t >= t0
    if t1 is not None:
        keep &= t < t1
    d = d[keep][np.argsort(t[keep], kind='stable')]
    return {n: d[:, i] for i, n in enumerate(names)}


def live(daq, seconds, sign=BENCH_X_SIGN, margin_s=0.5, camera_axis=CAMERA_AXIS):
    """Last `seconds` of the running job, read only. daq: webdaq.WebDAQ. Returns dict like load_raw (m/s^2), with
    t_unix_s from the job start time and the sample index (accurate to ~1 s in absolute terms)."""
    st = daq.status()
    fs, n_tot = float(st['sampleRate']), int(st['samplesAcquired'])
    desc = daq.job_descriptor()
    chans = sorted(desc['channels'], key=lambda c: c['number'])
    nch = len(chans)
    n = int(round(seconds * fs))
    start = n_tot - n - int(margin_s * fs)        # keep away from the last samples, still being written
    if start < 0:
        raise RuntimeError(f'the job has only {n_tot / fs:.1f} s of data (it restarts every few minutes)')
    rows = []
    got = 0
    for _ in range(100):
        a = daq.samples(start + got, n - got, nch)
        if len(a) == 0:
            break
        rows.append(a)
        got += len(a)
        if got >= n:
            break
    if got < n:
        raise RuntimeError(f'got {got} of {n} samples (job restarted during the read?)')
    a = np.concatenate(rows)[:n] * G
    t = st['startInfo']['epochTime'] + (start + np.arange(n)) / fs
    names = ['t_unix_s']
    for c in chans:
        nm = c['name']
        names.append({'board_x': 'ax', 'board_y': 'ay', 'board_z': 'az'}.get(nm, nm) + '_ms2')
    names, d = convert_columns(names, np.column_stack([t, a]), sign, camera_axis)
    return {k: d[:, i] for i, k in enumerate(names)}


def summary(d, fs, fmin=1.0, n_lines=5):
    """Text summary: RMS fmin..fs/2 and the strongest lines (rms amplitude) of every FREDA column."""
    from scipy import signal
    lines = []
    for k, v in d.items():
        if k == 't_unix_s' or np.all(np.isnan(v)):
            continue
        f, p = signal.welch(v - v.mean(), fs, nperseg=int(fs))
        df = f[1] - f[0]
        rms = np.sqrt(p[f >= fmin].sum() * df)
        peaks = []
        for j in np.argsort(p)[::-1]:
            if f[j] < 5 or any(abs(f[j] - q) < 3 for q, _ in peaks):
                continue
            peaks.append((f[j], np.sqrt(p[max(j - 1, 0):j + 2].sum() * df)))
            if len(peaks) == n_lines:
                break
        lines.append(f'{k:16s} rms {rms:.4f} | ' + ', '.join(f'{q:.0f} Hz {a:.4f}' for q, a in peaks))
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Accelerometer data in the FREDA frame (see module docstring)')
    ap.add_argument('--sign', type=int, default=BENCH_X_SIGN, choices=(1, -1),
                    help='+1 if the triaxial x arrow points towards the camera')
    ap.add_argument('--camera-axis', default=CAMERA_AXIS,
                    help='FREDA axis of the single-axis sensor (+ = base to top): Y_F on top of the case, Z_F on the back face')
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('convert', help='convert vibspec raw/spectrum CSV files')
    c.add_argument('files', nargs='+')
    c.add_argument('--out', required=True, help='output folder (inputs are never modified)')
    lv = sub.add_parser('live', help='read the last seconds from the WebDAQ (read only)')
    lv.add_argument('--host', default='192.168.30.61')
    lv.add_argument('--job', default='freda')
    lv.add_argument('--seconds', type=float, default=10)
    lv.add_argument('--out', help='also save the samples to this CSV')
    a = ap.parse_args(argv)
    if a.cmd == 'convert':
        for p in _paths(a.files):
            print(convert_file(p, a.out, a.sign, a.camera_axis))
    else:
        from webdaq import WebDAQ
        d = live(WebDAQ(a.host, a.job), a.seconds, a.sign, camera_axis=a.camera_axis)
        t = d['t_unix_s']
        fs = (len(t) - 1) / (t[-1] - t[0])        # not 1/diff: float64 at 1.8e9 s resolves only ~0.2 us
        print(time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(d['t_unix_s'][0])),
              f'{a.seconds:g} s at {fs:.0f} Hz, m/s^2 (line amplitudes rms)')
        print(summary(d, fs))
        if a.out:
            write_csv(a.out, list(d), np.column_stack(list(d.values())))


if __name__ == '__main__':
    main()
