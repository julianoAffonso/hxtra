import json,glob,sys,numpy as np
ev=[]
for p in sorted(glob.glob('pairs/*.json')):
    d=json.load(open(p))
    for e in d['events']: e['take']=d['take']; e['ann']=d['annotated']; ev.append(e)
SRC=['real','efinger','epick','v6','guitar']; NAME={'real':'upright','efinger':'e-finger','epick':'e-pick','v6':'v6','guitar':'guitar'}
def med(vals):
    v=[x for x in vals if x is not None and not (isinstance(x,float) and np.isnan(x))]
    return (float(np.median(v)),len(v)) if v else (np.nan,0)
def row(sel,key,fmt='%6.1f'):
    s=[e for e in ev if sel(e)]
    out=[]
    for k in SRC:
        m,n=med([e[k].get(key) for e in s]); out.append((fmt%m)+'(%d)'%n)
    return ' '.join('%-11s'%o for o in out)
G=[('all',lambda e:True)]
for k in ('fast','mid','long','repeat','step','leap','low','midreg','high','hard','medium','soft'): G.append((k,lambda e,k=k:k in e['kinds']))
G+=[('6-string annot.',lambda e:e['ann']),('12-string',lambda e:not e['ann'])]
for key,title in (('rise','ms: stroke -> frame is on the note (50 ms frame ending there)'),('half','ms: stroke -> half of own harmonics 1-4'),('hi_first30','dB: 300-3k Hz vs 25-450, first 30 ms'),('hi_30_80','dB 30-80 ms'),('hi_100_200','dB 100-200 ms'),('hi_300_500','dB 300-500 ms'),('fall100','dB level 100-150ms vs first 150ms'),('comb_150','share on the note 150 ms after'),('old_80','share on OLD note 80 ms after (change events)'),('old_150','share on OLD note 150 ms after')):
    print('\n##',title,' '.join('%-11s'%NAME[k] for k in SRC))
    for l,f in G: print('%-16s'%l,row(f,key,'%6.2f' if 'share' in title else '%6.1f'))
print('\n## partial decay dB/s, partials 1..6 (events > 450 ms)')
for k in SRC:
    arr=np.array([[x if x is not None else np.nan for x in e[k]['slopes']] for e in ev if 'slopes' in e[k]],dtype=float)
    print('%-9s n=%d'%(NAME[k],len(arr)),np.round(np.nanmedian(arr,axis=0),1))
