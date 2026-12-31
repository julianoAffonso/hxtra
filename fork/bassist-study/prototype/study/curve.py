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
print('delay = skip 15 ms + window; rule pk (phase), root 0.75, hexp 0, pen 0.5. right-note share; real takes (true stroke times; tune / held-out) and simulated ringing lines (spacing)')
for delay in (30,50,80,120):
    Lw=(delay-15)/1000.0
    fn=lambda x,t,last=None,**k:T.pitch_pk(x,t,L=Lw,skip=0.015,last=last,hexp=0.0,root_r=0.75)
    a=E.run(fn,E.TUNE); b=E.run(fn,E.HELD); out=[]
    for sp,L_ in lines.items():
        ok=n=0
        for seq,x in L_:
            for i in range(20):
                m=T.pitch_pk(x,0.1+i*sp-0.018,L=min(Lw,sp+0.02),skip=0.015,hexp=0.0,root_r=0.75); ok+=m==int(round(69+12*np.log2(seq[i]/440))); n+=1
        out.append('line %d ms %.0f%%'%(sp*1000,100*ok/n))
    print('delay %3d ms: tune %2.0f%% (nb %d, chord %d, oct %d, other %d) | held %2.0f%% (nb %d, chord %d, oct %d, other %d) | %s'%(delay,100*a[1].get('right',0)/a[0],a[1].get('neighbour',0),a[1].get('chordtone',0),a[1].get('octave',0),a[1].get('other',0),100*b[1].get('right',0)/b[0],b[1].get('neighbour',0),b[1].get('chordtone',0),b[1].get('octave',0),b[1].get('other',0),' | '.join(out)),flush=True)
