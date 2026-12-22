"""Record cubes with the camera setup as it is (no setup command). python rec.py <n_frames> <label> [repeat]"""
import sys, os, time, fredalab as fl
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'raw')
n, lab, rep = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1
assert fl.lock_info() is None, fl.lock_info()
fl.check_acquiring()
with fl.camera_session('VIB-001 spot jitter: record only, setup unchanged'):
    for i in range(rep):
        t = time.time(); a = fl.read_acq_stats()
        p = fl.record_cube(None, n, timeout_ms=120000, local_path=os.path.join(R, f'{lab}_{i:02d}.fits'), keep_local=True)
        b = fl.read_oldb(['acq_lost_frames', 'acq_frame_rate', 'pt_vibration_rms', 'pt_vibration_cfg', 'pt_frequency'])
        print(p, f'{time.time()-t:.1f}s', 'lost before', a['acq_lost_frames'].value, {k: v.value for k, v in b.items()}, flush=True)
print('lock after', fl.lock_info())
