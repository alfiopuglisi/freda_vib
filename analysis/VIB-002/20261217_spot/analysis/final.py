"""Spot jitter with the frame rate measured on the data (100 Hz mains ripple of the flux). Uses *_centroid.csv.
Line rms: PSD +-1.5 Hz around the peak minus the local floor. Writes spot_lines.csv, spot_jitter.png"""
import numpy as np, pandas as pd, glob
from scipy.signal import welch
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
def pk(v, f0, w):
    n=len(v); F=np.fft.rfftfreq(32*n); A=np.abs(np.fft.rfft((v-v.mean())*np.hanning(n),32*n)); m=np.where(abs(F-f0)<w)[0]; return F[m[np.argmax(A[m])]]
fig,ax=plt.subplots(2,1,figsize=(9,7),sharex=True); rows=[]; PP={'x':0,'y':0}; fl=sorted(glob.glob('f47_avron_0?_centroid.csv'))
for p in fl:
    d=pd.read_csv(p); c100=pk(d.flux_ADU.to_numpy(),.1,.004); fx=pk(d.x_px.to_numpy(),.047,.002); fx2=pk(d.x_px.to_numpy(),.094,.002)
    print(p[:12],'fps from 100 Hz: %.2f | from PT 46.995: %.2f | x 2nd line at %.3f Hz if fps=1000'%(100/c100,46.995/fx,fx2*1000))
    fs=1000.
    for c in 'xy':
        u=(d[c+'_px']-d[c+'_px'].mean()).to_numpy()*24; t=np.arange(len(u)); u-=np.polyval(np.polyfit(t,u,1),t)
        f,P=welch(u,fs,nperseg=2048,detrend='linear'); df=f[1]; PP[c]=PP[c]+P/len(fl)
        def line(f0,w=1.5,g=8):
            m=abs(f-f0)<=w; s=(abs(f-f0)>w)&(abs(f-f0)<g); e=P[m].sum()*df-np.median(P[s])/.7*m.sum()*df; return np.sqrt(max(e,0))
        fl0=np.median(P[f>250])/.95
        rows.append(dict(cube=p[:12],axis=c,total=u.std(),l47=line(46.995),l94=line(93.9),l141=line(141),l50=line(50.3,.8,3),below20=np.sqrt(max(0,(P[(f<20)]-fl0).sum()*df)),white=np.sqrt(fl0*fs/2),minus_white=np.sqrt(max(0,u.var()-fl0*fs/2))))
T=pd.DataFrame(rows); T.to_csv('spot_lines.csv',index=False); print(T.round(4).to_string()); print(T.groupby('axis').mean(numeric_only=True).round(4).to_string())
for a,c,l in zip(ax,'xy',('columns (horizontal)','rows (vertical)')):
    a.loglog(f[1:],np.sqrt(PP[c][1:]),lw=.9); a.set_ylabel(f'spot {c}, {l}\nASD [um/$\\sqrt{{Hz}}$]'); a.grid(alpha=.3,which='both')
    for k in (46.995,93.9): a.axvline(k,c='k',ls=':',lw=.7)
ax[1].set_xlabel('frequency [Hz] (dotted: 47.0 and 93.9 Hz)'); fig.suptitle('FREDA 20261217_spot: spot position on the detector, PT 47 Hz, AVR on, gain 1, 1000 fps, 3 x 4096 frames',fontsize=10); fig.tight_layout(); fig.savefig('spot_jitter.png',dpi=110)
# centroid noise expected: e- = 1.48 e/ADU (ESO #012), sigma 1.66 px, RON ~26 ADU/px over ~113 px
N=280400*1.48; s=1.66; ron=26*1.48; print('photon %.3f um, read noise %.3f um per frame'%(24*s/np.sqrt(N),24*ron*np.sqrt(np.pi*6**4/4)/N))
