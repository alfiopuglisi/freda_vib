"""Continuous recording of the running WebDAQ job in the FREDA frame, read only.

  python record_freda.py --out <folder> [--host 192.168.30.61] [--duration 3600]

Polls the job that is already running (started by vibspec) and appends every new sample to
<out>/raw_freda_<YYYYmmdd_HHMMSS>.csv (t_unix_s, X_F_ms2, Y_F_ms2, Z_F_ms2, camera_Y_F_ms2; one file per job run,
named after its UTC start). GET requests only: it never starts, stops or edits the job, so it can run on any PC next
to vibspec. When vibspec restarts the job (every 10 min) the log on the WebDAQ is wiped and a few seconds are lost:
the gap shows in t_unix_s and is reported on stdout. Restarting it on the same folder resumes the current file
without duplicating rows; --until gives an absolute end time that survives restarts.
"""
import argparse
import os
import time

import numpy as np

import freda_frame as F
from webdaq import WebDAQ

CHUNK = 25600          # samples per request


def resume_cursor(path, t0, fs):
    """Sample index after the last complete row of an existing file of this job run (0 if new).

    Lets the recorder be restarted (crash, reboot) without duplicating rows: a partial last line
    left by a kill is cut off first."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return 0
    with open(path, 'rb+') as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - 4096))
        tail = f.read()
        if not tail.endswith(b'\n'):                      # partial row from a kill: drop it
            cut = tail.rfind(b'\n')
            f.truncate(size - len(tail) + cut + 1)
            tail = tail[:cut + 1]
    rows = tail.strip().splitlines()
    if not rows:
        return 0
    try:
        t_last = float(rows[-1].split(b',')[0])
    except ValueError:                                     # only the header
        return 0
    return int(round((t_last - t0) * fs)) + 1


def run(daq, out, duration, poll=2.0, margin_s=0.5, log=print, camera_axis=F.CAMERA_AXIS, until=None):
    os.makedirs(out, exist_ok=True)
    t_end = until if until else (time.time() + duration if duration else None)
    key = None
    f = names = None
    cursor = 0
    nch = 0
    last_t = None
    total = 0
    while t_end is None or time.time() < t_end:
        try:
            st = daq.status()
            if st.get('statusCode') != 4:          # not acquiring (job restarting)
                time.sleep(poll)
                continue
            fs, n_tot, t0 = float(st['sampleRate']), int(st['samplesAcquired']), float(st['startInfo']['epochTime'])
            if (t0, fs) != key or n_tot < cursor:     # new job run
                chans = sorted(daq.job_descriptor()['channels'], key=lambda c: c['number'])
                nch = len(chans)
                raw = ['t_unix_s'] + [{'board_x': 'ax', 'board_y': 'ay', 'board_z': 'az'}.get(c['name'], c['name'])
                                      + '_ms2' for c in chans]
                names, _ = F.convert_columns(raw, np.zeros((1, len(raw))), camera_axis=camera_axis)
                if f:
                    f.close()
                path = os.path.join(out, time.strftime('raw_freda_%Y%m%d_%H%M%S.csv', time.gmtime(t0)))
                cursor = resume_cursor(path, t0, fs)
                f = open(path, 'a')
                if f.tell() == 0:
                    f.write(','.join(names) + '\n')
                key = (t0, fs)
                if cursor:
                    log(f'{time.strftime("%H:%M:%S")} resuming {path} at sample {cursor}')
                if last_t is not None:
                    log(f'{time.strftime("%H:%M:%S")} new job run, gap {t0 - last_t:.1f} s -> {path}')
                else:
                    log(f'{time.strftime("%H:%M:%S")} recording -> {path}')
            avail = n_tot - int(margin_s * fs)
            while cursor < avail:
                a = daq.samples(cursor, min(CHUNK, avail - cursor), nch)
                if len(a) == 0:
                    break
                t = t0 + (cursor + np.arange(len(a))) / fs
                _, d = F.convert_columns(raw, np.column_stack([t, a * F.G]), camera_axis=camera_axis)
                np.savetxt(f, d, delimiter=',', fmt=['%.5f'] + ['%.6g'] * (d.shape[1] - 1))
                cursor += len(a)
                total += len(a)
                last_t = t[-1]
            f.flush()
        except Exception as e:                      # WebDAQ busy/restarting: retry
            log(f'{time.strftime("%H:%M:%S")} {type(e).__name__}: {e}')
        time.sleep(poll)
    if f:
        f.close()
    log(f'done, {total} samples')
    return total


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--host', default='192.168.30.61')
    ap.add_argument('--job', default='freda')
    ap.add_argument('--out', required=True)
    ap.add_argument('--duration', type=float, default=0, help='seconds, 0 = until Ctrl+C')
    ap.add_argument('--until', default=None, help='absolute UTC end, e.g. 2026-12-16T07:00:00Z (survives restarts)')
    ap.add_argument('--camera-axis', default=F.CAMERA_AXIS, help='FREDA axis of the single-axis sensor, e.g. Y_F, Z_F')
    a = ap.parse_args(argv)
    try:
        until = None
        if a.until:
            import datetime as dt
            until = dt.datetime.fromisoformat(a.until.replace('Z', '+00:00')).timestamp()
        run(WebDAQ(a.host, a.job), a.out, a.duration, log=lambda m: print(m, flush=True), camera_axis=a.camera_axis,
            until=until)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
