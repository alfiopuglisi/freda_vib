"""VIB-001 PT frequency sweep (approved by M. Bonaglia in chat, 2026-12-15; ESO OK D. Alvarez 2026-12-11).
For each frequency: 'set ptfrequ <Hz>' through a short extra CLI connection from wsmorfred1 (never 'save'),
AVR off for STATE_MIN, then AVR on for STATE_MIN. Ends at 47 Hz with AVR on.
Abort (-> 47 Hz, AVR on, 'abort' in the state log) if the PT controller leaves 80 +- 0.1 K for > 60 s,
the camera is not Operational, or a command is not confirmed.
  python pt_sweep.py <state_log.csv> <start HH:MM:SS UTC>"""
import sys, time, subprocess, datetime as dt
import fredalab as fl

FREQS = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [46, 44, 42, 48, 49, 51, 52, 47]
STATE_MIN = 10
LOG, START = sys.argv[1], sys.argv[2]
SSH = ['ssh', '-o', 'BatchMode=yes', 'eltdev@192.168.30.100']
K = ['pt_frequency', 'temp_cryostat_ptctrl', 'pt_power', 'pt_vibration_cfg', 'pt_vibration_rms']
now = lambda: dt.datetime.now(dt.timezone.utc)

class Abort(Exception):
    pass

def rd():
    v = fl.read_oldb(K)
    return {k: getattr(v[k], 'value', v[k]) for k in K}

def log(ev, note, v=None):
    v = v or rd()
    line = f"{now().strftime('%Y-%m-%dT%H:%M:%SZ')},{ev},{v['pt_frequency']},,{v['pt_vibration_cfg']},{v['pt_vibration_rms']},{v['pt_power']},{note}"
    open(LOG, 'a').write(line + '\n'); print(line, flush=True)

def wait_lock():
    for _ in range(30):
        if not fl.lock_info():
            return
        time.sleep(2)
    raise Abort(f'lock held by {fl.lock_info()}')

LAG = dt.timedelta(seconds=15)    # act 15 s after each boundary: avr_cycles (same plan) switches the AVR first


def set_freq(hz):
    """Send only 'set ptfrequ' on the extra CLI connection: replies on that connection can be swapped with the
    CCF's own polling (seen 2026-12-15 13:21 UTC), so the value is confirmed from the OLDB (CCF reads ptfrequ)."""
    assert 42 <= hz <= 52
    wait_lock()
    with fl.camera_session(f'VIB-001 PT sweep: set ptfrequ {hz}'):
        out = subprocess.run(SSH + [f'python3 /tmp/cam_probe.py "set ptfrequ {hz}"'],
                             capture_output=True, text=True, timeout=60).stdout
    print(out, flush=True)
    sr = ' '.join(l for l in out.splitlines() if l.startswith('set ptfrequ')).replace(',', ';')[:80]
    for _ in range(12):
        time.sleep(5)
        v = rd()
        if abs(float(v['pt_frequency']) - hz) < 0.01:
            log('ptfreq_set', f'set ptfrequ {hz} via CLI; {sr}; confirmed from OLDB', v)
            return
    log('ptfreq_set_NOT CONFIRMED', f'set ptfrequ {hz} via CLI; {sr}; OLDB still {v["pt_frequency"]} after 60 s', v)
    raise Abort(f'set ptfrequ {hz} not confirmed')

def avr(on):
    want = 'start' if on else 'stop'
    if rd()['pt_vibration_cfg'] == want:
        return
    wait_lock()
    with fl.camera_session(f'VIB-001 PT sweep: ptvib {want}'):
        r = fl.backend().ccf('execute', ('exec', f'ptvib {want}'))
    for _ in range(6):
        time.sleep(3)
        v = rd()
        if v['pt_vibration_cfg'] == want:
            log('avr_on' if on else 'avr_off', f"ccf execute exec 'ptvib {want}'; reply {'OK' if 'OK' in str(r) else str(r)[:40]}; confirmed (sweep)", v)
            return
    raise Abort(f'ptvib {want} not confirmed')

def hold(until):
    bad_since = None
    while now() < until:
        v = rd(); st = fl.status()
        if 'Operational' not in st:
            raise Abort(f'camera status {st}')
        if abs(float(v['temp_cryostat_ptctrl']) - 80.0) > 0.1:
            bad_since = bad_since or now()
            if (now() - bad_since).total_seconds() > 60:
                raise Abort(f"PT controller {v['temp_cryostat_ptctrl']} K for > 60 s")
        else:
            bad_since = None
        time.sleep(5)

hh, mm, ss = map(int, START.split(':'))
t = now().replace(hour=hh, minute=mm, second=ss, microsecond=0)
while now() < t:
    time.sleep(0.5)
log('sweep_start', f'frequencies {FREQS} Hz; {STATE_MIN} min AVR off then {STATE_MIN} min AVR on each')
try:
    for hz in FREQS:
        set_freq(hz)
        avr(False); t += dt.timedelta(minutes=STATE_MIN); hold(t + LAG)
        avr(True); t += dt.timedelta(minutes=STATE_MIN); hold(t + LAG)
    log('sweep_end', 'finished at 47 Hz, AVR on')
except Exception as e:
    log('abort', f'{type(e).__name__}: {e}'.replace(',', ';')[:200])
    try:
        if float(rd()['pt_frequency']) != 47.0:
            set_freq(47)
    finally:
        avr(True)
    sys.exit(2)
