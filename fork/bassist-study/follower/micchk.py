from srcdiff import *
import eval as EV
from scipy.signal import butter,sosfilt
def lv(x):
    lp=sosfilt(butter(4,180,fs=48000,output='sos'),x); r=lambda v:20*np.log10(np.sqrt(np.mean(v**2)))
    e=np.array([np.sqrt(np.mean(lp[i:i+4800]**2)) for i in range(0,len(lp)-4800,4800)])
    return r(x), r(lp), 20*np.log10(np.percentile(e,95)), 20*np.log10(np.percentile(e,10)+1e-9), 20*np.log10(np.abs(x).max()/np.percentile(np.abs(x),99.9))
if __name__=="__main__":
    so=build(BLOCK+'reference.c')
    for p in P:
        a=load(p)[0].astype(float); b=load(M[p[0]])[0].astype(float)
        print(f"{p[0][:18]:18s} rms/lp/p95/p10/crest  pickup {' '.join('%.0f'%v for v in lv(a))} | mic {' '.join('%.0f'%v for v in lv(b))}")
    for g in (1,2,4,8):
        out=[[],[]]
        for p in P:
            for j,t in enumerate((p,M[p[0]])):
                x,nts,part=load(t); z=np.ascontiguousarray(x*g,np.float32); y,d=run(so,z); out[j].append(measures(z,nts,part,y,d,strokes_of(d)))
        for j,n in enumerate(('pickup','mic')): EV.table(out[j],f'{n} x{g}')
