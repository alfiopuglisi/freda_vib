"""Supervisor for unattended VIB runs: keeps recorder, telemetry logger and AVR cycles alive until the plan ends.

  python supervisor.py <run_plan.json>

Meant to be started by Windows Task Scheduler at log-on and every 5 minutes (install_tasks.ps1), so a
reboot or a crash only costs minutes of data. A second copy exits at once (pid file). Children that die
are restarted with back-off; the AVR cycles are not restarted after a deliberate abort (exit code 3)
and at most 6 times an hour. Every minute it writes <run_dir>/status.json (also mirrored to the shared
drive, if mounted, so the run can be checked from elsewhere). Every start is logged in state_log.csv
with the PC uptime, so reboots are visible in the data."""
import ctypes
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time

import plan as P

TOOLS = os.path.dirname(os.path.abspath(__file__))
MINIFORGE = r'C:\Users\marco\miniforge3\python.exe'
VENV = r'C:\Users\marco\git\freda-lab\.venv\Scripts\python.exe'
FREDA_VIB = r'C:\Users\marco\git\freda_vib'
FREDA_LAB = r'C:\Users\marco\git\freda-lab'
TELEMETRY_TREE = r'C:\Users\marco\git\freda-lab-telemetry'
MIRROR = r'G:\Shared drives\MORFEO-OAA\FREDA\FREDA LAB\vibration test\run_status'
CREATE_NO_WINDOW = 0x08000000


def alive(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259                                           # STILL_ACTIVE


def uptime_s():
    ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    return ctypes.windll.kernel32.GetTickCount64() / 1000


def children(plan, plan_path):
    run = plan['run_dir']
    left = max(60, (plan['until'] - dt.datetime.now(P.UTC)).total_seconds())
    env_avr = dict(os.environ, PYTHONPATH=FREDA_LAB + os.pathsep + TOOLS, PYTHONIOENCODING='utf-8')
    out = {
        'recorder': ([MINIFORGE, 'record_freda.py', '--out', os.path.join(run, 'raw'), '--until', plan['until_utc'],
                      '--camera-axis', plan.get('camera_axis', 'Y_F')], FREDA_VIB, None),
        'telemetry': ([VENV, '-m', 'fredalab.telemetry', '--dir', os.path.join(run, 'telemetry'),
                       '--interval', str(plan.get('telemetry_interval_s', 2)), '--duration', str(int(left))],
                      TELEMETRY_TREE, dict(os.environ, PYTHONIOENCODING='utf-8')),
    }
    if plan.get('avr_blocks'):
        out['avr_cycles'] = ([VENV, os.path.join(TOOLS, 'avr_cycles.py'), plan_path], TOOLS, env_avr)
    return out


def log_event(run, event, note):
    path = os.path.join(run, 'state_log.csv')
    new = not os.path.exists(path)
    with open(path, 'a') as f:
        if new:
            f.write('utc,event,ptfrequ_Hz,avr,ptvibcfg,ptvibrms,pt_power,note\n')
        f.write(f"{dt.datetime.now(P.UTC).strftime('%Y-%m-%dT%H:%M:%SZ')},{event},,,,,,{note}\n")


def main(plan_path):
    plan = P.load(plan_path)
    run = plan['run_dir']
    os.makedirs(run, exist_ok=True)
    pidfile = os.path.join(run, 'supervisor.pid')
    if os.path.exists(pidfile):
        try:
            if alive(open(pidfile).read().strip()):
                return 0                                   # already running
        except ValueError:
            pass
    open(pidfile, 'w').write(str(os.getpid()))
    log_event(run, 'supervisor_start', f'pid {os.getpid()}; PC uptime {uptime_s() / 60:.0f} min')
    state = {}                                             # name -> dict(pid, proc, starts, done)
    while dt.datetime.now(P.UTC) < plan['until']:
        for name, (cmd, cwd, env) in children(plan, plan_path).items():
            s = state.setdefault(name, {'starts': [], 'done': False, 'proc': None, 'last_exit': None})
            p = s['proc']
            if p is not None and p.poll() is None:
                continue
            if p is not None:
                s['last_exit'] = p.returncode
                log_event(run, f'{name}_exit', f'exit code {p.returncode}')
                if name == 'avr_cycles' and p.returncode in (0, 3):
                    s['done'] = True
                s['proc'] = None
            if s['done']:
                continue
            recent = [t for t in s['starts'] if time.time() - t < 3600]
            if name == 'avr_cycles' and len(recent) >= 6:
                if not s.get('gave_up'):
                    log_event(run, 'avr_cycles_gave_up', '6 restarts in one hour: not restarted, AVR left as is')
                    s['gave_up'] = True
                continue
            if recent and time.time() - recent[-1] < min(300, 20 * 2 ** len(recent)):
                continue                                   # back-off
            logf = open(os.path.join(run, f'{name}.log'), 'a')
            s['proc'] = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=logf, stderr=subprocess.STDOUT,
                                         creationflags=CREATE_NO_WINDOW)
            s['starts'].append(time.time())
            if len(s['starts']) > 1 or name != 'avr_cycles':
                log_event(run, f'{name}_start', f"pid {s['proc'].pid}; start #{len(s['starts'])} of this supervisor")
        status = {
            'utc': dt.datetime.now(P.UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'until_utc': plan['until_utc'], 'uptime_min': round(uptime_s() / 60),
            'children': {n: {'running': s['proc'] is not None and s['proc'].poll() is None,
                             'starts': len(s['starts']), 'last_exit': s['last_exit'], 'done': s['done']}
                         for n, s in state.items()},
        }
        tmp = os.path.join(run, 'status.json.tmp')
        json.dump(status, open(tmp, 'w'), indent=1)
        os.replace(tmp, os.path.join(run, 'status.json'))
        if os.path.isdir(os.path.dirname(MIRROR)):
            try:
                os.makedirs(MIRROR, exist_ok=True)
                shutil.copyfile(os.path.join(run, 'status.json'),
                                os.path.join(MIRROR, os.path.basename(run) + '_status.json'))
            except OSError:
                pass
        time.sleep(60)
    log_event(run, 'supervisor_end', 'plan finished')
    for s in state.values():
        if s['proc'] is not None and s['proc'].poll() is None:
            s['proc'].terminate()
    os.remove(pidfile)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
