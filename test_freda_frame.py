"""Checks of freda_frame.py. Run: python test_freda_frame.py"""
import os
import tempfile

import numpy as np

import freda_frame as F


def test_matrix_is_a_rotation():
    for s in (1, -1):
        m = F.matrix(s)
        assert np.allclose(m @ m.T, np.eye(3)) and np.isclose(np.linalg.det(m), 1.0)


def test_sensor_axes_to_freda():
    out = F.to_freda(np.eye(3))                       # rows: unit x, y, z of the sensor
    assert np.allclose(out[0], [0, 0, 1])             # x -> +Z_F (arrow towards the camera)
    assert np.allclose(out[1], [1, 0, 0])             # y -> +X_F
    assert np.allclose(out[2], [0, 1, 0])             # z -> +Y_F (up)
    out = F.to_freda(np.eye(3), sign=-1)
    assert np.allclose(out[0], [0, 0, -1]) and np.allclose(out[1], [-1, 0, 0]) and np.allclose(out[2], [0, 1, 0])


def test_raw_columns():
    names = ['t_unix_s', 'ax_ms2', 'ay_ms2', 'az_ms2', 'chiller_ms2']
    data = np.array([[100.0, 1, 2, 3, 4]])
    n, d = F.convert_columns(names, data)
    assert n == ['t_unix_s', 'X_F_ms2', 'Y_F_ms2', 'Z_F_ms2', 'camera_Y_F_ms2'], n
    assert np.allclose(d, [[100, 2, 3, 1, 4]])


def test_spectrum_columns_are_permuted_not_signed():
    names = ['t_unix_s', 'window_s', 'f_Hz', 'x_ms2', 'y_ms2', 'z_ms2', 'total_ms2', 'camera_ms2', 'psdx_ms2^2/Hz']
    data = np.array([[1, 2, 47, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6]])
    n, d = F.convert_columns(names, data, sign=-1)
    assert n == ['t_unix_s', 'window_s', 'f_Hz', 'Z_F_ms2', 'X_F_ms2', 'Y_F_ms2', 'total_ms2', 'camera_Y_F_ms2',
                 'psdZ_F_ms2^2/Hz'], n
    assert np.allclose(d, data)


def test_convert_and_load_raw_files():
    with tempfile.TemporaryDirectory() as tmp:
        names = ['t_unix_s', 'ax_ms2', 'ay_ms2', 'az_ms2', 'camera_ms2']
        t = 1.8e9 + np.arange(10) / 2560
        a = np.column_stack([t, np.ones(10), 2 * np.ones(10), 3 * np.ones(10), 4 * np.ones(10)])
        F.write_csv(os.path.join(tmp, 'raw_2.csv'), names, a[5:])
        F.write_csv(os.path.join(tmp, 'raw_1.csv'), names, a[:5])
        d = F.load_raw(os.path.join(tmp, 'raw_*.csv'))
        assert np.allclose(np.diff(d['t_unix_s']), 1 / 2560, atol=2e-6)   # %.6f in the file
        assert np.allclose(d['X_F_ms2'], 2) and np.allclose(d['Y_F_ms2'], 3) and np.allclose(d['Z_F_ms2'], 1)
        assert np.allclose(d['camera_Y_F_ms2'], 4)
        d = F.load_raw(os.path.join(tmp, 'raw_*.csv'), t0=t[3] - 1e-4, t1=t[7] - 1e-4)   # half a sample before
        assert len(d['t_unix_s']) == 4
        out = F.convert_file(os.path.join(tmp, 'raw_1.csv'), os.path.join(tmp, 'out'))
        n, _ = F.read_csv(out)
        assert n == ['t_unix_s', 'X_F_ms2', 'Y_F_ms2', 'Z_F_ms2', 'camera_Y_F_ms2'], n


