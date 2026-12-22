"""VIB-001 night at 42 Hz, reached in 1 Hz steps (after the 2026-12-15 17:12 UTC abort: a direct 47 -> 42 Hz
jump took the PT controller to 80.16 K and the PT power to 66 W). Approved by M. Bonaglia in chat.
  python pt_night2.py <run_plan.json>
Steps: 47 -> 46 -> ... -> 42 Hz, each held until the PT controller stays within 80 +- 0.03 K for 3 min (max 15 min).
Guards (always): |T-80| > 0.1 K or power > 60 W for 60 s; camera not Operational -> 'abort', back to 47 Hz in 1 Hz steps, AVR on.
Pressure: ',error,' line (watchdog e-mail) if > 1.5x start for 5 min. Hourly summary.
AVR: driven by avr_cycles.py (blocks 05:00 UTC at 42 Hz, 06:30 UTC at 47 Hz). Morning: from 05:31 UTC back to 47 Hz in steps. Never 'save'."""
import sys, os, json, time, subprocess, datetime as dt
import fredalab as fl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import plan as P

PLAN = P.load(sys.argv[1]); LOG = os.path.join(PLAN['run_dir'], 'state_log.csv')
UP_AT = dt.datetime(2026, 12, 16, 5, 31, tzinfo=dt.timezone.utc); END = dt.datetime(2026, 12, 16, 7, 10, tzinfo=dt.timezone.utc)
SSH = ['ssh', '-o', 'BatchMode=yes', 'eltdev@192.168.30.100']
K = ['pt_frequency', 'temp_cryostat_ptctrl', 'temp_cryostat_diode', 'pt_power', 'pt_vibration_cfg', 'pt_vibration_rms', 'pressure']
now = lambda: dt.datetime.now(dt.timezone.utc)
class Abort(Exception): pass

def rd():
    v = fl.read_oldb(K); return {k: getattr(v[k], 'value', v[k]) for k in K}

def log(ev, note, v=None):
    v = v or rd()
    line = f"{now().strftime('%Y-%m-%dT%H:%M:%SZ')},{ev},{v['pt_frequency']},,{v['pt_vibration_cfg']},{v['pt_vibration_rms']},{v['pt_power']},{note}"
    open(LOG, 'a').write(line + '\n'); print(line, flush=True)

def wait_lock():
    for _ in range(60):
        if not fl.lock_info(): return
        time.sleep(2)
    raise Abort(f'lock held by {fl.lock_info()}')

def set_freq(hz):
    assert 42 <= hz <= 52
    wait_lock()
    with fl.camera_session(f'VIB-001 night: set ptfrequ {hz}'):
        subprocess.run(SSH + [f'python3 /tmp/cam_probe.py "set ptfrequ {hz}"'], capture_output=True, text=True, timeout=60)
    for _ in range(12):
        time.sleep(5); v = rd()
        if abs(float(v['pt_frequency']) - hz) < 0.01:
            log('ptfreq_set', f'set ptfrequ {hz} via CLI; confirmed from OLDB', v); return
    log('ptfreq_set_NOT CONFIRMED', f'set ptfrequ {hz}', v); raise Abort(f'set ptfrequ {hz} not confirmed')

def avr_as_plan():
    on, _ = P.target(PLAN, now()); want = 'start' if on else 'stop'
    if rd()['pt_vibration_cfg'] == want: return
    wait_lock()
    with fl.camera_session(f'VIB-001 night: ptvib {want}'):
        fl.backend().ccf('execute', ('exec', f'ptvib {want}'))
    time.sleep(6); v = rd()
    log('avr_on' if on else 'avr_off', f"ccf execute exec 'ptvib {want}'; {'confirmed' if v['pt_vibration_cfg'] == want else 'NOT CONFIRMED'} (night script; plan)", v)

state = {'bad': {}, 'p0': None, 'acc': [], 'next_sum': now() + dt.timedelta(hours=1)}
def check(settling):
    v = rd(); st = fl.status(); state['acc'].append(v)
    tol, pmax = 0.1, 60   # limits approved in chat, also while settling
    cond = {'pt': abs(float(v['temp_cryostat_ptctrl']) - 80) > tol, 'power': float(v['pt_power']) > pmax,
            'pressure': state['p0'] is not None and float(v['pressure']) > 1.5 * state['p0']}
    b = state['bad']
    for k, c in cond.items(): b[k] = (b.get(k) or now()) if c else None
    if 'Operational' not in st: raise Abort(f'camera status {st}')
    for k in ('pt', 'power'):
        if b[k] and (now() - b[k]).total_seconds() > 60:
            raise Abort(f"PT {v['temp_cryostat_ptctrl']} K, power {v['pt_power']} ({'settling' if settling else 'steady'} limits)")
    if b['pressure'] and (now() - b['pressure']).total_seconds() > 300:
        log('error', f"cryostat pressure {v['pressure']} > 1.5x start {state['p0']:g} for 5 min (frequency unchanged)", v); b['pressure'] = now() + dt.timedelta(hours=1)
    if now() >= state['next_sum']:
        a = state['acc']; m = lambda k: sum(float(x[k]) for x in a) / len(a)
        log('night_hour', f"means: PT {m('temp_cryostat_ptctrl'):.3f} K; diode {m('temp_cryostat_diode'):.2f} K; power {m('pt_power'):.1f}; ptvibrms {m('pt_vibration_rms'):.4f}; pressure {m('pressure'):.5f}", v)
        state['acc'] = []; state['next_sum'] += dt.timedelta(hours=1)
    return v   # AVR is driven by avr_cycles.py (supervisor)

def step_to(target):
    f = int(round(float(rd()['pt_frequency'])))
    while f != target:
        f += 1 if target > f else -1
        set_freq(f); t0 = now(); good_since = None
        while (now() - t0).total_seconds() < 900:
            v = check(settling=True)
            ok = abs(float(v['temp_cryostat_ptctrl']) - 80) <= 0.03
            good_since = (good_since or now()) if ok else None
            if good_since and (now() - good_since).total_seconds() >= 180: break
            time.sleep(10)
        log('settled' if good_since else 'settle_timeout', f'{f} Hz after {(now() - t0).total_seconds() / 60:.1f} min')

try:
    state['p0'] = float(rd()['pressure'])
    log('night_start', f"to 42 Hz in 1 Hz steps; back to 47 Hz from {UP_AT:%H:%M} UTC; pressure at start {state['p0']:g}")
    step_to(42)
    while now() < UP_AT: check(settling=False); time.sleep(10)
    step_to(47)
    while now() < END: check(settling=False); time.sleep(10)
    log('night_end', 'at 47 Hz; AVR as plan (on)')
except Exception as e:
    log('abort', f'{type(e).__name__}: {e}'.replace(',', ';')[:200])
    try: step_to(47)
    finally:
        wait_lock()
        with fl.camera_session('VIB-001 night: AVR on after abort'):
            fl.backend().ccf('execute', ('exec', 'ptvib start'))
    sys.exit(2)
