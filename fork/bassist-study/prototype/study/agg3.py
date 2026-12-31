import json,glob,numpy as np
ev=[]
for p in sorted(glob.glob('pairs/*.json')):
    d=json.load(open(p))
    for e in d['events']: e['take']=d['take']; e['ann']=d['annotated']; ev.append(e)
takes=sorted(set(e['take'] for e in ev))
for e in ev: e['def']=e['v6']['peak']-e['guitar']['peak']
for t in takes:
    m=np.median([e['def'] for e in ev if e['take']==t])
    for e in ev:
        if e['take']==t: e['def']-=m
G=[('all',lambda e:True)]
for k in ('fast','mid','long','repeat','step','leap','first','low','midreg','high','hard','medium','soft'): G.append((k,lambda e,k=k:k in e['kinds']))
G+=[('6str',lambda e:e['ann']),('12str',lambda e:not e['ann'])]
print('v6 level deficit vs guitar stroke (dB, re take median): share of events < -10 dB (weak/missing), < -6, and sd')
for l,f in G:
    s=[e['def'] for e in ev if f(e) and not np.isnan(e['def'])]
    print('%-8s n=%3d  <-10: %4.1f%%  <-6: %4.1f%%  sd %.1f  p10 %.1f'%(l,len(s),100*np.mean(np.array(s)<-10),100*np.mean(np.array(s)<-6),np.std(s),np.percentile(s,10)))
# per take: accent spread of guitar stroke vs v6 peak vs real
print('\nper take: sd of event peaks (dB): guitar low band / v6 / (corr v6~guitar)')
for t in takes:
    s=[e for e in ev if e['take']==t]
    g=np.array([e['guitar']['peak'] for e in s]); v=np.array([e['v6']['peak'] for e in s])
    print('%-14s n=%3d  guitar %.1f  v6 %.1f  corr %.2f'%(t,len(s),g.std(),v.std(),np.corrcoef(g,v)[0,1]))