class FakeDAQ:
    """Read-only surface of webdaq.WebDAQ; fails if anything else is called."""
    def __init__(self, fs=2560.0, n_tot=30000):
        self.fs, self.n_tot = fs, n_tot
        i = np.arange(n_tot)
        self.data = np.column_stack([i, 10 * i, 100 * i, 1000 * i]).astype(float)   # in g

    def status(self):
        return {'sampleRate': self.fs, 'samplesAcquired': self.n_tot, 'startInfo': {'epochTime': 1.8e9}}

    def job_descriptor(self):
        return {'channels': [{'number': n, 'name': nm} for n, nm in
                             [(3, 'chiller'), (0, 'board_x'), (1, 'board_y'), (2, 'board_z')]]}

    def samples(self, start, count, nch):
        return self.data[start:start + min(count, 1000)]          # short reads, like the device

    def __getattr__(self, name):
        raise AssertionError(f'live() must not call {name}')


def test_live_is_read_only_and_in_freda_frame():
    daq = FakeDAQ()
    d = F.live(daq, 2.0)
    n = 5120
    start = daq.n_tot - n - 1280
    assert len(d['t_unix_s']) == n
    assert np.isclose(d['t_unix_s'][0], 1.8e9 + start / daq.fs)
    i = start + np.arange(n)
    assert np.allclose(d['Z_F_ms2'], i * F.G) and np.allclose(d['X_F_ms2'], 10 * i * F.G)
    assert np.allclose(d['Y_F_ms2'], 100 * i * F.G) and np.allclose(d['camera_Y_F_ms2'], 1000 * i * F.G)



def test_camera_axis_setting():
    names = ['t_unix_s', 'ax_ms2', 'ay_ms2', 'az_ms2', 'camera_ms2']
    n, d = F.convert_columns(names, np.array([[0.0, 1, 2, 3, 4]]), camera_axis='-Z_F')
    assert n[-1] == 'camera_Z_F_ms2' and d[0, -1] == -4          # raw: sign applied
    n, d = F.convert_columns(['f_Hz', 'x_ms2', 'y_ms2', 'z_ms2', 'camera_ms2'], np.array([[47.0, 1, 2, 3, 4]]),
                             camera_axis='-Z_F')
    assert n[-1] == 'camera_Z_F_ms2' and d[0, -1] == 4           # spectrum amplitude: no sign
    try:
        F.convert_columns(names, np.zeros((1, 5)), camera_axis='Q')
        assert False
    except ValueError:
        pass


def test_record_resume_no_duplicates():
    """Restarting record_freda on the same folder (crash/reboot) must not duplicate rows."""
    import os, tempfile, time as _t
    import record_freda as R

    class FakeDAQ:
        def __init__(self): self.n = 0
        def status(self):
            self.n += 2560
            return {'statusCode': 4, 'sampleRate': 2560.0, 'samplesAcquired': self.n,
                    'startInfo': {'epochTime': 1000.0}}
        def job_descriptor(self):
            return {'channels': [{'number': i, 'name': n} for i, n in
                                 enumerate(['board_x', 'board_y', 'board_z', 'camera'])]}
        def samples(self, start, n, nch):
            return np.tile(np.arange(start, start + n)[:, None], (1, nch)).astype(float)

    out = tempfile.mkdtemp()
    daq = FakeDAQ()
    R.run(daq, out, duration=0, poll=0, log=lambda m: None, until=_t.time() + 0.3)
    path = os.path.join(out, os.listdir(out)[0])
    with open(path, 'a') as f:                      # simulate a kill in the middle of a row
        f.write('1001.2')
    R.run(daq, out, duration=0, poll=0, log=lambda m: None, until=_t.time() + 0.3)
    t = np.loadtxt(path, delimiter=',', skiprows=1)[:, 0]
    assert len(t) > 2560 and np.all(np.diff(t) > 0)
    assert np.allclose(np.diff(t), 1 / 2560.0, atol=2e-5)          # times written with 10 us resolution


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
