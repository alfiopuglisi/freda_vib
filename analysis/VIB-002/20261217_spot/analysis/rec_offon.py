"""AVR off -> 3 cubes -> AVR on -> 3 cubes at the present PT frequency (approved by M. Bonaglia in chat, 2026-12-17).
Only commands: exec ptvib stop|start and the cube recordings. AVR is always set back on at the end."""
import os, time, subprocess, datetime as dt, fredalab as fl
A = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(A, '..', 'raw'); LOG = os.path.join(A, '..', 'state_log.csv')
K = ['pt_frequency', 'pt_vibration_cfg', 'pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl', 'acq_lost_frames']
def log(ev, note=''):
    v = {k: r.value for k, r in fl.read_oldb(K).items()}
    s = ','.join([dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), ev] + [str(v[k]) for k in K] + [str(note).replace(',', ';')])
    new = not os.path.exists(LOG)
    with open(LOG, 'a') as f:
        if new: f.write('utc,event,' + ','.join(K) + ',note\n')
        f.write(s + '\n')
    print(s, flush=True); return v
def cubes(lab):
    for i in range(3):
        acc = subprocess.Popen(['C:/Users/marco/miniforge3/python.exe', '-c',
            "import time,subprocess,sys;time.sleep(5);subprocess.run([sys.executable,'freda_frame.py','live','--seconds','10','--out',r'%s'])" % os.path.join(RAW, f'accel_{lab}_{i:02d}.csv')],
            cwd='C:/Users/marco/git/freda_vib', stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        log('cube_start', f'{lab}_{i:02d}')
        fl.record_cube(None, 4096, timeout_ms=120000, local_path=os.path.join(RAW, f'{lab}_{i:02d}.fits'), keep_local=True)
        acc.wait(60); log('cube_end', f'{lab}_{i:02d} accel rc {acc.returncode}')
assert fl.lock_info() is None, fl.lock_info()
fl.check_acquiring(); v = log('start')
assert float(v['pt_frequency']) == 47 and v['pt_vibration_cfg'] == 'start' and abs(float(v['temp_cryostat_ptctrl']) - 80) < .1
with fl.camera_session('VIB-001 spot jitter: AVR off/on at 47 Hz'):
    try:
        r = fl.avr(False); log('avr_off', r); assert r['confirmed']
        time.sleep(120); cubes('f47_avroff')
    finally:
        r = fl.avr(True); log('avr_on', r)
    assert r['confirmed']
    time.sleep(120); cubes('f47_avron2')
log('end', f'lock {fl.lock_info()} status {fl.status()}')
