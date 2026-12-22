"""AVR off vs on at 47 Hz: spot lines on the detector and displacement of the accelerometers recorded during each cube.
Frame rate measured per cube from the 100 Hz lamp ripple. Line rms = band +-1.5 Hz minus local floor, same for spot and accelerometer."""
import numpy as np, pandas as pd, os, warnings
from scipy.signal import welch
from spot_jitter import centroids
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
def pk(v,f0,w):
    n=len(v);F=np.fft.rfftfreq(32*n);A=np.abs(np.fft.rfft((v-v.mean())*np.hanning(n),32*n));m=np.where(abs(F-f0)<w)[0];return F[m[np.argmax(A[m])]]
def line(f,P,f0,w=1.5,g=8):
    df=f[1];m=abs(f-f0)<=w;s=(abs(f-f0)>w)&(abs(f-f0)<g);return np.sqrt(max(P[m].sum()*df-np.median(P[s])/.7*m.sum()*df,0))
rows=[];acc=[];S={}
for st in ('avron','avroff','avron2'):
    for i in range(3):
        nm=f'f47_{st}_{i:02d}';c=nm+'_centroid.csv'
        if not os.path.exists(c):
            x,y,F,s,h=centroids(f'../raw/{nm}.fits');pd.DataFrame(dict(frame=np.arange(len(x)),x_px=x,y_px=y,flux_ADU=F)).to_csv(c,index=False)
        d=pd.read_csv(c);fs=100/pk(d.flux_ADU.to_numpy(),.1,.004);r=dict(state=st,cube=i,fps=fs,flux=d.flux_ADU.mean(),x0=d.x_px.median(),y0=d.y_px.median())
        for a in 'xy':
            u=d[a+'_px'].to_numpy()*24;t=np.arange(len(u));u=u-np.polyval(np.polyfit(t,u,1),t);f,P=welch(u,fs,nperseg=2048,detrend='linear')
            S.setdefault((st,a),[]).append(np.interp(np.arange(1,490,.5),f,P));fl=np.median(P[f>250])/.95
            r.update({a+'_tot':u.std(),a+'_47':line(f,P,47),a+'_94':line(f,P,94),a+'_141':line(f,P,141),a+'_lt20':np.sqrt(max(0,(P[f<20]-fl).sum()*f[1]))})
        rows.append(r)
        p=f'../raw/accel_{nm}.csv'
        if os.path.exists(p):
            q=pd.read_csv(p);r={'state':st,'cube':i}
            for k in q.columns[1:]:
                f,P=welch(q[k].to_numpy(),2560,nperseg=5120);P=P*1e12/(2*np.pi*np.maximum(f,1))**4
                n=k.replace('_ms2','');r[n+'_47']=line(f,P,47);r[n+'_94']=line(f,P,94)
            acc.append(r)
T=pd.DataFrame(rows);A=pd.DataFrame(acc);pd.set_option('display.width',250,'display.max_columns',40)
for a in 'xy': T[a+'_PT']=np.sqrt(T[a+'_47']**2+T[a+'_94']**2+T[a+'_141']**2)
print(T.round(3).to_string());print(T.groupby('state',sort=False).mean().round(3).T.to_string());print(A.round(3).to_string());print(A.groupby('state',sort=False).mean().round(3).T.to_string())
T.to_csv('compare_spot.csv',index=False);A.to_csv('compare_accel.csv',index=False)
fig,ax=plt.subplots(2,1,figsize=(9,7),sharex=True);g=np.arange(1,490,.5)
for a,c,l in zip(ax,'xy',('x, columns (horizontal)','y, rows (vertical)')):
    for st,k,lab in (('avroff','C3','AVR off'),('avron','C0','AVR on, before'),('avron2','C2','AVR on, after')): a.loglog(g,np.sqrt(np.mean(S[st,c],0)),k,lw=.9,label=lab)
    a.set_ylabel('spot '+l+'\nASD [um/$\\sqrt{Hz}$]');a.grid(alpha=.3,which='both');a.legend()
ax[1].set_xlabel('frequency [Hz]');fig.suptitle('FREDA 20261217_spot: spot position on the detector, PT 47 Hz, gain 1, ~1000 fps, 3 x 4096 frames per state',fontsize=10);fig.tight_layout();fig.savefig('compare.png',dpi=110)
