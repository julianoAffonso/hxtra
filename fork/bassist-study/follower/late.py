from common import *
from cause import *
def go(key):
    x,nts=T.get(key); y,d,tr=run(x); out=[]
    for r in one(key):
        if not r['new'] or r['already']: continue
        i=int(r['t']*6000); seg=tr[i:i+1500]
        rel=np.nonzero(np.diff(seg[:,1])>0)[0]; rel=(rel[0]+1)/6 if len(rel) else None
        sa=r['stroke_at']; j=None
        if rel is not None: j=i+int(round(rel*6))
        how=None
        if j is not None and sa is not None:
            age=(j-(i+sa*6))/6; how='same' if age<89 else 'age90'
        out.append((key[4:18],round(r['t'],2),r['want'],r['lat'],r['heard'],sa,r['a'],r['b'],r['h'],r['tt'],rel,how))
    return out
if __name__=="__main__":
    with Pool(4) as p: o=[r for q in p.map(go,keys(TUNE),chunksize=1) for r in q]
    f=lambda v:'-' if v is None else '%d'%v
    for r in o: print('%-14s t %6.2f want %4.1f lat %3.0f%s stroke %4s a %4s b %4s h %4s tt %4s released %4s %s'%(r[0],r[1],r[2],r[3],'' if r[4] else '!',f(r[5]),f(r[6]),f(r[7]),f(r[8]),f(r[9]),f(r[10]),r[11] or ''))
