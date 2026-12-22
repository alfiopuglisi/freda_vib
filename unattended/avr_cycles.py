"""Unattended AVR off/on cycles from a plan file, resumable after a crash or a reboot.

  python avr_cycles.py <run_plan.json>

Only "exec ptvib start|stop" through the CCF (the GUI button request), inside a short camera lock.
At start-up and at every state boundary the camera is brought to the state the plan wants *now*:
after a restart the current state is re-synchronised, missed states are simply skipped (logged).
Outside the blocks the AVR is kept in the plan's idle_avr state (default off). Before every command: lock free, camera Operational,
PT controller in pt_window_K; otherwise nothing is sent and the event is logged. If a command is not
confirmed, one "ptvib stop" is sent and the script ends. Every event goes to <run_dir>/state_log.csv."""
import datetime as dt
import os
import sys
import time

import fredalab as fl

import plan as P

PLAN = P.load(sys.argv[1]) if __name__ == '__main__' else None
LOG = os.path.join(PLAN['run_dir'], 'state_log.csv') if PLAN else None
HEADER = 'utc,event,ptfrequ_Hz,avr,ptvibcfg,ptvibrms,pt_power,note\n'


def rd():
    r = fl.read_oldb(['pt_vibration_cfg', 'pt_vibration_rms', 'pt_power', 'temp_cryostat_ptctrl', 'pt_frequency'])
    return {k: v.value for k, v in r.items()}


def log(event, avr, v, note):
    now = dt.datetime.now(P.UTC)
    new = not os.path.exists(LOG)
    with open(LOG, 'a') as f:
        if new:
            f.write(HEADER)
        f.write(f"{now.strftime('%Y-%m-%dT%H:%M:%SZ')},{event},{v.get('pt_frequency', '')},{avr},"
                f"{v.get('pt_vibration_cfg', '')},{v.get('pt_vibration_rms', '')},{v.get('pt_power', '')},{note}\n")
    print(now.strftime('%H:%M:%S'), event, avr, v, note, flush=True)


def switch(on, why):
    want = 'start' if on else 'stop'
    v = rd()
    if v['pt_vibration_cfg'] == want:
        log('avr_ok', want, v, f'already {want} ({why}): nothing sent')
        return True
    li, st = fl.lock_info(), fl.status()
    lo, hi = PLAN.get('pt_window_K', [79.5, 80.5])
    if li is not None or 'Operational' not in st or not lo <= float(v['temp_cryostat_ptctrl']) <= hi:
        log('skipped', want, v, f'lock={li} status={st}: nothing sent ({why})')
        return True
    with fl.camera_session(f"VIB unattended AVR cycles: ptvib {want}"):
        reply = fl.backend().ccf("execute", ("exec", f"ptvib {want}")) or ''
    for _ in range(10):
        time.sleep(2)
        v = rd()
        if v['pt_vibration_cfg'] == want:
            break
    ok = 'OK' in reply and v['pt_vibration_cfg'] == want
    log(f"avr_{'on' if on else 'off'}", want, v,
        f"ccf execute exec 'ptvib {want}'; reply {'OK' if 'OK' in reply else repr(reply)}; "
        f"{'confirmed' if ok else 'NOT CONFIRMED'} ({why})")
    return ok


def main():
    global PLAN
    os.makedirs(PLAN['run_dir'], exist_ok=True)
    log('avr_cycles_start', '', {}, f'pid {os.getpid()}; resync to the plan')
    why = 'resync after start'
    while True:
        PLAN = P.load(sys.argv[1])            # re-read every loop: plan edits take effect at once
        now = dt.datetime.now(P.UTC)
        on, t_next = P.target(PLAN, now)
        t_next = min(t_next, now + dt.timedelta(minutes=1)) if t_next else t_next
        try:
            ok = switch(on, why)                # outside the blocks: idle_avr
        except Exception as e:
            log('error', '', {}, f'{type(e).__name__}: {e}')
            ok = False
        if not ok:
            try:
                switch(False, 'safety stop after a failure')
            finally:
                log('abort', '', {}, 'sequence ended after a failure')
            return 3
        if t_next is None or now >= PLAN['until']:
            log('avr_cycles_end', '', {}, f"plan finished, AVR left {PLAN.get('idle_avr', 'off')}")
            return 0
        while dt.datetime.now(P.UTC) < t_next:
            time.sleep(5)
        why = 'scheduled'


if __name__ == '__main__':
    sys.exit(main())
