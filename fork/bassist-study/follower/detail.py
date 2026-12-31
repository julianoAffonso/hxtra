from common import *
from cause import *
def det(key):
    x,nts=T.get(key); y,d,tr=run(x); rows=one(key); out=[]
    for r in rows:
        ch=r['new'] and not r['already']
        if r['right'] and not (ch and r['lat']>80): continue
        i=int(r['t']*6000); w=r['want']; kb=int(np.argmin(abs(CEN-w)))
        s=f"{key[4:22]:18s} t {r['t']:6.2f} gap {r['gap']:4.0f} want {w:5.1f} ok {r['ok']:.2f} lat {r['lat']:4.0f} stroke@{r['stroke_at'] if r['stroke_at'] is None else round(r['stroke_at'])} a {r['a'] and round(r['a'])} tt {r['tt'] and round(r['tt'])} why {r.get('why','')} {r.get('wn_is','')}\n"
        for ms in (-10,30,60,100,160,300):
            k=i+ms*6
            if k>=len(tr) or ms>r['gap']: continue
            T_=tr[k]; db=T_[18:26]; m=db.max()
            s+=f"   {ms:4d} t {T_[0]:5.1f} hc {int(T_[3])} cand {int(T_[6])} mv {int(T_[1])}{int(T_[2])} same {int(T_[7]):4d} wait {int(T_[9]):4d} held {min(int(T_[11]),9999):4d} | "+' '.join(f"{v-m:4.0f}/{T_[34+j]:4.1f}{'*' if T_[26+j]>0 else ''}" for j,v in enumerate(db))+f" | max {m:.0f}\n"
        out.append(s)
    return out
if __name__=="__main__":
    with Pool(4) as p:
        for o in p.map(det,keys(TUNE),chunksize=1): print(''.join(o),end='')
    print('band centres st',CEN.round(1))
