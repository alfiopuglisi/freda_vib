# freda_vib: VibSpec for a WebDAQ-504

Vibration spectrum analyser for a PC connected to an MCC **WebDAQ-504** with a triaxial IEPE accelerometer
(default `192.168.30.61`, channels 0/1/2 = x/y/z) and a single-axis IEPE accelerometer (channel 3, on the camera,
`camera`), all 100 mV/g. It is a port of
[vibspec](https://github.com/alfiopuglisi/vibspec) (an Android app that does the same with the phone's
accelerometer) and has the same web page, analysis and HTTP API.

## Run

Double-click `vibspec.bat` (or the desktop shortcut). It starts the app and opens `http://localhost:8080`.
Close the window (or Ctrl+C) to quit: the WebDAQ job is stopped and its temporary log deleted.

`python vibspec.py --help` lists the options: `--host`, `--job` (default `freda`), `--channels` (triaxial,
default `0,1,2`), `--sensitivity` (triaxial, V/g, default 0.1 = 100 mV/g), `--extra` (single-axis channel,
default `3`, `none` to disable), `--extra-name`, `--extra-sensitivity` (default 0.1 V/g), `--vertical` (sensor
axis pointing up, default `z`), `--port`, `--bind 0.0.0.0` (let other computers open the page; no password),
`--rotate-min`, `--min-free-mb`, `--snapshots`, `--datadir`, `--min-free-gb`. The sensitivities are written into the `freda` job on every
start: the WebDAQ converts volts to g with them, so a wrong value scales every amplitude.

### Changing the WebDAQ address

The WebDAQ address is set on the WebDAQ itself. If it changes, the app
cannot reach it ("WebDAQ error: ... timed out" on the page). To use the new address:

