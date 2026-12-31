"""reference.c on the nine recordings, pickup mix against microphone"""
import os,sys,warnings
W=os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct'); sys.path.insert(0,W+'/learn')
from gs import *
import eval as EV
from multiprocessing import Pool
L=os.path.expanduser('~/Desktop/hxtra/local/')
P=takes([L+'suboct-real',L+'suboct-real-strum/6string'])
M={t[0]:t for t in takes([L+'guitarset-audio/wav',L+'suboct-real/annotation.zip'])}
if __name__=="__main__":
    so=build(BLOCK+'reference.c')
    pairs=[(p,M[p[0]]) for p in P]
    with Pool(4) as pool:
        R=pool.map(EV.job,[(t,[so]) for pr in pairs for t in pr],chunksize=1)
    A=[R[i][0] for i in range(0,len(R),2)]; B_=[R[i][0] for i in range(1,len(R),2)]
    EV.table(A,'pickup mix'); EV.table(B_,'microphone',A)
    for p,m in pairs:
        x=load(p)[0]; z=load(m)[0]; n=min(len(x),len(z)); a=x[:n].astype(float); b=z[:n].astype(float)
        c=np.fft.irfft(np.fft.rfft(b,2*n)*np.conj(np.fft.rfft(a,2*n))); lag=np.r_[c[-960:],c[:960]]; k=int(np.argmax(np.abs(lag)))-960
        fr=np.fft.rfftfreq(n,1/48000); F=lambda s:np.abs(np.fft.rfft(s))**2
        def band(s,lo,hi): S=F(s); return 10*np.log10(S[(fr>=lo)&(fr<hi)].sum()/S.sum()+1e-12)
        print(f"{p[0]:26s} length {len(x)/48000:5.1f}/{len(z)/48000:5.1f} s, mic lags {k/48:5.1f} ms | 40-80 Hz {band(a,40,80):5.1f}/{band(b,40,80):5.1f}, 80-200 {band(a,80,200):5.1f}/{band(b,80,200):5.1f}, 200-600 {band(a,200,600):5.1f}/{band(b,200,600):5.1f} dB of all")
