import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS'])
import numpy as np, study_pairs as P, suboct_exp as X
t=sys.argv[1]; x,_=P.load(t); EV=json.load(open('pairs/%s.json'%t))['events']
kw=dict(voice_a=1.0,voice="finger",eq_on=False,amp_on=False,cab_on=False,tone=1.0)
out={'take':t,'events':len(EV)}
for thr in (1.0,1.5,2.0,3.0):
    y,tp=X.suboct(x,return_taps=True,sparse=thr,**kw); sk=np.array(tp['skipped'])/6000.
    pl=[s for s in tp['strokes'] if s[1]=='p']
    hit=sum(any(e['t']-0.02<=s<=e['t']+0.10 for e in EV) for s in sk)
    out[str(thr)]=(len(sk),len(pl)+len(sk),int(hit))
print(json.dumps(out))
