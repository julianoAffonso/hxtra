import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, transcribe as T, synth_fast as SF
FS=48000
rule=sys.argv[1]; skip=float(sys.argv[2]); Lw=float(sys.argv[3])
pool=[82.4,87.3,92.5,98.0,103.8,110.0,116.5,123.5,130.8,138.6,146.8]
rng=np.random.RandomState(5)
def mkline(seq,sp,amps):
    T_=sp*len(seq)+0.6; y=np.zeros(int(T_*FS))
    for i,(f,a) in enumerate(zip(seq,amps)):
        s=SF.pluck(f,T_-i*sp)*a; i0=int((0.1+i*sp)*FS); y=np.concatenate([y,np.zeros(max(0,i0+len(s)-len(y)))]); y[i0:i0+len(s)]+=s
    return 0.5*y/np.abs(y).max()
for sp in (0.15,0.12,0.10):
    art=ok=n=extra=0
    for k in range(3):
        seq=[pool[i] for i in rng.randint(0,len(pool),20)]
        for j in range(1,20):
            while seq[j]==seq[j-1]: seq[j]=pool[rng.randint(0,len(pool))]
        x=mkline(seq,sp,0.6+0.4*rng.rand(20)); notes=T.transcribe(x,rule,Lw,skip=skip)
        for i in range(20):
            t=0.1+i*sp; m=int(round(69+12*np.log2(seq[i]/440)))
            c=[q for q in notes if -0.03<q[3]-t<0.05]; art+=len(c)>0; ok+=any(q[4]==m for q in c); n+=1
        extra+=len(notes)-sum(1 for i in range(20) if any(-0.03<q[3]-(0.1+i*sp)<0.05 for q in notes))
    print('%s skip %d L %d | spacing %3d ms ringing: re-articulated %d/%d = %3.0f%% | right note %d/%d = %3.0f%% | extra notes %d'%(rule,skip*1000,Lw*1000,sp*1000,art,n,100*art/n,ok,n,100*ok/n,extra),flush=True)
