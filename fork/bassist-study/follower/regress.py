"""regress.py <file.c> [all|tune]: the older evaluators on the block built from that file"""
import os,sys,json,subprocess,io,runpy,contextlib,warnings,types
src=os.path.abspath(sys.argv[1]); os.environ['BASS_C']=src
from common import *
import block_c as B, chain as C, mute_eval as M, click_eval as CL, wrap
from chain_eval import strongest
from multiprocessing import Pool
def script(name,key):
    b=io.StringIO(); old=sys.argv; sys.argv=[name,key,H+'/wrap.py']
    with contextlib.redirect_stdout(b): runpy.run_path(W+'/'+name,run_name='__main__')
    sys.argv=old; return b.getvalue()
def job(key):
    x,nts=T.get(key); x=x[:len(x)//48*48]; R={}
    # invented (final_eval's classes)
    part=[q for q in E.part_from_annotation(nts,len(x)/48000) if q[0]>=0]; fr=np.fft.rfftfreq(1<<17,1/48000); m=(fr>60)&(fr<230); d={}; y=B.bass(x,'precision',dbg=d); r=o=i=0
    for t,f,_,te in part:
        s=x[int((t+.05)*48000):int(min(te,t+.25)*48000)]; Fq=np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<17))[m]; g=fr[m]
        k=np.nonzero((Fq[1:-1]>Fq[:-2])&(Fq[1:-1]>=Fq[2:])&(Fq[1:-1]>Fq.max()*10**(-15/20)))[0]+1; g=g[k]
        p=strongest(y,t+.05,min(te,t+.25))
        if p is None: continue
        dd=lambda q:min(abs(12*np.log2(p/q)),abs(12*np.log2(2*p/q)))
        if dd(2*f)<.6 or dd(f)<.6: r+=1
        elif len(g) and min(dd(q) for q in g)<.6: o+=1
        else: i+=1
    R['inv']=(r,o,i)
    # clicks
    cl=[]
    for v in ('precision','jazz','hofner','acoustic','moog'):
        z=y if v=='precision' else B.bass(x,v)
        cl.append((sum(l>-25 for _,l in CL.clicks(z,-40.0,600)), sum(l>-35 for _,l in CL.clicks(z,-50.0,1500))))
    R['click']=cl
    out=script('end_eval.py',key); E_=[l.split('|') for l in out.splitlines() if l.startswith('E|')]; R['late']=len(E_); R['lateno']=sum(q[7]=='0' for q in E_); R['climb']=int([l for l in out.splitlines() if l.startswith('C|')][0][2:])
    w=12*np.log2(d['f0']/55); Aa=d['A']*d['gain']; FX=json.load(open(H+'/strokes.json')) if os.path.exists(H+'/strokes.json') else {}
    on=np.array(FX[key]['start'],int) if key in FX else np.nonzero(np.diff(d['ages'])<0)[0]+1; R['on']=[int(v) for v in on]
    hi=lo=many=manylo=cnt=0; wait=[]; same=[]
    for j_ in on:
        e_=j_+1200
        if e_>len(w) or ((on>j_)&(on<e_-200)).any(): continue
        end=np.median(w[j_+960:e_]); pk=Aa[j_:e_].max()
        if pk<.05*d['A'].max(): continue
        loud=Aa[j_:e_]>.25*pk; ok=np.abs(w[j_:e_]-end)<.8; h=(loud&(w[j_:e_]>end+.8)).sum()/6; l=(loud&(w[j_:e_]<end-.8)).sum()/6
        cnt+=1; hi+=h; lo+=l; many+=h>15; manylo+=l>15; t_=np.argmax(loud&ok)/6; (wait if np.abs(w[max(0,j_-6)]-end)>.8 else same).append(t_)
    R['start']=(cnt,int(hi),int(lo),int(many),int(manylo),wait,same)
    V=M.load(H+'/wrap.py'); on=np.array(FX[key]['mute'],int) if key in FX else M.strokes(V,x); R['mon']=[int(v) for v in on]
    base=B.bass(x,'jazz')   # played
    z=M.damp(x,on,25.0); yz=B.bass(z,'jazz'); Ev=[]; L=np.sqrt(np.convolve(yz**2,np.ones(960)/960,'same'))
    for a in on: s=yz[a:a+12000]; Ev.append(10*np.log10(np.mean(s**2)+1e-9) if len(s)>9000 else np.nan)
    Ev=np.array(Ev)
    if len(on)>3:
        rr=np.nanmedian(Ev[0::2]); lv=np.median([L[a+2400:a+7200].mean() for a in on[0::2] if a+12000<len(L)] or [np.nan])
        R['mute']=([float(v-rr) for v in Ev[1::2] if v==v],[float(np.sum(L[a:a+12000]>lv/4)/48) for a in on[1::2]])
    else: R['mute']=([],[])
    # level sway in held notes (precision): spread of the output level 100 ms.. within notes of 500 ms+
    g=d['ages']*1000; j=np.r_[0,np.nonzero((np.diff(g)<0)|(np.abs(np.diff(12*np.log2(d['f0']/55)))>.5))[0]+1,len(g)]; e=np.sqrt(np.convolve(y**2,np.ones(1200)/1200,'same'))[::8][:len(g)]; sw=[]
    for a,b in zip(j[:-1],j[1:]):
        if b-a<3000 or e[a:b].max()<.08*e.max(): continue
        l=20*np.log10(e[a+600:b]+1e-6); k=np.arange(len(l)); sw.append(float(np.std(l-np.polyval(np.polyfit(k,l,1),k))))
    R['sway']=sw
    return R
def hold():
    out=subprocess.run(['nice',sys.executable,'-I',W+'/hold_eval.py',H+'/wrap.py'],capture_output=True,text=True,env=os.environ).stdout; return out
if __name__=="__main__":
    K=keys(TUNE,True) if sys.argv[2:]==['tune'] else list(T.takes())
    with Pool(4) as p: R=p.map(job,K,chunksize=1)
    if sys.argv[2:]==['save']: json.dump({k:dict(start=q['on'],mute=q['mon']) for k,q in zip(K,R)},open(H+'/strokes.json','w'))
    n=lambda v:int(sum(v))
    r,o,i=(n(q['inv'][k] for q in R) for k in range(3)); s=[q['start'] for q in R]; cat=lambda k:[v for q in s for v in q[k]]
    print(os.path.basename(src),f"| invented {i}/{r+o+i} ({100*i/(r+o+i):.1f}%), right {r} other-real {o}",
      "| clicks600/1500 "+' '.join(f"{n(q['click'][v][0] for q in R)}/{n(q['click'][v][1] for q in R)}" for v in range(5)),
      f"| late changes {n(q['late'] for q in R)} no-note {n(q['lateno'] for q in R)} climbs {n(q['climb'] for q in R)}",
      f"| start n {n(q[0] for q in s)} higher/lower ms {n(q[1] for q in s)}/{n(q[2] for q in s)} strokes>15ms {n(q[3] for q in s)}/{n(q[4] for q in s)} new med/p90 {np.median(cat(5)):.0f}/{np.percentile(cat(5),90):.0f} same p90 {np.percentile(cat(6),90):.0f}",
      f"| damped {np.median([v for q in R for v in q['mute'][0]]):.1f} dB {np.median([v for q in R for v in q['mute'][1]]):.0f} ms | sway {np.mean([v for q in R for v in q['sway']]):.2f} dB (n {sum(len(q['sway']) for q in R)})",flush=True)
