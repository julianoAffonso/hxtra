from common import *
import block_c as B
from multiprocessing import Pool
F=ctypes.POINTER(ctypes.c_float); c=lambda a:a.ctypes.data_as(F)
DEF=[25,24,120,90,300,1.6,4,0,5,660,2,0.6,1.3,9,8,300,14.5,0,0,0,10.5,30,18,0.5,0,0.3]
NAMES=dict(age=0,same=1,samehi=2,fall=3,wait=4,stroke=5,lost=9,thr=11,keep=12,cnt=8,refr=15,hi=16,w2=17,top=18,a0=20,near=21,go=22,tol=23,stab=24,stw=25)
def params(kw):
    v=np.array(DEF,np.float32)
    for k,x in kw.items():
        if k!='tilt': v[NAMES[k]]=x
    a=kw.get('tilt',0); w=np.array((1+(T.CENTRES/180.0)**4)**a,np.float32); w/=w[0]
    return v,w.astype(np.float32)
_lib={}
def lib(so):
    if so not in _lib:
        L=ctypes.CDLL(so); L.bass_size.restype=ctypes.c_ulong; _lib[so]=L
    return _lib[so]
CACHE={}
def data(key):
    if key not in CACHE:
        x,nts=T.get(key); CACHE[key]=(np.ascontiguousarray(x[:len(x)//48*48],np.float32),[q for q in E.part_from_annotation(nts,len(x)/48000) if q[0]>=0],len(x))
    return CACHE[key]
def run(x,kw,so=H+'/var.so'):
    L=lib(so); v,w=params(kw); n=len(x)//8; y=np.zeros(n*8,np.float32); d=np.zeros((n,4),np.float32); s=ctypes.create_string_buffer(L.bass_size()); q=B.params('precision')
    L.bass_var(c(v),c(w)); L.bass_init(s); L.bass_run(s,c(q),c(x),c(y),c(d),n)
    return np.r_[y[8:],np.zeros(8)].astype(float), d
def run_so(x,so):
    L=lib(so); n=len(x)//8; y=np.zeros(n*8,np.float32); d=np.zeros((n,4),np.float32); s=ctypes.create_string_buffer(L.bass_size()); q=B.params('precision')
    L.bass_init(s); L.bass_run(s,c(q),c(x),c(y),c(d),n); return np.r_[y[8:],np.zeros(8)].astype(float), d
def rows(key,kw,so=None):
    x,part,N=data(key); y,d=run_so(x,so) if so else run(x,kw); w=12*np.log2(d[:,0].astype(float)/55); A=np.sqrt(np.convolve(y**2,np.ones(480)/480,'same'))[::8][:len(w)]; full=np.percentile(A,95); g=np.abs(x); out=[]; prev=None
    for t,f,m,te in part:
        i=int(t*6000); e=min(int(te*6000),i+1500); want=12*np.log2(2*f/55); new=prev is None or abs(prev-want)>.8; prev=want
        if e-i<480 or e>len(w): continue
        z=slice(i,e); loud=A[z]>.25*max(A[z].max(),.05*full); d_=np.abs(w[z]-want); right=d_<.8; octv=np.abs(d_-12)<.8; hit=loud&right; body=slice(360,len(right))
        ok=right[body][loud[body]].mean() if loud[body].any() else 0
        out.append(dict(key=key,t=t,new=new,gap=te-t,ch=new and not abs(w[i]-want)<.8,right=ok>.5,lat=np.argmax(hit)/6 if hit.any() else min((e-i)/6,300),heard=bool(hit.any()),wrong=(loud&~right&~octv).sum()/6,
             out=20*np.log10(A[z].max()+1e-6),inn=20*np.log10(np.sqrt(np.mean(x[i*8:i*8+4800]**2))+1e-6)))
    return out
def rows_so(k,so): return rows(k,None,so)
def _job(a): return rows(*a)
def evalmany(variants,recs,pool,ext=True):
    K=keys(recs,ext); R=pool.map(_job,[(k,v) for v in variants for k in K],chunksize=1)
    return [[r for o in R[i*len(K):(i+1)*len(K)] for r in o] for i in range(len(variants))]
def stats(r,base=None):
    a=lambda k,s=r:np.array([q[k] for q in s],float); ch=[q for q in r if q['ch']]; fa=[q for q in r if q['gap']<.25]; sl=[q for q in r if q['gap']>=.25]
    sp=np.median([np.std([q['out'] for q in r if q['key']==k]) for k in sorted({q['key'] for q in r})])
    s=f"right {int(a('right').sum())}/{len(r)} {100*a('right').mean():.1f}% (fast {int(a('right',fa).sum())}/{len(fa)} slow {int(a('right',sl).sum())}/{len(sl)}) | lat med {np.median(a('lat',ch)):.0f} p90 {np.percentile(a('lat',ch),90):.0f} mean {a('lat',ch).mean():.1f} unheard {sum(not q['heard'] for q in ch)}/{len(ch)} | wrong {a('wrong').mean():.1f} | spread {sp:.2f}"
    if base is not None:
        assert len(base)==len(r)
        g=sum(q['right'] and not b['right'] for q,b in zip(r,base)); l=sum(b['right'] and not q['right'] for q,b in zip(r,base))
        fast_=sum(q['ch'] and b['ch'] and q['lat']<b['lat']-8 for q,b in zip(r,base)); slow_=sum(q['ch'] and b['ch'] and q['lat']>b['lat']+8 for q,b in zip(r,base))
        s+=f" || +{g} -{l} | earlier {fast_} later {slow_}"
    return s
