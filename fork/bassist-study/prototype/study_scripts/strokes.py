import sys,json,os; sys.path.insert(0,os.environ["SUBOCT_TOOLS"])
import numpy as np, study_pairs as P, suboct_exp as X
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
t=sys.argv[1]; x,_=P.load(t); d=json.load(open('pairs/%s.json'%t))
y,tp=X.suboct(x,return_taps=True)
ev=np.array([e['t'] for e in d['events']])
rows=[]
S=tp['strokes']; prev=-9
for n,k,r in S:
    ts=n/6000.; m=np.min(np.abs(ev-ts)) if len(ev) else 9
    j=np.argmin(np.abs(ev-ts)); matched=(ev[j]-0.06<=ts<=ev[j]+0.04) if len(ev) else False
    # a stroke "should sound" when a part event begins within [-60,+40] ms of it
    rows.append((ts,k,float(r),ts-prev,bool(matched))); prev=ts
print(json.dumps({'take':t,'rows':rows,'events':len(ev)}))
