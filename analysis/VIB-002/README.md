# VIB-002 analysis scripts (FREDA #1, spot jitter on the detector, 17 Dec 2026)

Copies of the scripts kept next to the data in the shared folder
`MORFEO-OAA/FREDA/FREDA LAB/vibration test/VIB-002/20261217_spot/`. Run them from its `analysis/` folder: they read
`../raw/`. Python with numpy, scipy, pandas, astropy, matplotlib. `rec*.py` need `fredalab` (repo freda-lab).

| Script | What it does |
|---|---|
| `rec.py` | records cubes with the camera setup unchanged |
| `rec_offon.py` | **sends camera commands**: AVR off, 3 cubes, AVR on, 3 cubes; needs the operator's approval each time. Local paths inside |
| `spot_jitter.py` | centroid per frame (`*_centroid.csv`); blank frames interpolated |
| `final.py` | first AVR-on series: frame rate check, line rms, noise |
| `compare.py` | AVR off vs on, spot and case accelerometer (`compare_*.csv`, `compare.png`) |
| `airy.py` | radial profile and Airy fit of the mean spot |
| `accel.py`, `mono.py` | case readings before the cubes; bench reading after them |
| `page_data.py` | data for the report page |

The frame rate must be measured on the data: the cubes are sampled at about 1000 fps, the telemetry says 1737.85.

## 22 Dec 2026 (light on, CDS; data in `.../VIB-002/20261222_spot/` and `20261222_avr/`)

| Folder / script | What it does |
|---|---|
| `spot_vs_accel/spot_vs_accel.py` | spot vs case accelerometer per cube: PT lines (f, 2f, 3f), ratios, motion ellipses. Detector y = horizontal (X_F), x = vertical (Y_F); signs not verified. See its README |
| `spot_vs_accel/rec_spot_accel.py` | **camera command** (record only): N cubes, accelerometer read over each cube; stops if not `globalresetcds` |
| `spot_vs_accel/rec_avr_offon.py` | **camera commands**: AVR on ×3, AVR off ×3, AVR on ×3, accelerometer per cube; operator approval each time |
| `20261222_spot/analysis/ghost_compare.py` | spot and ghosts in several cubes (tilt, no iris), images and row profile |
| `20261222_spot/analysis/ghost_copyfit.py` | test of an integer +31 column copy of the spot |
| `20261222_spot/analysis/ghost_template.py` | free fit of shift, blur and scale of the ghost |
| `20261222_spot/analysis/ghost_ptc.py` | photon transfer of the ghost pixels |
| `20261222_spot/analysis/ghost_lag.py` | frame-lagged noise transfer spot → ghost |
| `20261222_avr/analysis/avr_states_plot.py`, `ratio_plot.py` | ASD per AVR state; spot/case ratio per cube at 47 and 94 Hz |
| `ghost_analysis/` | ghost model rev. 2 (filter tilt), measurements, noise transfer (18 Dec) |
