"""VIB-002: record N spot cubes, each with the accelerometers over the whole recording window.

Camera commands sent: ONLY the cube recordings (fl.record_cube, inside fl.camera_session). No setup, no AVR, no PT
frequency. Run it only after M. Bonaglia's OK for this recording.

Differences from 20261217_spot/analysis/rec_offon.py:
  - the accelerometer is read AFTER each cube, for the whole record_cube window + 10 s (the WebDAQ job keeps the last
    minutes; on 17 Dec a 10 s read started 5 s after the command and covered the cube only in part);
  - if the WebDAQ job restarted during the cube (vibspec rotates it), the longest available stretch is saved and
    the shortfall is logged;
  - the first cube is checked on its CCF header: ESO DET READOUT MODE must be globalresetcds, else stop.

usage: python rec_spot_accel.py RUN_DIR LABEL [--n 3] [--frames 4096] [--note "..."]
  -> RUN_DIR/raw/LABEL_NN.fits, RUN_DIR/raw/accel_LABEL_NN.csv, RUN_DIR/state_log.csv
then: python spot_vs_accel.py RUN_DIR
"""
import argparse, datetime as dt, os, re, subprocess, time
import fredalab as fl                             # run with the freda-lab venv (PYTHONPATH=freda-lab)
VIB = 'C:/Users/marco/git/freda_vib'               # read-only WebDAQ access, run with miniforge (requests, scipy)
VIB_PY = 'C:/Users/marco/miniforge3/python.exe'

K = ['pt_frequency', 'pt_vibration_cfg', 'pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl', 'acq_lost_frames']


def log(path, ev, note=''):
    v = {k: r.value for k, r in fl.read_oldb(K).items()}
    s = ','.join([dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), ev] + [str(v[k]) for k in K]
                 + [str(note).replace(',', ';').replace('\n', ' ')])
    new = not os.path.exists(path)
    with open(path, 'a') as f:
        if new:
            f.write('utc,event,' + ','.join(K) + ',note\n')
        f.write(s + '\n')
    print(s, flush=True)
    return v


def _live(seconds, out):
    r = subprocess.run([VIB_PY, 'freda_frame.py', 'live', '--seconds', f'{seconds:.1f}', '--out', out],
                       cwd=VIB, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def read_accel(seconds, out):
    """Last `seconds` of the WebDAQ job; if the job is shorter (restarted), the longest available stretch."""
    rc, txt = _live(seconds, out)
    if rc == 0:
        return f'{seconds:.0f} s'
    m = re.search(r'only ([\d.]+) s', txt)
    if not m or float(m.group(1)) < 6:
        return 'FAILED: ' + txt.strip().splitlines()[-1] if txt.strip() else 'FAILED'
    s2 = float(m.group(1)) - 1.0
    rc, txt = _live(s2, out)
    return f'SHORT: {s2:.0f} of {seconds:.0f} s (job restarted during the cube)' if rc == 0 else 'FAILED: ' + txt[-200:]


def check_cds(path):
    from astropy.io import fits
    h = fits.getheader(path)
    return h.get('ESO DET READOUT MODE'), h.get('FREDA SETUP EXPO TIME')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run'); ap.add_argument('label')
    ap.add_argument('--n', type=int, default=3); ap.add_argument('--frames', type=int, default=4096)
    ap.add_argument('--note', default='')
    a = ap.parse_args()
    raw = os.path.join(a.run, 'raw'); os.makedirs(raw, exist_ok=True); LOG = os.path.join(a.run, 'state_log.csv')
    assert fl.lock_info() is None, f'camera locked: {fl.lock_info()}'
    fl.check_acquiring()
    v = log(LOG, 'start', a.note)
    assert abs(float(v['temp_cryostat_ptctrl']) - 80) < .1, 'PT controller not at 80 K'
    with fl.camera_session(f'VIB-002 spot vs accelerometer: {a.label}'):
        for i in range(a.n):
            nm = f'{a.label}_{i:02d}'
            fits_path = os.path.join(raw, nm + '.fits')
            if os.path.exists(fits_path):
                raise SystemExit(f'{fits_path} exists: never overwrite raw/')
            t0 = time.time(); log(LOG, 'cube_start', nm)
            fl.record_cube(None, a.frames, timeout_ms=180000, local_path=fits_path, keep_local=True)
            el = time.time() - t0
            r = read_accel(el + 10, os.path.join(raw, f'accel_{nm}.csv'))
            log(LOG, 'cube_end', f'{nm} record {el:.0f} s; accel {r}')
            if i == 0:
                mode, expo = check_cds(fits_path)
                log(LOG, 'readout_check', f'{nm} mode {mode} setup expo {expo}')
                if mode != 'globalresetcds':
                    raise SystemExit(f'cube {nm} is {mode}, not CDS: stopped')
    log(LOG, 'end', f'lock {fl.lock_info()} status {fl.status()}')
