"""VIB-001 sequence with the triaxial on the camera case (procedure_triaxial_on_camera_20261216.md, after the
review of 2026-12-16). Compares at 42 Hz the AVR carried over from 47 Hz with the AVR restarted at 42 Hz.

Steps (each AVR state STATE_MIN min unless noted):
  47 Hz: off, on | ramp 47->42 in 1 Hz steps, AVR LEFT ON | 42 Hz: on (carried over) |
  42 Hz: off, on (restarted), off 5 min, on (restarted again) | ramp 42->44 | 44 Hz: off, on |
  ramp 44->47 | 47 Hz: off, on.  End: 47 Hz, AVR on.
Frequency: 'set ptfrequ N' on a short extra CLI connection from wsmorfred1 (cam_probe.py), never 'save';
42-52 Hz only (ESO OK 2026-12-11). Each 1 Hz step is held until the PT controller is within 80 +- 0.03 K
for 3 min (max 15 min). Abort -> back to 47 Hz in 1 Hz steps, AVR on, 'abort' in the state log, exit 2,
if the PT controller leaves 80 +- 0.1 K or the PT power exceeds 60 W for > 60 s, or the camera is not
Operational ('high' mode: 48/49/51/52 Hz, power limit 80 W). Run only with the operator's OK for that day.
  python pt_seq.py <state_log.csv> [44]       (optional: the second low frequency, 43 or 44)"""
import sys, time, subprocess, datetime as dt
import fredalab as fl

LOG = sys.argv[1]
MODE = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] in ('high', 'repeat') else 'low'
F2 = int(sys.argv[2]) if len(sys.argv) > 2 and MODE == 'low' else 44
PMAX = 80.0 if MODE == 'high' else 60.0   # W; the PT draws 65-73 W at 51-52 Hz (sweep of 15 Dec)
HIGH = [48, 49, 51, 52]                    # 'high' mode: AVR off then on (restarted) at each, 50 Hz only crossed
STATE_MIN = 15
SSH = ['ssh', '-o', 'BatchMode=yes', 'eltdev@192.168.30.100']
K = ['pt_frequency', 'temp_cryostat_ptctrl', 'pt_power', 'pt_vibration_cfg', 'pt_vibration_rms']
now = lambda: dt.datetime.now(dt.timezone.utc)


class Abort(Exception):
    pass


MAX_OUT_MIN = 120          # connection (VPN) lost longer than this -> Abort (camera stays thermally safe meanwhile)
OUTAGES = 0                # incremented at every outage, so hold() does not count the lost time


def retry(fn, *a, **kw):
    """Run fn; on a connection error (VPN down, server unreachable) wait and retry instead of aborting."""
    global OUTAGES
    t0, logged = None, False
    while True:
        try:
            r = fn(*a, **kw)
            if t0 is not None:
                OUTAGES += 1
                try:
                    log('comms_back', f'connection back after {(now() - t0).total_seconds() / 60:.1f} min')
                except Exception:
                    pass
            return r
        except Abort:
            raise
        except Exception as e:
            t0 = t0 or now()
            if not logged:
                print(f'{now():%H:%M:%S} comms lost: {type(e).__name__}: {e}', flush=True)
                with open(LOG, 'a') as f:
                    f.write(f"{now():%Y-%m-%dT%H:%M:%SZ},comms_lost,,,,,,{type(e).__name__}; waiting (sequence paused)\n")
                logged = True
            if (now() - t0).total_seconds() > MAX_OUT_MIN * 60:
                raise Abort(f'connection lost for > {MAX_OUT_MIN} min')
            time.sleep(15)


def _rd():
    v = fl.read_oldb(K)
    return {k: getattr(v[k], 'value', v[k]) for k in K}


def rd():
    return retry(_rd)


def status():
    return retry(fl.status)


def log(ev, note, v=None):
    v = v or rd()
    line = (f"{now().strftime('%Y-%m-%dT%H:%M:%SZ')},{ev},{v['pt_frequency']},,{v['pt_vibration_cfg']},"
            f"{v['pt_vibration_rms']},{v['pt_power']},{note}")
    open(LOG, 'a').write(line + '\n'); print(line, flush=True)


def wait_lock():
    for _ in range(30):
        if not retry(fl.lock_info):
            return
        time.sleep(2)
    raise Abort(f'lock held by {retry(fl.lock_info)}')


def check(v, bad):
    """Safety: returns the updated 'bad since' time; raises Abort after 60 s out of limits."""
    st = status()
    if 'Operational' not in st:
        raise Abort(f'camera status {st}')
    out = abs(float(v['temp_cryostat_ptctrl']) - 80.0) > 0.1 or float(v['pt_power']) > PMAX
    if not out:
        return None
    bad = bad or now()
    if (now() - bad).total_seconds() > 60:
        raise Abort(f"PT {v['temp_cryostat_ptctrl']} K, power {v['pt_power']} W for > 60 s")
    return bad


def set_freq(hz):
    return retry(_set_freq, hz)


def _set_freq(hz):
    assert 42 <= hz <= 52
    wait_lock()
    with fl.camera_session(f'VIB-001 triaxial sequence: set ptfrequ {hz}'):
        out = subprocess.run(SSH + [f'python3 /tmp/cam_probe.py "set ptfrequ {hz}"'],
                             capture_output=True, text=True, timeout=60).stdout
    for _ in range(12):
        time.sleep(5)
        v = rd()
        if abs(float(v['pt_frequency']) - hz) < 0.01:
            log('ptfreq_set', f'set ptfrequ {hz} via CLI; confirmed from OLDB', v)
            return
    raise Abort(f'set ptfrequ {hz} not confirmed (OLDB {v["pt_frequency"]})')


