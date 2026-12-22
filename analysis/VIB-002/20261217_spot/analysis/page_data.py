"""Spectra and mean spot image for the VIB-002 report page (page_data.json)."""
import json,numpy as np,pandas as pd
from astropy.io import fits
from scipy.signal import welch
from compare import S
g=np.arange(1,490,.5);o={}
for st in ('avron','avroff','avron2'):
    for a in 'xy': o[st+a]=[float('%.3g'%v) for v in np.sqrt(np.mean(S[st,a],0))*1000]
a=fits.getdata('../raw/look_00.fits').astype(float).mean(0);b=np.median(a[60:85,145:178]);o['img']=[[int(v) for v in r] for r in a[106:128,150:173]-b]
json.dump(o,open('page_data.json','w'),separators=(',',':'))
