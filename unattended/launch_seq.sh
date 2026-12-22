#!/bin/bash
# Usage: launch_seq.sh <run name> <pt_seq mode>. Waits for the VPN, preflight, supervisor, then pt_seq. Approved by M. Bonaglia.
set -u
T=/c/Users/marco/freda_runs/tools; R=/c/Users/marco/freda_runs/VIB-001/$1; PY=/c/Users/marco/miniforge3/python.exe
$PY -I $T/wait_vpn.py 6 || { echo "NO VPN"; exit 10; }
mkdir -p $R; UNTIL=$(date -u -d "+6 hours" +%Y-%m-%dT%H:%M:%SZ)
cat > $R/run_plan.json <<J
{"run_dir": "C:/Users/marco/freda_runs/VIB-001/$1", "until_utc": "$UNTIL", "camera_axis": "Y_F",
 "telemetry_interval_s": 2, "idle_avr": "on", "avr_blocks": [], "avr_driver": "pt_seq",
 "approved_by": "M. Bonaglia in chat 2026-12-17: pt_seq.py $2 (42-47 Hz, never save)",
 "pt_window_K": [79.5, 80.5],
 "sensors": "triaxial on the camera case top front (channels X_F/Y_F/Z_F = CASE); single-axis on soft foam on the bench (camera_Y_F = FOAM)"}
J
[ -f $R/state_log.csv ] || echo "utc,event,ptfrequ_Hz,avr,ptvibcfg,ptvibrms,pt_power,note" > $R/state_log.csv
cd $T && timeout 200 $PY preflight.py "$R/run_plan.json" > $R/preflight.txt 2>&1; tail -3 $R/preflight.txt
grep -q '^GO' $R/preflight.txt || { echo "PREFLIGHT NO-GO"; exit 11; }
WPLAN=$(cygpath -w "$R/run_plan.json")
powershell.exe -NoProfile -Command "& 'C:\Users\marco\freda_runs\tools\install_tasks.ps1' -Plan '$WPLAN' | Out-Null; Start-ScheduledTask -TaskName 'FREDA VIB supervisor'"
# The sequence must not start unless recorder and telemetry are writing (20261217: plan path bug, no data).
for i in $(seq 1 18); do sleep 10; ls $R/raw/*.csv >/dev/null 2>&1 && ls $R/telemetry/*.csv >/dev/null 2>&1 && [ -f $R/status.json ] && break; done
ls $R/raw/*.csv >/dev/null 2>&1 && ls $R/telemetry/*.csv >/dev/null 2>&1 && [ -f $R/status.json ] || { echo "NO RECORDING: supervisor did not start recorder/telemetry"; exit 12; }
sleep 30
cd /c/Users/marco/git/freda-lab && PYTHONIOENCODING=utf-8 PYTHONPATH="C:/Users/marco/git/freda-lab" .venv/Scripts/python.exe -u $T/pt_seq.py "$R/state_log.csv" $2
echo "pt_seq exit $?"
