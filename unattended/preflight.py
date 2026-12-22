"""Go / no-go checks before an unattended VIB run (read only, changes nothing).

  python preflight.py <run_plan.json>

Exit code 0 = GO, 1 = NO-GO. Prints one line per check."""
import ctypes
import datetime as dt
import json
import shutil
import subprocess
import sys
import urllib.request
import winreg

import plan as P

PLAN = P.load(sys.argv[1])
res = []


def check(name, ok, detail, blocking=True):
    res.append((ok or not blocking))
    print(f"{'OK  ' if ok else ('FAIL' if blocking else 'WARN')}  {name}: {detail}")


def reg(path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


# 1. Windows Update paused beyond the end of the run
pause = reg(r'SOFTWARE\Microsoft\WindowsUpdate\UX\Settings', 'PauseUpdatesExpiryTime')
until = PLAN['until']
if pause:
    pe = P.ts(pause if pause.endswith('Z') else pause + 'Z') if 'T' in pause else None
    check('Windows Update paused', pe is not None and pe > until + dt.timedelta(hours=12), f'pause until {pause}')
else:
    check('Windows Update paused', False, 'not paused: Settings > Windows Update > Pause for 1 week')
pending = reg(r'SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired', '') is not None
check('No reboot pending', not pending, 'reboot required by Windows Update' if pending else 'none',
      blocking=True)

# 2. Power: no sleep on AC
out = subprocess.run(['powercfg', '/query', 'SCHEME_CURRENT', 'SUB_SLEEP', 'STANDBYIDLE'],
                     capture_output=True, text=True, errors='replace').stdout
ac = [l for l in out.splitlines() if 'AC' in l.upper() or 'ALTERNATA' in l.upper()]
val = int(ac[0].split(':')[-1].strip(), 16) if ac else None
check('Sleep disabled on AC power', val == 0, f'standby after {val} s' if val is not None else 'unknown', blocking=False)

# 3. Disk
free = shutil.disk_usage(PLAN['run_dir'][:3]).free / 1e9
hours = (until - dt.datetime.now(P.UTC)).total_seconds() / 3600
need = 0.6 * hours
check('Disk space', free > 2 * need, f'{free:.0f} GB free, run needs ~{need:.0f} GB')

# 4. Lab network through the VPN
for host, url in (('WebDAQ', 'http://192.168.30.61/api/v1/schedule/jobs/freda/status'),):
    try:
        st = json.load(urllib.request.urlopen(url, timeout=5))
        check(f'{host} job acquiring', st.get('statusCode') == 4, f"statusCode {st.get('statusCode')}")
        start = dt.datetime.fromtimestamp(float(st['startInfo']['epochTime']), P.UTC)
        age = (dt.datetime.now(P.UTC) - start).total_seconds() / 60
        check('vibspec rotating the job', age < 15, f'current job run started {age:.0f} min ago (vibspec rotates every 10 min)')
    except Exception as e:
        check(f'{host} reachable', False, f'{type(e).__name__}: {e}')
try:
    info = json.load(urllib.request.urlopen('http://192.168.30.61/api/v1/system/info', timeout=5))
    fb = None
    for k in ('storage', 'disk'):
        if isinstance(info.get(k), dict):
            fb = info[k].get('free') or info[k].get('available')
    check('WebDAQ storage', fb is None or fb > 100e6, f'{fb / 1e6:.0f} MB free' if fb else 'not reported', blocking=False)
except Exception:
    pass

# 5. Camera (read only through fredalab)
r = subprocess.run([r'C:\Users\marco\git\freda-lab\.venv\Scripts\python.exe', '-c',
                    'import fredalab as fl, json; r = fl.read_oldb(["temp_cryostat_ptctrl", "pt_vibration_cfg", '
                    '"pt_frequency"]); print(json.dumps({"lock": str(fl.lock_info()), "status": fl.status(), '
                    '**{k: v.value for k, v in r.items()}}))'],
                   capture_output=True, text=True, cwd=r'C:\Users\marco\git\freda-lab', timeout=60)
try:
    c = json.loads(r.stdout.strip().splitlines()[-1])
    check('Camera Operational', 'Operational' in c['status'], c['status'])
    lo, hi = PLAN.get('pt_window_K', [79.5, 80.5])
    check('PT controller temperature', lo <= float(c['temp_cryostat_ptctrl']) <= hi, f"{c['temp_cryostat_ptctrl']} K")
    check('Camera lock free', c['lock'] == 'None', c['lock'], blocking=bool(PLAN.get('avr_blocks')))
    print(f"      AVR now {c['pt_vibration_cfg']}, PT {c['pt_frequency']} Hz")
except Exception:
    check('fredalab server reachable', False, (r.stderr or r.stdout)[-200:])

# 6. Telemetry module available
r = subprocess.run([r'C:\Users\marco\git\freda-lab\.venv\Scripts\python.exe', '-c', 'import fredalab.telemetry'],
                   capture_output=True, text=True, cwd=r'C:\Users\marco\git\freda-lab-telemetry')
check('fredalab.telemetry importable', r.returncode == 0, 'ok' if r.returncode == 0 else r.stderr[-150:])

# 7. Schedule sanity
st = P.states(PLAN)
if st:
    check('AVR states inside the run', all(b <= until for _, b, _ in st), f'{len(st)} states, last ends {st[-1][1]:%a %H:%M} UTC')
print('GO' if all(res) else 'NO-GO')
sys.exit(0 if all(res) else 1)
