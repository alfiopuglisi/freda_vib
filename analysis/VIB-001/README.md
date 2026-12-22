# VIB-001 analysis scripts (FREDA #1 vibration test, 14-17 Dec 2026)

Copies of the scripts kept next to the data in the shared folder
`MORFEO-OAA/FREDA/FREDA LAB/vibration test/VIB-001/`. The folder layout here mirrors that one, and the
relative paths in the scripts (for example `../../20261216_triax_high/analysis/...`) assume that layout:
run them from the shared folder, where the data are. Python with numpy, scipy, pandas, matplotlib, PyMuPDF, Pillow.

| Script | Run / output |
|---|---|
| `20261214_night/analysis/cycles_analysis.py` | AVR off/on cycles at 47 Hz, case sensor on +Y_F (run 2); `make_dashboard_cycles.py` prepared the first dashboard data |
| `20261215_zcam/analysis/sweep_analysis.py` | PT sweep 42-52 Hz, case single-axis on +Z_F |
| `20261215_ycam/analysis/sweep_analysis.py` | case single-axis on +Y_F, 47/42 Hz and night at 42 Hz (AVR carried over) |
| `combined/combined_plot.py`, `combined/bench_plot.py` | Y_F + Z_F combination and bench triaxial plots (superseded by the triaxial runs) |
| `20261216_triax/analysis/triax_analysis.py` | triaxial on the case, 42-47 Hz: per-state displacement from the PT lines, 2f offset, telemetry |
| `20261216_triax/analysis/triax_plot.py`, `report/make_triax_report.py` | plot and report, 42-47 Hz |
| `20261216_triax_high/analysis/triax_analysis.py` | same method, 48-52 Hz |
| `20261216_triax_high/analysis/triax_plot_all.py`, `report/make_high_report.py` | 42-52 Hz overview plot and 48-52 Hz addendum |
| `report/make_report.py` | first VIB-001 report (single-axis runs) |
| `report/final/make_vib001_final.py` | final merged report, 42-52 Hz (VIB-001_report_final_20261217_v2.pdf) |

Method (triaxial runs): last 5 min of each state ending 20 s before the next command; displacement from the PT
lines k*f (k = 1-6, +-0.75 Hz), each divided by (2 pi k f)^2, quadrature sum over lines and axes; "locked" = AVR
on with ptvibrms < 0.02. Each result was checked by an independent review (review_*.md in the shared folder).
