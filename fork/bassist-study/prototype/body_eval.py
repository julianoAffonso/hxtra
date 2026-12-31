"""python -I body_eval.py: the Body knob on six takes: loudness against the middle (LU), mids (250-400 Hz) and centroid at 0, 5, 10."""
import os,sys; D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
import numpy as np, track as T, voices as V
from multiprocessing import Pool
from scipy.signal import sosfilt, tf2sos
FS=48000; src=open(D+"/chain_tour.py").read(); exec(src[src.index("_PRE ="):src.index("r = lambda")])
def f(k):
    x=T.get(k)[0]; pre=T.pieces(x,180.0); R=[]
    for v in V.VOICE:
        for b in (0.,2.5,5.,7.5,10.):
            y=V.bass(x,v,pre=pre,body=b); s=np.abs(np.fft.rfft(y))**2; q=np.fft.rfftfreq(len(y),1/FS); R.append((lufs(y),10*np.log10(s[(q>=250)&(q<400)].sum()/s.sum()),(s*q).sum()/s.sum(),np.abs(y).max()))
    return R
if __name__=="__main__":
    with Pool(6) as p: R=np.mean(p.map(f,["seen:chords_E","seen:s6_rock142","seen:s6_ss107","seen:rock_A","seen:bossa_E","new:00_SS1-68-E_comp"]),0).reshape(-1,5,4)
    for v,r in zip(V.VOICE,R): print(v.ljust(10),"loudness",np.round(r[:,0]-r[2,0],1),"mids",np.round(r[:,1],1),"centroid",np.round(r[:,2]),"peak",np.round(r[:,3],2))
