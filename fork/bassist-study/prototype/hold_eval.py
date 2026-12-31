"""python -I hold_eval.py [voices.py]: how far the level of a held note falls, dB re its level at 100 ms (median over notes; six takes), per voice."""
import os,sys,types; D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
import numpy as np, track as T
from multiprocessing import Pool
V=types.ModuleType("o"); V.__file__=D+"/voices.py"; exec(compile(open(sys.argv[1] if len(sys.argv)>1 else D+"/voices.py").read().split("if __name__")[0],"o","exec"),V.__dict__)
AT=(200,400,700,1000,1500); VS=("precision","acoustic","moog")
def f(k):
    x=T.get(k)[0]; pre=T.pieces(x,180.0); R=[]
    for v in VS:
        d={}; y=V.bass(x,v,pre=pre,dbg=d); g=d["ages"]*1000; j=np.r_[0,np.nonzero((np.diff(g)<0)|(np.abs(np.diff(d["f0"]))>3))[0]+1,len(g)]; q=len(y)//len(g); e=np.sqrt(np.convolve(y**2,np.ones(2400)/2400,"same"))[::q][:len(g)]; L=20*np.log10(e+1e-6); r=[]
        for a,b in zip(j[:-1],j[1:]):
            o=int(.1*V.FD); r.append([L[a+int(t*V.FD/1000)]-L[a+o] if a+int((t+40)*V.FD/1000)<b else np.nan for t in AT])
        R.append(np.array(r))
    return R
if __name__=="__main__":
    with Pool(6) as p: Q=p.map(f,["seen:chords_E","seen:low_strings_E","seen:s6_ss107","seen:rock_A","seen:s6_rock90","new:00_SS1-68-E_comp"])
    for i,v in enumerate(VS): z=np.vstack([r[i] for r in Q]); print(v.ljust(10)," ".join(f"{t} ms {np.nanmedian(z[:,n]):5.1f} (p10 {np.nanpercentile(z[:,n],10):5.1f}, n {np.sum(~np.isnan(z[:,n]))})" for n,t in enumerate(AT)))
