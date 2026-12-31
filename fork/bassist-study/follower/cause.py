from common import *
import block_c as B, collections
from multiprocessing import Pool
lib=ctypes.CDLL(H+'/diag.so'); lib.bass_size.restype=ctypes.c_ulong; F=ctypes.POINTER(ctypes.c_float); c=lambda a:a.ctypes.data_as(F)
CEN=12*np.log2(T.CENTRES/55)
def run(x):
    n=len(x)//48*6; x=np.ascontiguousarray(x[:n*8],np.float32); y=np.zeros(n*8,np.float32); d=np.zeros((n,4),np.float32); tr=np.zeros((n,42),np.float32)
    s=ctypes.create_string_buffer(lib.bass_size()); q=B.params('precision'); lib.bass_trace(c(tr)); lib.bass_init(s); lib.bass_run(s,c(q),c(x),c(y),c(d),n)
    return np.r_[y[8:],np.zeros(8)].astype(float), d, tr
def cands(tr):
    """choose()'s candidate band at each step, replayed (updated each ms)"""
    q=np.zeros(len(tr),int); cur=0
    for i in range(len(tr)):
        if i%6==0: cur=int(tr[i,6])
        q[i]=cur
    return q
def one(key):
    x,nts=T.get(key); part=[q for q in E.part_from_annotation(nts,len(x)/48000) if q[0]>=0]; y,d,tr=run(x)
    w=12*np.log2(d[:,0]/55); A=np.sqrt(np.convolve(y**2,np.ones(480)/480,'same'))[::8][:len(w)]; full=np.percentile(A,95)
    t_=tr[:,0]; cand=tr[:,6].astype(int); cb=tr[:,5].astype(int); hc=tr[:,3].astype(int); sem=tr[:,34:42]; R=np.arange(len(w)); out=[]; prev=None
    for t,f,m,te in part:
        i=int(t*6000); e=min(int(te*6000),i+1500); want=12*np.log2(2*f/55); new=prev is None or abs(prev-want)>.8; prev=want
        if e-i<480 or e>len(w): continue
        z=slice(i,e); loud=A[z]>.25*max(A[z].max(),.05*full); right=np.abs(w[z]-want)<.8; body=slice(360,len(right)); ok=right[body][loud[body]].mean() if loud[body].any() else 0
        hit=loud&right; already=abs(w[i]-want)<.8; lat=np.argmax(hit)/6 if hit.any() else min((e-i)/6,300)
        eq=lambda v: np.abs(v-want)<.8
        first=lambda v: (np.argmax(v)/6 if v.any() else None)
        a=first(eq(sem[R[z],cand[z]])); b=first(eq(sem[R[z],cb[z]])); h=first(eq(sem[R[z],np.maximum(hc[z],0)])); tt=first(eq(t_[z]))
        r=dict(key=key,t=t,want=want,gap=(te-t)*1000,new=new,ok=ok,right=ok>.5,already=already,lat=lat,heard=hit.any(),a=a,b=b,h=h,tt=tt,
               stroke=bool(tr[i-60 if i>60 else 0:i+480,12].any()), stroke_at=first(tr[z,12]>0), silent=not loud[body].any())
        bad=(loud&~right)[body]; 
        if not r['right'] and bad.any():
            j=np.nonzero(bad)[0]+i+360
            st=collections.Counter()
            for k in j:
                p=t_[k]
                if abs(abs(p-want)-12)<.8: st['octave']+=1; continue
                if abs(p-sem[k,cand[k]])<1.0: src='choose'
                elif abs(p-sem[k,cb[k]])<1.0: src='count'
                elif hc[k]>=0 and abs(p-sem[k,hc[k]])<1.0: src='hold_note'
                else: src='turn-hold'
                if src=='turn-hold' and eq(sem[k,cand[k]]): src='turn-hold(choose right)'
                elif src=='turn-hold': src='turn-hold(choose also wrong)'
                st[src+(' low' if p<want else ' high')]+=1
            r['why']=st.most_common(1)[0][0]; wn=np.median(t_[j]); r['wrong_note']=float(wn)
            sounding=[12*np.log2(n.f0/55) for n in nts if n.t<te and n.end>t]
            r['wn_is']='sounding' if any(abs(wn-s)<.8 for s in sounding) else ('earlier' if any(abs(wn-12*np.log2(n.f0/55))<.8 and t-2<n.t<t for n in nts) else ('open string' if any(abs(wn-o)<.6 for o in (7.0,12.0,17.0,22.0)) else 'not played'))
            lows=[s for s in sounding]; r['want_hz']=55*2**(want/12)
            db=tr[z,18:26][body]; kb=int(np.argmin(abs(CEN-want))); r['tdb']=float(np.median(db[:,max(kb-1,0):kb+2].max(1)-db.max(1)))
        out.append(r)
    return out
