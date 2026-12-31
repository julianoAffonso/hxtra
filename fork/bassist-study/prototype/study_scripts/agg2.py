import json,glob,numpy as np
ev=[]
for p in sorted(glob.glob('pairs/*.json')):
    d=json.load(open(p))
    for e in d['events']: e['take']=d['take']; e['ann']=d['annotated']; ev.append(e)
SRC=['real','efinger','epick','v6','guitar']
def med(v):
    v=[x for x in v if x is not None and not np.isnan(x)]; return (np.median(v),len(v)) if v else (np.nan,0)
def pct(v,q):
    v=[x for x in v if x is not None and not np.isnan(x)]; return np.percentile(v,q) if v else np.nan
G=[('all',lambda e:True)]
for k in ('fast','mid','long','repeat','step','leap','low','midreg','high','hard','soft'): G.append((k,lambda e,k=k:k in e['kinds']))
G+=[('6str',lambda e:e['ann']),('12str',lambda e:not e['ann'])]
for key in ('hi2_first30','hi2_100_200','settle_ms','wobble_cents','pitch_cents'):
    print('\n##',key,SRC)
    for l,f in G:
        s=[e for e in ev if f(e)]
        print('%-8s'%l,' '.join('%7.1f(%3d)'%(lambda m:(m[0],m[1]))(med([e[k].get(key) for e in s])) for k in SRC))
print('\n## settle_ms 90th pct / wobble 90th pct')
for k in SRC:
    print(k, round(pct([e[k].get('settle_ms') for e in ev],90),1), round(pct([e[k].get('wobble_cents') for e in ev],90),1))
# v6 pitch correctness vs target (cents re annotated pitch): classify
cl={'ok(<50c)':0,'semitone-ish(50-150c)':0,'octave(+-1200)':0,'other':0,'none':0}
for e in ev:
    if not e['ann']: continue
    c=e['v6'].get('pitch_cents')
    if c is None or np.isnan(c): cl['none']+=1
    elif abs(c)<50: cl['ok(<50c)']+=1
    elif abs(c)<150: cl['semitone-ish(50-150c)']+=1
    elif abs(abs(c)-1200)<100: cl['octave(+-1200)']+=1
    else: cl['other']+=1
print(cl)
print('old_drop v6',np.nanmedian([e['v6']['old_drop'] for e in ev if 'old_drop' in e['v6']],axis=0), 'guitar',np.nanmedian([e['guitar']['old_drop'] for e in ev if 'old_drop' in e['guitar']],axis=0),'n',sum('old_drop' in e['v6'] for e in ev))
