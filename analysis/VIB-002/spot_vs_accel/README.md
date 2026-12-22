# VIB-002 – spot motion vs accelerometer (prepared 2026-12-22, not yet run)

Goal: compare, cube by cube, the spot motion on the detector (x columns, y rows, um) with the case displacement
from the triaxial (X_F, Y_F) at the pulse-tube lines f_PT, 2 f_PT, 3 f_PT.

## Scripts
- `rec_spot_accel.py RUN_DIR LABEL [--n 3] [--frames 4096]`: records N cubes. The ONLY camera command is the
  recording, inside `fl.camera_session`. After each cube it reads the WebDAQ for the whole recording window + 10 s,
  then checks that the first cube is `globalresetcds` (stops otherwise). Needs M. Bonaglia's OK before each run.
- `spot_vs_accel.py RUN_DIR [--cache DIR] [--out DIR] [--yx Y X]`: centroids (finds the spot by itself, or `--yx`),
  frame rate from the 100 Hz lamp ripple, accelerometer cropped to the cube (DATE-OBS +- 2 s), line rms
  (floor subtracted), spot/case ratios, in-plane ellipses. Outputs `spot_vs_accel_*.csv` and `spot_vs_accel.png`.

## Limits
- No common clock: phases are compared only inside each instrument (spot x vs y, case X_F vs Y_F).
- Detector -> FREDA signs (`DET_SIGN`) not verified: amplitudes are fine, the spot ellipse angle may be mirrored.
- Lost frames inside a cube are not detected (they would smear the line phase).

## Test on 20261217_spot (output in the session scratchpad, nothing written here)
- Reproduces `compare.py`: spot x 0.05 um at 47 Hz, case X_F ~1.0 um (AVR off); ratio ~0.05.
- The 17 Dec accelerometer reads overlapped each cube by only 2.7-4.9 s (a 10 s read started 5 s after the record
  command): the 17 Dec comparison was not fully simultaneous. Fixed in `rec_spot_accel.py`.
- At 47 Hz the spot motion is almost linear, major axis at -11 to -22 deg, the same in all 6 cubes; the case ellipse
  changes from cube to cube. With the AVR on the case has 0.6 um at 2 f_PT on Y_F and the spot y has none.

## Sensor setup to note at each run
On 22 Dec: triaxial on the case top, front (x -> +Z_F, y -> +X_F, z -> +Y_F). Single-axis on 1 cm of soft foam on the
bench, +Y_F (channel `camera_Y_F` = FOAM: noise floor, not bench motion).

## 2026-12-22 – CCF, control cube, source-group rotation (run C:\Users\marco\freda_runs\VIB-002\20261222_spot)

- CCF GetStatus timed out: the CCF had been restarted by nomad at ~12:31 UTC, while the fredalab server (started
  2 h before) still held the old CCF URI (resolved once at start). fredalab server restarted (SIGINT, then nohup,
  log ~/freda_logs/server_stdout.log); CCF and camera not touched. After every CCF restart, restart fredalab.server.
- check_00 (12:48 UTC): CDS, gain 1, spot x 161.10 y 117.24 px, ~283 000 ADU (r 4 px, mean frame), not saturated
  (peak ~16 600 ADU/frame). Row 0 has 65535 artefacts in 3506/4096 frames. No 100 Hz ripple: fps assumed 1000.
- tilt_00 (13:04 UTC): fibre-lens-iris group rotated by the operator in the bench plane about the post under the
  fibre (fibre position unchanged). Spot moved +114.4 px along y (rows), +0.1 px along x.
  Geometry (u 81, v 138 mm, f 51 mm, fibre-detector 219 mm): rotation and chief-ray angle change ~0.72 deg,
  horizontal.
- Setup parameters (operator, 22 Dec): iris diameter **2.25 mm** (corrected; first said 2.5 mm; the 17 Dec handout
  said ~3.3 mm). Iris to detector ~118 mm -> image-side ~f/52 (the 17 Dec Airy fit gave a ~2 mm effective iris, ~f/59).
- ~13:20 UTC: iris removed by the operator; ghost 1 seems to disappear (operator's view, no cube yet).
- Ghosts relative to the spot, before -> after: ghost 1 dx +30.84 -> +30.69, dy +0.10 -> -0.07 px, 2.50 % -> 2.50 %;
  ghost 2 (cols 176-177) same profile (~0.2 %/column). Script: run/analysis/ghost_compare.py, ghost_compare.png.
  Inferred: an internal ghost of a plate tilted 4 deg along x would rotate by ~atan(0.72/4) -> dy ~5.6 px; not seen.
  A two-surface ghost with a fixed angle between the surfaces, or a readout copy, stays put to first order: the
  test does not separate those. Next: chief-ray tilt ALONG x (vertical) and moving the spot along x across a
  32-column block boundary.
- Axes: the detector y (rows) is horizontal in the lab (~X_F), x (columns) vertical (~Y_F). spot_vs_accel.py
  changed accordingly. The 17 Dec handout labels are swapped: the spot moves ~0.05 um VERTICALLY at 47 Hz and
  <= 0.015 um horizontally. Recomputed (PT lines, um): AVR off spot vertical 0.052-0.055 vs case Y_F 0.22-0.24
  (ratio 0.23), spot horizontal 0.015 vs case X_F 0.97-1.09 (0.015). AVR on (17 Dec and 22 Dec): spot vertical
  0.057-0.066 vs case Y_F 0.74-0.83; the AVR's 2f line appears on both (spot 0.03 vs case 0.62-0.68 um).
