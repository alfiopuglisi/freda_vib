#!/bin/bash
# Waits for the VPN, then preflight, supervisor and the 'high' triaxial sequence (48/49/51/52 Hz). Approved by M. Bonaglia 2026-12-16.
set -u
T=/c/Users/marco/freda_runs/tools; R=/c/Users/marco/freda_runs/VIB-001/20261216_triax_high; PY=/c/Users/marco/miniforge3/python.exe
$PY -I $T/wait_vpn.py 6 || { echo "NO VPN"; exit 10; }
mkdir -p $R; UNTIL=$(date -u -d "+4 hours" +%Y-%m-%dT%H:%M:%SZ)
cat > $R/run_plan.json <<J
{"run_dir": "C:/Users/marco/freda_runs/VIB-001/20261216_triax_high", "until_utc": "$UNTIL", "camera_axis": "Y_F",
 "telemetry_interval_s": 2, "idle_avr": "on", "avr_blocks": [], "avr_driver": "pt_seq",
 "approved_by": "M. Bonaglia in chat 2026-12-16: pt_seq.py high (48/49/51/52 Hz, power limit 80 W, never save)",
 "pt_window_K": [79.5, 80.5],
 "sensors": "triaxial on the camera case top front (channels X_F/Y_F/Z_F = CASE); single-axis on soft foam on the bench (camera_Y_F = FOAM)"}
J
[ -f $R/state_log.csv ] || echo "utc,event,ptfrequ_Hz,avr,ptvibcfg,ptvibrms,pt_power,note" > $R/state_log.csv
cd $T && timeout 200 $PY preflight.py "$R/run_plan.json" > $R/preflight.txt 2>&1; tail -3 $R/preflight.txt
grep -q '^GO' $R/preflight.txt || { echo "PREFLIGHT NO-GO"; exit 11; }
powershell.exe -NoProfile -Command "& 'C:\Users\marco\freda_runs\tools\install_tasks.ps1' -Plan 'C:\Users\marco\freda_runs\VIB-001\20261216_triax_high\run_plan.json' | Out-Null; Start-ScheduledTask -TaskName 'FREDA VIB supervisor'"
sleep 60
cd /c/Users/marco/git/freda-lab && PYTHONIOENCODING=utf-8 PYTHONPATH="C:/Users/marco/git/freda-lab" .venv/Scripts/python.exe -u $T/pt_seq.py "$R/state_log.csv" high
echo "pt_seq exit $?"
