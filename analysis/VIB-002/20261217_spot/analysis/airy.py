"""Radial profile of the mean spot and pixel-integrated Airy fit; F-number expected from the iris distance."""
import numpy as np, os
from astropy.io import fits
from scipy.special import j1
from scipy.optimize import least_squares
H=os.path.dirname(os.path.abspath(__file__))
a=fits.getdata(H+'/../raw/look_00.fits').astype(float); a=a[a.std(axis=(1,2))>0].mean(0)
y0,x0=116,161; h=14; s=a[y0-h:y0+h+1,x0-h:x0+h+1]; yy,xx=np.mgrid[-h:h+1,-h:h+1]
bg=np.median(np.r_[a[60:85,x0-h:x0+h+1].ravel(),a[150:175,x0-h:x0+h+1].ravel()]); s=s-bg
o=(np.arange(5)-2)/5
def airy(p):
    A,cx,cy,r1,b=p; m=0
    for dx in o:
        for dy in o:
            r=np.hypot(xx+dx-cx,yy+dy-cy)*3.8317/r1+1e-9; m=m+(2*j1(r)/r)**2
    return A*m/25+b
f=least_squares(lambda p:(airy(p)-s).ravel()/(30+.03*abs(s).ravel()),[s.max(),0,0,4,0],loss='soft_l1'); p=f.x
print('Airy fit: peak %.0f ADU, centre (%.2f,%.2f), first dark radius %.2f px = %.0f um'%(p[0],x0+p[1],y0+p[2],p[3],p[3]*24))
r=np.hypot(xx-p[1],yy-p[2]); m=airy(p)
for k in np.arange(0,12,.5):
    q=(r>=k)&(r<k+.5)
    if q.any(): print('r %.1f-%.1f  data %8.1f  model %8.1f ADU'%(k,k+.5,s[q].mean(),m[q].mean()))
for L in (115,120): print('iris to detector %d mm in air:'%L,{w:'%.2f px'%(1.22*w*L/3.3/24) for w in (1.3,1.65,2.2)},'iris needed at 1.65 um: %.2f mm'%(1.22*1.65*L/(p[3]*24)))
