"""Learned band chooser against the hand rule, at fixed times after the annotated onset.
One scorer shared by the 8 bands -> softmax over bands. Train player 00, tune 01, held-out 02 (run with `held` once)."""
from common import *
from cause import run, CEN
TAUS=(5,15,25,40,60,100,150)
PL={p:[r for r in TUNE+HELD if r.startswith(p)] for p in ('00','01','02')}
def strokes(key):
    x,nts=T.get(key); part=[q for q in E.part_from_annotation(nts,len(x)/48000) if q[0]>=0]; y,d,tr=run(x); db=tr[:,18:26].astype(float); sem=tr[:,34:42].astype(float); out=[]
    CHG=[part[i] for i in range(len(part)) if i==0 or abs(12*np.log2(part[i][1]/part[i-1][1]))>.8]
    for t,f,m,te in part:
        i=int(t*6000); want=12*np.log2(2*f/55); gap=te-t
        ch=any(p[0]==t for p in CHG)
        for tau in TAUS:
            for jit in (-4,0,4):
                k=i+int((tau+jit)*6)
                if k<600 or k>=len(tr) or (tau+jit)/1000>gap: continue
                L=db[k]; old=db[k-270]; mx=L.max(); s=sem[k]; held=float(tr[k,0]); heldb=int(tr[k,3])
                top=db[max(k-12000,0):k+1].max()
                X=np.zeros((8,14))
                for b in range(8):
                    lo=L[b-1]-mx if b else -40; hi=L[b+1]-mx if b<7 else -40
                    below=(L[:b].max()-mx) if b else -40
                    X[b]=[max(L[b]-mx,-40)/10, max(lo,-40)/10, max(hi,-40)/10, max(below,-40)/10, np.clip(L[b]-old[b],-20,30)/10, np.clip(np.max(L-old)-(L[b]-old[b]),0,30)/10,
                          (s[b]-CEN[b])/3, abs(s[b]-s[b-1])/3 if b else 2, abs(s[b]-s[b+1])/3 if b<7 else 2, CEN[b]/12-1.3, min(abs(s[b]-held),12)/6, float(b==heldb), np.clip(mx-top,-30,0)/10, float(abs(s[b]-held)<.8)]
                okb=np.abs(s-want)<.8
                out.append(dict(ch=ch,key=key,t=t,tau=tau,jit=jit,X=X,ok=okb,w=min(gap,1.5),hand=bool(abs(s[int(tr[k,6])]-want)<.8),block=bool(abs(tr[k,0]-want)<.8),oracle=bool(okb.any())))
    return out
def data(players):
    return [r for p in players for k in keys(PL[p],True) for r in strokes(k)]
class Net:
    def __init__(s,nin,h,seed):
        g=np.random.default_rng(seed); s.h=h
        s.p=[g.normal(0,1/np.sqrt(nin),(nin,h)),np.zeros(h),g.normal(0,.3,h),g.normal(0,.3,nin)] if h else [np.zeros(nin)]
    def fwd(s,X):
        if not s.h: return X@s.p[0],None
        W,b,v,u=s.p; z=np.tanh(X@W+b); return z@v+X@u,z
    def train(s,X,ok,w,wd,epochs=600,lr=.02):
        m=[0*p for p in s.p]; q=[0*p for p in s.p]; w=w/w.sum()
        for it in range(1,epochs+1):
            sc,z=s.fwd(X); e=np.exp(sc-sc.max(1,keepdims=True)); P=e/e.sum(1,keepdims=True); Pok=P*ok; Q=Pok/np.maximum(Pok.sum(1,keepdims=True),1e-12)
            G=(P-Q)*w[:,None]
            if s.h:
                W,b,v,u=s.p; dz=G[:,:,None]*v*(1-z**2)
                g=[np.einsum('nbi,nbh->ih',X,dz), dz.sum((0,1)), np.einsum('nb,nbh->h',G,z), np.einsum('nb,nbi->i',G,X)]
            else: g=[np.einsum('nb,nbi->i',G,X)]
            for i,(p,gr) in enumerate(zip(s.p,g)):
                gr=gr+wd*p; m[i]=.9*m[i]+.1*gr; q[i]=.999*q[i]+.001*gr*gr; p-=lr*(m[i]/(1-.9**it))/(np.sqrt(q[i]/(1-.999**it))+1e-8)
def arrs(rows): return np.stack([r['X'] for r in rows]),np.stack([r['ok'] for r in rows]),np.array([r['w'] for r in rows])
def mute_held(rows): 
    for r in rows:
        r['X']=r['X'].copy(); r['X'][:,[10,11,13]]=0
    return rows
def acc(net,rows):
    X,ok,w=arrs(rows); pick=net.fwd(X)[0].argmax(1); return ok[np.arange(len(rows)),pick]
def curve(rows,nets,name,free=None):
    print(f"== {name}: share right at tau ms (duration-weighted share in brackets)")
    for tau in TAUS:
        r=[q for q in rows if q['tau']==tau and q['jit']==0]
        if not r: continue
        w=np.array([q['w'] for q in r]); f=lambda v:f"{100*np.mean(v):5.1f} [{100*np.sum(w*v)/w.sum():5.1f}]"
        print(f"  {tau:4d} n {len(r):4d} | oracle {f(np.array([q['oracle'] for q in r]))} | hand choose {f(np.array([q['hand'] for q in r]))} | block's note {f(np.array([q['block'] for q in r]))} | learned {f(acc(nets[tau],r))} | learned without the held note {f(acc(free[tau],mute_held([dict(q) for q in r])))}")
        c=[q for q in r if q['ch']]; wc=np.array([q['w'] for q in c])
        print(f"       changes only n {len(c)}: oracle {100*np.mean([q['oracle'] for q in c]):.1f} hand {100*np.mean([q['hand'] for q in c]):.1f} block {100*np.mean([q['block'] for q in c]):.1f} learned {100*np.mean(acc(nets[tau],c)):.1f} no-held {100*np.mean(acc(free[tau],mute_held([dict(q) for q in c]))):.1f}")
if __name__=="__main__":
    tr=data(['00']); tu=data(['01']); print('rows train',len(tr),'tune',len(tu))
    # only strokes where some band reads the note can teach anything
    def fit(rows):
        nets={}
        for tau in TAUS:
            X,ok,w=arrs([q for q in rows if q['tau']==tau and q['oracle']]); n=Net(14,0,1); n.train(X,ok,w,1e-2); nets[tau]=n
        return nets
    nets=fit(tr); free=fit(mute_held([dict(q) for q in tr]))
    curve(tr,nets,'train (player 00)',free); curve(tu,nets,'tuning (player 01)',free)
    if sys.argv[1:]==['held']: curve(data(['02']),nets,'HELD-OUT (player 02, one recording)',free)