def table(rows,name):
    n=len(rows); bad=[r for r in rows if not r['right']]
    print(f"== {name}: {n} strokes, wrong {len(bad)}")
    g=collections.Counter()
    for r in bad:
        if r['silent']: g['silent (no bass)']+=1
        elif 'why' not in r: g['no wrong frame (below .5 by octave)']+=1
        else: g[r['why']]+=1
    for k,v in g.most_common(): print(f"   wrong: {k:40s} {v}")
    g=collections.Counter(r.get('wn_is') for r in bad if 'wn_is' in r); print('   the wrong note is:',dict(g))
    g=collections.Counter(int(np.clip(round(r['wrong_note']-r['want']),-13,13)) for r in bad if 'wrong_note' in r); print('   wrong minus wanted, semitones:',sorted(g.items()))
    print('   want >220 Hz among wrong:',sum(r.get('want_hz',0)>215 for r in bad),'| no stroke found among wrong:',sum(not r['stroke'] for r in bad),'/ all',sum(not r['stroke'] for r in rows))
    ch=[r for r in rows if r['new'] and not r['already']]; late=[r for r in ch if r['lat']>80]
    print(f"   changed, not already on it: {len(ch)}; lat med {np.median([r['lat'] for r in ch]):.0f} p90 {np.percentile([r['lat'] for r in ch],90):.0f}; over 80 ms: {len(late)}; never heard {sum(not r['heard'] for r in ch)}")
    med=collections.defaultdict(list); L=collections.Counter()
    for r in ch:
        if None in (r['a'],r['b'],r['h'],r['tt']) or not r['heard']: continue
        s={'bank+choose':r['a'],'count':max(r['b']-r['a'],0),'hold_note':max(r['h']-r['b'],0),'turn':max(r['tt']-r['h'],0),'output':max(r['lat']-r['tt'],0)}
        for k,v in s.items(): med[k].append(v)
    print('   heard changed notes, ms per stage (median / mean):',{k:(round(float(np.median(v))),round(float(np.mean(v)))) for k,v in med.items()})
    for r in late:
        if r['tt'] is None: L['never reaches the pitch: '+('choose never' if r['a'] is None else 'held by turn' if r['h'] is not None else 'hold_note/count')]+=1; continue
        s={'bank+choose':r['a'] or 0,'count':max((r['b'] or 0)-(r['a'] or 0),0),'hold_note':max((r['h'] or 0)-(r['b'] or 0),0),'turn':max(r['tt']-(r['h'] or 0),0),'output':max(r['lat']-r['tt'],0)}
        k=max(s,key=s.get)
        if k=='turn': k='turn, '+('stroke not found' if not r['stroke'] else 'stroke found')
        L[k]+=1
    for k,v in L.most_common(): print(f"   late: {k:45s} {v}")
def all_(recs,ext=True):
    with Pool(4) as p: return [r for o in p.map(one,keys(recs,ext),chunksize=1) for r in o]
if __name__=="__main__": table(all_(TUNE),'tune, extended')