def settle(hz):
    """Hold until |T - 80| <= 0.03 K for 3 min (max 15 min)."""
    t0, ok_since, bad = now(), None, None
    while (now() - t0).total_seconds() < 15 * 60:
        n0 = OUTAGES
        v = rd(); bad = check(v, bad)
        if OUTAGES != n0:
            t0, ok_since = now(), None      # after an outage restart the settling clock
        if abs(float(v['temp_cryostat_ptctrl']) - 80.0) <= 0.03:
            ok_since = ok_since or now()
            if (now() - ok_since).total_seconds() >= 180:
                log('settled', f'{hz} Hz after {(now() - t0).total_seconds() / 60:.1f} min', v)
                return
        else:
            ok_since = None
        time.sleep(10)
    log('settle_timeout', f'{hz} Hz not within 80 +- 0.03 K for 3 min after 15 min')


def ramp(to):
    f = round(float(rd()['pt_frequency']))
    step = 1 if to > f else -1
    while f != to:
        f += step
        set_freq(f); settle(f)


def avr(on):
    return retry(_avr, on)


def _avr(on):
    want = 'start' if on else 'stop'
    if rd()['pt_vibration_cfg'] == want:
        return
    wait_lock()
    with fl.camera_session(f'VIB-001 triaxial sequence: ptvib {want}'):
        r = fl.backend().ccf('execute', ('exec', f'ptvib {want}'))
    for _ in range(6):
        time.sleep(3)
        v = rd()
        if v['pt_vibration_cfg'] == want:
            log('avr_on' if on else 'avr_off', f"ccf execute exec 'ptvib {want}'; reply "
                f"{'OK' if 'OK' in str(r) else str(r)[:40]}; confirmed (sequence)", v)
            return
    raise Abort(f'ptvib {want} not confirmed')


def hold(minutes, label):
    """Hold a state for `minutes` of time with the connection up (time lost to an outage is added)."""
    log('state', f'{label}: {minutes} min')
    done, bad, last = 0.0, None, now()
    while done < minutes * 60:
        n0 = OUTAGES
        bad = check(rd(), bad)
        t = now()
        if OUTAGES == n0:
            done += (t - last).total_seconds()
        last = t
        time.sleep(5)


def pair(hz):
    avr(False); hold(STATE_MIN, f'{hz} Hz AVR off')
    avr(True); hold(STATE_MIN, f'{hz} Hz AVR on, restarted')


log('sequence_start', f'triaxial on case; mode {MODE}; ' + ('47 / 42 down / 42 restart 45 min / up 46 / 47 30 min / down 44 / 44 restart / 47' if MODE == 'repeat' else f'47 / {HIGH} restarted / 47' if MODE == 'high' else
    f'47 / 42 carried over / 42 restarted x2 / {F2} / 47') + f'; {STATE_MIN} min states; power limit {PMAX:.0f} W')
if MODE == 'repeat':
    # 17 Dec: repeatability of 42/44 Hz restarted, the 'direction rule' (kept on: up keeps/gains the lock, down loses it),
    # a long locked hold at 42 Hz and whether a lock carried up from 42 Hz holds at 46-47 Hz.
    try:
        if round(float(rd()['pt_frequency'])) != 47:
            raise Abort('PT not at 47 Hz at start')
        pair(47)
        ramp(42); hold(STATE_MIN, '42 Hz AVR on, kept on from 47 Hz (down-ramp)')
        avr(False); hold(5, '42 Hz AVR off (short)')
        avr(True); hold(45, '42 Hz AVR on, restarted (long hold)')
        ramp(46); hold(STATE_MIN, '46 Hz AVR on, kept on from locked 42 Hz (up-ramp)')
        ramp(47); hold(30, '47 Hz AVR on, kept on from locked 42 Hz (up-ramp)')
        ramp(44); hold(STATE_MIN, '44 Hz AVR on, kept on from 47 Hz (down-ramp)')
        avr(False); hold(5, '44 Hz AVR off (short)')
        avr(True); hold(STATE_MIN, '44 Hz AVR on, restarted')
        ramp(47); pair(47)
        log('sequence_end', 'finished at 47 Hz, AVR on')
    except Exception as e:
        log('abort', f'{type(e).__name__}: {e}'.replace(',', ';')[:200])
        try:
            ramp(47)
        finally:
            avr(True)
        sys.exit(2)
    sys.exit(0)
if MODE == 'high':
    try:
        if round(float(rd()['pt_frequency'])) != 47:
            raise Abort('PT not at 47 Hz at start')
        for hz in HIGH:
            ramp(hz); pair(hz)
        ramp(47); pair(47)
        log('sequence_end', 'finished at 47 Hz, AVR on')
    except Exception as e:
        log('abort', f'{type(e).__name__}: {e}'.replace(',', ';')[:200])
        try:
            ramp(47)
        finally:
            avr(True)
        sys.exit(2)
    sys.exit(0)
try:
    if round(float(rd()['pt_frequency'])) != 47:
        raise Abort('PT not at 47 Hz at start')
    pair(47)
    ramp(42)                                   # AVR left on while stepping down
    hold(STATE_MIN, '42 Hz AVR on, carried over from 47 Hz')
    pair(42)
    avr(False); hold(5, '42 Hz AVR off (short)')
    avr(True); hold(STATE_MIN, '42 Hz AVR on, restarted again')
    ramp(F2); pair(F2)
    ramp(47); pair(47)
    log('sequence_end', 'finished at 47 Hz, AVR on')
except Exception as e:
    log('abort', f'{type(e).__name__}: {e}'.replace(',', ';')[:200])
    try:
        ramp(47)
    finally:
        avr(True)
    sys.exit(2)