1. Check that the PC can reach it: open `http://<new address>` in a browser, and the WebDAQ page must appear.
   If it does not, the PC has no address on that network (`ipconfig` lists the PC's addresses; the first
   three numbers must match the WebDAQ's, e.g. `192.168.30.x`).
2. Close the app (its black window).
3. Open `vibspec.py` with a text editor (Notepad is fine), search for `'--host'` and change the address in
   `default='192.168.30.61'`. Keep the quotes. Save.
4. Start the app again from the desktop icon.

To try another address just once, without editing anything, run from a terminal in this folder:
`vibspec.bat --host 192.168.x.y`. If the WebDAQ was left running the `freda` job (e.g. it changed address
while the app was recording), the app leaves it alone until you press **Start** on its page (see below).

Only one copy runs at a time: starting it again (e.g. double-clicking the shortcut twice) just opens the page
of the running one. If `freda` is already running on the WebDAQ (another copy on another PC, or a copy that
was killed), the app does not touch it until you press **Start** on its page.

Needs Python 3.8+ with numpy, requests and matplotlib (Anaconda has them).

## What it shows

- **Spectrum** of x, y, z and |xyz|, log or linear, in m/s², mg, mm/s or µm, as *sine peak amplitudes*.
- **Averaging** 0.1–10 s (Welch, Hann, 50% overlap), resolution 1 Hz by default (0.1–20 Hz settable),
  range default 1–100 Hz, sample rate 1280–10240 Hz.
- **Peaks** (up to 5, above 10× the median noise power): interpolated frequency, amplitude per axis, total,
  and the **3-D vibration direction** (principal axis of the band-limited covariance) with azimuth/elevation,
  angle from vertical and linearity (1 = straight line, 0.5 = planar, 0.33 = isotropic).
- **Single-axis channel** (`camera`): its spectrum is drawn as an extra line, with its band RMS and its
  amplitude at each peak; it is not used for the 3-D direction. The **camera** checkbox in Settings turns it
  off/on: unticked, channel 3 is removed from the WebDAQ job (the acquisition restarts, a few seconds are
  lost). The choice is remembered.
- **Download raw data (CSV)**: the time samples (m/s², all channels) of the window the spectrum on screen
  was computed from, also when held; same format as a snapshot's `_raw.csv`.
- **Save data (CSV)** checkbox: continuous recording to `--datadir` (default `D:\freda_vib_data`), one folder
  per day and a new pair of files every hour (and whenever the channels change):
  - `raw_YYYYMMDD_HHMMSS.csv`: `t_unix_s,ax_ms2,ay_ms2,az_ms2,camera_ms2`, every sample;
  - `spectrum_YYYYMMDD_HHMMSS.csv`: `t_unix_s,window_s,f_Hz,x_ms2,y_ms2,z_ms2,total_ms2,camera_ms2`, one
    spectrum (sine peak amplitudes in m/s², band fmin–fmax) for every consecutive averaging window, one row per
    frequency.

  `t_unix_s` is seconds since 1970 UTC (`pandas.to_datetime(t, unit='s')`), accurate to ~0.1 s in absolute terms;
  within a run the sample spacing is exact. The WebDAQ job restarts every 10 minutes, so there is a gap of a few
  seconds there. At 2560 Hz with 4 channels this is about 13 GB/day raw + 2.3 GB/day spectra (1–200 Hz, 2 s).
  Recording stops by itself below `--min-free-gb` (default 20) free on that disk. The choice is remembered.
- **Snapshots** (with a start delay, so you can walk away): saved in `snapshots/vib_YYYYMMDD_HHMMSS/` as
  `_plot.png`, `_summary.txt`, `_spectrum.csv`, `_raw.csv`, downloadable from the page (also as zip).

Differences from the phone app: the IEPE inputs are AC coupled, so gravity is not measured; the vertical is
assumed along the sensor axis given by `--vertical`.

HTTP API (all GET): `/api/status`, `/api/data`, `/api/start`, `/api/stop`, `/api/hold?on=1`,
`/api/snapshot?delay=S`, `/api/cancel`, `/api/set?avg=&res=&fmin=&fmax=&unit=ACC|MG|VEL|DISP&log=1&peaks=&rate=&delay=&autostart=&extra=0|1&record=0|1`,
`/api/snapshots`, `/api/raw.csv` (samples of the window on screen), `/files/<snapshot>/<file>`, `/files/<snapshot>.zip`.

## How it talks to the WebDAQ

- On start it creates/updates the job `freda` on the WebDAQ (ch 0–3, IEPE, chosen rate, logging into
  `/storage/data/freda/`) and runs it alone, like "Start job" in the WebDAQ page. Other saved jobs are not
  touched; if another job is running, the app refuses to start.
- Live samples (`/api/v1.0/schedule/jobs/freda/samples/<start>/<count>/bin`, float64 in g) are only served
  while the job logs to disk, and the WebDAQ storage is small (~290 MB free; 2560 Hz × 4 ch ≈ 300 MB/h).
  So the app restarts the job every 10 minutes (`--rotate-min`, or earlier below `--min-free-mb`) and
  deletes `/storage/data/freda/` on every start/stop. A restart drops a few seconds of data.

## FREDA frame (`freda_frame.py`)

Converts the accelerometer data to the FREDA interface coordinate system (ESO CAD-146118 rev 2.1, [AD4] of the FREDA
requirements): **Z_F** optical axis, positive along the light (into the camera); **Y_F** vertical, up; **X_F**
horizontal in the detector plane, right-handed. REQ-FRE-033 limits the detector vibration along X_F and Y_F
(< 1 um rms each). With the Arcetri layout (checked 2026-12-11) triaxial x -> Z_F (x arrow towards the camera),
y -> X_F, z -> Y_F; the single-axis on top of the camera case -> Y_F. If a sensor is moved, check the layout and
`BENCH_X_SIGN` in the file (or pass `--sign`).

- `python freda_frame.py convert D:\freda_vib_data\20261211\raw_*.csv --out <folder>`: `raw_*.csv` and
  `spectrum_*.csv` from **Save data** -> `*_freda.csv` with columns `X_F_ms2, Y_F_ms2, Z_F_ms2, camera_Y_F_ms2`
  (raw samples are rotated as vectors; spectrum amplitudes are only relabelled). The inputs are not modified.
- `python freda_frame.py live --seconds 10 [--out file.csv]`: last seconds of the running job, RMS and main lines per
  FREDA axis. **Read only** (GET requests only): it never starts, stops or edits the job, so it can run on any PC
  next to vibspec. The job restarts every 10 minutes, so ask for less than that.
- `from freda_frame import load_raw; d = load_raw('D:/freda_vib_data/20261211/raw_*.csv', t0=..., t1=...)`: dict of
  arrays in the FREDA frame, for analysis scripts.
- `python test_freda_frame.py` checks it.
- `python record_freda.py --out <folder> [--duration S]`: continuous recording of the running job in the FREDA
  frame, read only like `live`, to `raw_freda_<UTC start of the job run>.csv` (`t_unix_s, X_F_ms2, Y_F_ms2, Z_F_ms2,
  camera_Y_F_ms2`, `%.5f`/`%.6g`), one file per job run. It follows the 10-minute job restarts of vibspec (a few
  seconds lost, reported on stdout) and also downloads what the job has logged before it starts. Disk use about
  0.55 GB/h. vibspec must be running: it keeps the WebDAQ storage from filling up.
- Single-axis sensor: `CAMERA_AXIS` in `freda_frame.py` (default `Y_F`, on top of the case) or `--camera-axis`
  (`convert`, `live`, `record_freda.py`): the FREDA axis its + direction (base to top) points to, e.g. `Z_F` on the
  back face of the camera, `-Z_F` if the top points to the window.

## Files

- `analyzer.py`: Welch spectrum, peaks, direction (numpy port of vibspec `Analyzer.kt`); `test_analyzer.py`
  checks it on synthetic data (`python test_analyzer.py`).
- `webdaq.py`: WebDAQ REST client.
- `recorder.py`: hourly CSV recording of raw samples and spectra.
- `vibspec.py`: acquisition + analysis threads, snapshots, HTTP server.
- `freda_frame.py`: data in the FREDA frame (see above); `test_freda_frame.py` checks it.
- `record_freda.py`: read-only continuous recording in the FREDA frame.
- `index.html`: the page (no external resources).
