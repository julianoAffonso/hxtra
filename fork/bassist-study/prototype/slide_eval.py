"""python -I slide_eval.py <suboct dir> <key> <voices file>: changes of note after 80 ms, how many follow a played note, and the ms spent sliding."""
import os,sys,types; D=sys.argv[1]; sys.path.insert(0,D); import numpy as np, track as T
f=sys.argv[3]; V=types.ModuleType("v"); V.__file__=D+"/voices.py"; exec(compile(open(f).read().split("if __name__")[0],f,"exec"),V.__dict__)
k=sys.argv[2]; x,nts=T.get(k); d={}; V.bass(x,"precision",pre=T.pieces(x, 180.0, half=float(os.environ.get('HALF', 14))),dbg=d); g=d["ages"]; A=d["A"]; w=12*np.log2(np.maximum(np.diff(d["ph"],prepend=0)*6000/np.pi,20)/55); pk=A.max()
on=np.array(sorted(q.t for q in nts if q.f0<=235))
c=np.r_[w[60:],[w[-1]]*60]-w; i=0; n=len(w); u=[0,0,0]; s=0; T0=[]
while i<n-60:
    if abs(c[i])>.9:
        t=(i+60)/6000
        if A[i:i+60].mean()>.1*pk and g[i+60]>.08: u[0]+=1; ok=len(on) and np.abs(on-t+.04).min()<.09; u[1]+=bool(ok); T0+=[] if ok else [round(t,2)]
        if A[i:i+60].mean()>.1*pk: s+=(np.abs(np.diff(w[max(0,i-150):i+210]))>.004).sum()/6
        i+=240
    else: i+=1
print("L",k,*u[:2],round(s),sep="|")
if k in("seen:s6_ss107","seen:s6_rock142","seen:chords_E"): print("AT",k,[t for t in T0 if t<6.2])
