# Unattended vibration runs (VIB-001)

Scripts used on 11-16 Dec 2026 to record the FREDA accelerometers and camera telemetry unattended,
switch the AVR and step the pulse tube (PT) frequency. They run on the lab Windows PC with the
`freda-lab` package (`fredalab`, its venv in `C:\Users\marco\git\freda-lab\.venv`) and
`record_freda.py` from this repo. Paths are those of that PC: adjust before reuse.

| File | What it does |
|---|---|
| `plan.py` | Run plan (`run_plan.json`) and AVR schedule in absolute UTC: every script can be restarted and resyncs. |
| `run_plan.example.json` | Plan template: run dir, end time, single-axis sensor axis, AVR blocks, idle AVR state, PT window. |
| `preflight.py` | GO/NO-GO checks before a run: camera Operational, PT 80 K, lock free, WebDAQ job acquiring and rotated by vibspec, disk space. |
| `supervisor.py` | Keeps recorder, telemetry logger and AVR cycles alive until the plan ends; writes `status.json`. |
| `install_tasks.ps1` | Registers the supervisor in Task Scheduler (at log-on and every 5 min), so a reboot only costs minutes. |
| `avr_cycles.py` | Switches the AVR (`exec ptvib start|stop` through the CCF, inside the fredalab lock) as the plan says; re-reads the plan every minute. |
| `watchdog.py` | Checks run health (data growing, WebDAQ rotation, camera, PT, AVR vs plan) and exits non-zero on a problem. |
| `cam_probe.py` | Runs on the workstation: one short extra connection to the C-RED One CLI to send one command (`set ptfrequ N`). |
| `pt_sweep.py` | PT frequency sweep: list of frequencies, AVR off/on at each, back to 47 Hz at the end or on any problem. |
| `pt_night2.py` | Holds a non-default PT frequency overnight, reached in 1 Hz steps (each held until PT is within 80 +- 0.03 K for 3 min); returns to 47 Hz on PT > 80 +- 0.1 K or power > 60 W for > 60 s, or camera not Operational. |

Safety rules followed:

- PT frequency only within the ESO-approved 42-52 Hz, never `save` (the camera boots at its saved 47 Hz).
- Change the frequency in steps of 1-2 Hz: a single 47 -> 42 Hz jump drove the PT controller to
  80.16 K and the PT power to 66 W within 2 min (15 Dec 2026).
- Never `exec redovacuum`, never getter regeneration, no CCF restarts.
- The WebDAQ is only read; vibspec (on the lab PC) must be running to rotate the job, or the WebDAQ
  disk fills (it did on 16 Dec 2026, ~2 h after vibspec stopped).

Added on 16 Dec 2026:

| File | What it does |
|---|---|
| `pt_seq.py` | Triaxial-on-case sequence. Default: 47 Hz off/on, step to 42 Hz with the AVR kept on, 42 Hz AVR restarted twice, 44 Hz, back to 47 Hz. `high`: 48/49/51/52 Hz with the AVR restarted at each (power limit 80 W). Survives VPN outages: pauses, resumes, adds the lost time to the state, aborts after 120 min. |
| `wait_vpn.py` | Waits until the lab network (WebDAQ and workstation) answers. |
| `launch_high.sh`, `watch_high.sh` | Unattended launch of the `high` sequence when the VPN comes up (preflight, supervisor, sequence) and of its watchdog. |

`watchdog.py` now skips the AVR check when `avr_driver` is `pt_seq` in the plan and reports a lab-network (VPN) outage only after 30 min.
Key result (VIB-001, 16 Dec): the AVR locks at 42-45 Hz only when restarted at that frequency (or carried up from a locked state);
carried down from 47 Hz it does not lock. Restart the AVR after every `set ptfrequ`.
