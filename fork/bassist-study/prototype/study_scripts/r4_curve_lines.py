import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts'); sys.path.insert(0,'r4')
import numpy as np, transcribe as T, synth_fast as SF, eval5 as E
FS=48000
pool=[82.4,87.3,92.5,98.0,103.8,110.0,116.5,123.5,130.8,138.6,146.8]
rng=np.random.RandomState(11)
def mkline(seq,sp,amps):
    T_=sp*len(seq)+0.6; y=np.zeros(int(T_*FS))
    for i,(f,a) in enumerate(zip(seq,amps)):
        s=SF.pluck(f,T_-i*sp)*a; i0=int((0.1+i*sp)*FS); y=np.concatenate([y,np.zeros(max(0,i0+len(s)-len(y)))]); y[i0:i0+len(s)]+=s
    return 0.5*y/np.abs(y).max()
lines={}
for sp in (0.20,0.15,0.12):
    L_=[]
    for k in range(3):
        seq=[pool[i] for i in rng.randint(0,len(pool),20)]
        for j in range(1,20):
            while seq[j]==seq[j-1]: seq[j]=pool[rng.randint(0,len(pool))]
        L_.append((seq,mkline(seq,sp,0.6+0.4*rng.rand(20))))
    lines[sp]=L_
