"""Displacement at the PT lines from the live accelerometer readings taken before the first cubes (triaxial on the case)."""
import pandas as pd,numpy as np,glob
from scipy.signal import welch
for p in sorted(glob.glob('../raw/accel_live_*.csv')):
    d=pd.read_csv(p); t=d.t_unix_s
    for c in ('X_F_ms2','Y_F_ms2','Z_F_ms2'):
        f,P=welch((d[c]-d[c].mean()).to_numpy(),2560,nperseg=10240); w=1/(2*np.pi*np.maximum(f,1))**4
        L=lambda a,b:1e6*np.sqrt((P*w)[(f>=a)&(f<=b)].sum()*.25)
        print(pd.Timestamp(t[0],unit='s').strftime('%H:%M:%S'),c,'disp um: 47 %.3f  94 %.3f  141 %.3f  20-640 %.3f'%(L(45,49),L(91,97),L(139,143),L(20,640)))
