#!/bin/bash
# Start the watchdog once the high run's supervisor writes status.json.
R=/c/Users/marco/freda_runs/VIB-001/20261216_triax_high
for i in $(seq 1 720); do [ -f $R/status.json ] && break; sleep 30; done
[ -f $R/status.json ] || { echo "no status.json"; exit 10; }
cd /c/Users/marco/freda_runs/tools && PYTHONIOENCODING=utf-8 /c/Users/marco/git/freda-lab/.venv/Scripts/python.exe watchdog.py "$R/run_plan.json"
