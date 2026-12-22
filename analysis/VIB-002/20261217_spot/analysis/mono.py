"""Displacement from the single-axis sensor fixed on the bench (horizontal, perpendicular to the optical axis); column name camera_Y_F is the tool's default."""
import pandas as pd,numpy as np
from scipy.signal import welch
from compare import line
d=pd.read_csv('../raw/accel_mono_fixed_bench_X.csv')
for k in d.columns[1:]:
    f,P=welch(d[k].to_numpy(),2560,nperseg=5120);A=P.copy();P=P*1e12/(2*np.pi*np.maximum(f,1))**4
    print(k,'47: %.4f um  94: %.4f um'%(line(f,P,47),line(f,P,94)),'noise-equivalent in the 3 Hz band: 47 %.4f, 94 %.4f'%tuple(np.sqrt(np.median(P[(abs(f-c)>1.5)&(abs(f-c)<8)])/.7*3.5) for c in (47,94)))
