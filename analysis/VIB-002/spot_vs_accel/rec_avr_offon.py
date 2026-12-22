"""VIB-002: spot vs accelerometer at the present PT frequency, AVR on -> off -> on, 3 cubes per state, each with the
accelerometer over the whole recording (rec_spot_accel.py functions).
Camera commands: the cube recordings and `exec ptvib stop|start` (fl.avr). The AVR is always set back on at the end.
Run on 2026-12-22 while M. Bonaglia was away (~1 h): "fai prove e cerca di continuare con ... vibrazioni accelerometro
vs sorgente ottica".
usage: python rec_avr_offon.py RUN_DIR [--n 3] [--settle 120]"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fredalab as fl
from rec_spot_accel import log, read_accel


def cubes(raw, LOG, lab, n, frames):
    for i in range(n):
        nm = f'{lab}_{i:02d}'; fp = os.path.join(raw, nm + '.fits')
        if os.path.exists(fp):
            raise SystemExit(f'{fp} exists: never overwrite raw/')
        v = log(LOG, 'cube_start', nm)
        if abs(float(v['temp_cryostat_ptctrl']) - 80) > .1:
            raise RuntimeError('PT controller outside 80 +- 0.1 K')
        t0 = time.time()
        fl.record_cube(None, frames, timeout_ms=180000, local_path=fp, keep_local=True)
        el = time.time() - t0
        log(LOG, 'cube_end', f'{nm} record {el:.0f} s; accel {read_accel(el + 10, os.path.join(raw, f"accel_{nm}.csv"))}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('run'); ap.add_argument('--n', type=int, default=3)
    ap.add_argument('--settle', type=float, default=120); ap.add_argument('--frames', type=int, default=4096)
    a = ap.parse_args()
    raw = os.path.join(a.run, 'raw'); os.makedirs(raw, exist_ok=True); LOG = os.path.join(a.run, 'state_log.csv')
    assert fl.lock_info() is None, fl.lock_info()
    fl.check_acquiring()
    v = log(LOG, 'seq_start', 'AVR on/off/on sequence, operator away')
    assert v['pt_vibration_cfg'] == 'start' and abs(float(v['temp_cryostat_ptctrl']) - 80) < .1
    with fl.camera_session('VIB-002 spot vs accelerometer: AVR on/off/on'):
        try:
            cubes(raw, LOG, 'avron', a.n, a.frames)
            r = fl.avr(False); log(LOG, 'avr_off', r); assert r['confirmed']
            time.sleep(a.settle); cubes(raw, LOG, 'avroff', a.n, a.frames)
        finally:
            r = fl.avr(True); log(LOG, 'avr_on', r)
        assert r['confirmed']
        time.sleep(a.settle); cubes(raw, LOG, 'avron2', a.n, a.frames)
    log(LOG, 'seq_end', f'lock {fl.lock_info()} status {fl.status()}')
