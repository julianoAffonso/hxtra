"""python -I mute_eval.py <take> [voices.py]: every other stroke of a real take damped, as by the hand (everything dies with `tau` ms from the stroke on; a model, not a recording).
M|take|tau|voice|damped strokes|bass on them, dB re the played ones (energy, 0-250 ms)|ms above -12 dB|played strokes in the untouched take|quieter there by over 3 dB than with the reference file"""
import os,sys,types; D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
import numpy as np, track as T
def load(p):
    V=types.ModuleType("o"); V.__file__=D+"/voices.py"; exec(compile(open(p).read().split("if __name__")[0],"o","exec"),V.__dict__); return V
def damp(x,on,tau,part=slice(1,None,2)):
    """on: strokes in samples; the chosen ones are damped until the next stroke"""
    w=np.ones(len(x)); E=np.r_[on,len(x)]
    for i in range(len(on))[part]:
        a,b=E[i],E[i+1]; k=np.arange(b-a); w[a:b]=np.exp(-np.maximum(k/48.0-4.0,0)/tau)
    f=np.ones(97)/97; return x*np.convolve(w,f,"same")
def strokes(V,x):
    d={}; V.bass(x,"jazz",dbg=d); i=np.nonzero(np.diff(d["ages"])<0)[0]+1; i=(i*48000//V.FD)-240; return i[np.r_[True,np.diff(i)>7200]] if len(i) else i
if __name__=="__main__":
    V=load(sys.argv[2] if len(sys.argv)>2 else D+"/voices.py"); x=T.get(sys.argv[1])[0]; x=x[:len(x)//48*48]; on=strokes(V,x)
    for tau in (12.0,25.0,40.0):
        z=damp(x,on,tau); pre=T.pieces(z,180.0)
        for v in ("jazz","acoustic"):
            y=V.bass(z,v,pre=pre); E=[]; ms=[]; L=np.sqrt(np.convolve(y**2,np.ones(960)/960,"same"))
            for a in on: s=y[a:a+12000]; E.append(10*np.log10(np.mean(s**2)+1e-9) if len(s)>9000 else np.nan)
            E=np.array(E); r=np.nanmedian(E[0::2]); lv=np.median([L[a+2400:a+7200].mean() for a in on[0::2] if a+12000<len(L)])
            ms=[np.sum(L[a:a+12000]>lv/4)/48 for a in on[1::2]]
            print("M",sys.argv[1],int(tau),v,len(on)//2,round(float(np.nanmedian(E[1::2])-r),1),round(float(np.median(ms))),sep="|")
