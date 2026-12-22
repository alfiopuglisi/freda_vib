"""Watchdog for unattended VIB runs (read only). Exits with a message at the first lasting problem,
so the Claude session that runs it is woken up and emails the operator.
Run it with the freda-lab venv python so that camera status, PT temperature and AVR state are checked too.

  python watchdog.py <run_plan.json>"""
import datetime as dt
import glob
import json
import os
import sys
import time
import urllib.request

import plan as P

try:
    import fredalab as fl
except ImportError:          # run it with the freda-lab venv for the camera checks
    fl = None

PLAN = P.load(sys.argv[1])
RUN = PLAN['run_dir']
bad_since = {}
# start after the rows already in the state log, so a restart does not re-report old events
try:
    seen_log = len(open(os.path.join(RUN, "state_log.csv")).read().splitlines())
except OSError:
    seen_log = 0


def newest_age(pattern):
    files = glob.glob(pattern)
    return min(time.time() - os.path.getmtime(f) for f in files) if files else 1e9


def network_up():
    """True if the lab network (VPN) answers: WebDAQ or workstation."""
    import socket
    for host, port in (('192.168.30.61', 80), ('192.168.30.100', 22)):
        try:
            socket.create_connection((host, port), timeout=4).close()
            return True
        except OSError:
            pass
    return False


def check():
    global seen_log
    if not network_up():
        return ['lab network (VPN) down: WebDAQ and workstation unreachable']
    p = []
    if newest_age(os.path.join(RUN, 'status.json')) > 180:
        p.append('supervisor not writing status.json for >3 min')
    else:
        st = json.load(open(os.path.join(RUN, 'status.json')))
        for n, c in st['children'].items():
            if not c['running'] and not c['done']:
                p.append(f'{n} not running (starts {c["starts"]}, last exit {c["last_exit"]})')
    if newest_age(os.path.join(RUN, 'raw', '*.csv')) > 180:
        p.append('accelerometer CSV not growing for >3 min')
    if newest_age(os.path.join(RUN, 'telemetry', '*')) > 120:
        p.append('telemetry log not growing for >2 min')
    try:
        st = json.load(urllib.request.urlopen('http://192.168.30.61/api/v1/schedule/jobs/freda/status', timeout=5))
        if st.get('statusCode') != 4:
            p.append(f"WebDAQ job not acquiring (statusCode {st.get('statusCode')})")
        else:
            age = time.time() - float(st['startInfo']['epochTime'])
            if age > 20 * 60:
                p.append(f'vibspec not rotating the WebDAQ job (run started {age / 60:.0f} min ago): storage will fill')
    except Exception as e:
        p.append(f'WebDAQ unreachable: {type(e).__name__}')
    if fl is not None:
        try:
            r = {k: v.value for k, v in fl.read_oldb(['temp_cryostat_ptctrl', 'pt_vibration_cfg']).items()}
            st = fl.status()
            if 'Operational' not in st:
                p.append(f'camera status {st}')
            lo, hi = PLAN.get('pt_window_K', [79.5, 80.5])
            if not lo <= float(r['temp_cryostat_ptctrl']) <= hi:
                p.append(f"PT controller temperature {r['temp_cryostat_ptctrl']} K")
            on, _ = P.target(PLAN, dt.datetime.now(P.UTC))
            want = 'start' if on else 'stop'
            if PLAN.get('avr_driver') != 'pt_seq' and r['pt_vibration_cfg'] != want:
                p.append(f"AVR is {r['pt_vibration_cfg']} but the plan wants {want} (camera restarted or changed by hand?)")
        except Exception as e:
            p.append(f'camera/fredalab server unreachable: {type(e).__name__}')
    try:
        rows = open(os.path.join(RUN, 'state_log.csv')).read().splitlines()
        for r in rows[seen_log:]:
            for word in ('NOT CONFIRMED', 'abort', ',error,', 'skipped', 'gave_up', 'supervisor_start', 'settle_timeout'):
                if word in r and not (word == 'supervisor_start' and seen_log == 0):
                    p.append(f'state_log: {r}')
        seen_log = len(rows)
    except OSError:
        pass
    return p


first = True
while dt.datetime.now(P.UTC) < PLAN['until']:
    now = time.time()
    probs = check()
    if first:                       # the supervisor_start of this launch is not a problem
        probs = [x for x in probs if 'supervisor_start' not in x]
        first = False
    for k in list(bad_since):
        if k not in probs:
            del bad_since[k]
    for k in probs:
        bad_since.setdefault(k, now)
    # state_log events and stalled rotation are reported at once, the rest must last 5 min
    # a VPN outage is reported only after 30 min (the operator may reconnect from home); the rest after 5 min
    lasting = [k for k, t0 in bad_since.items()
               if now - t0 >= (1800 if k.startswith('lab network') else 300) or k.startswith(('state_log', 'vibspec'))]
    if lasting:
        print(time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()), 'PROBLEM:', ' | '.join(lasting), flush=True)
        sys.exit(2)
    time.sleep(60)
print('watchdog: end of the run, no problem')
