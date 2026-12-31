import json,glob,numpy as np
from scipy.io import wavfile
D={}
for f in glob.glob('fv_*.json'):
    for k,rows in json.load(open(f)).items(): D.setdefault(k,[]).extend(rows)
def med(v):
    v=[x for x in v if x is not None and not (isinstance(x,float) and np.isnan(x))]; return np.median(v) if v else np.nan
def share(v):
    v=[x for x in v if x is not None]; return 100*np.mean(v) if v else np.nan
ORDER=['real','v6','A_di','T_di','S_di','TSp_di','Td_di','Tsh_di','Tk_di','Tdk_di']
takes=[f[3:-5] for f in glob.glob('fv_*.json')]
def stats(k):
    cr=[];cl=[];co=[];pk=[]
    for t in takes:
        v={'real':'efinger'}.get(k,k)
        try: y=wavfile.read('pairs/%s_%s.wav'%(t,v))[1]/32768.
        except Exception: continue
        cr.append(20*np.log10(np.abs(y).max()/np.sqrt(np.mean(y**2)+1e-14)))
        try: j=json.load(open('pairs/%s_%s.json'%(t,k))); cl.append(j['clicks']); co.append(j['corr'])
        except Exception: pass
    return np.mean(cr),sum(cl) if cl else np.nan,np.mean(co) if co else np.nan
for name,lo,hi in (('FAST notes (spacing < 200 ms)',0,0.2),('MID (200-450 ms)',0.2,0.45),('ALL notes',0,9)):
    print('\n##',name)
    print('%-8s %5s %7s %7s %7s %7s %7s %7s'%('voice','n','t50 ms','t50h ms','gap dB','end dB','right%','old%'))
    for k in ORDER:
        if k not in D: continue
        s=[r for r in D[k] if lo<=r['sp']<hi]
        print('%-8s %5d %7.1f %7.1f %7.1f %7.1f %7.0f %7.0f'%(k,len(s),med([r['t50'] for r in s]),med([r['t50h'] for r in s]),med([r.get('gap') for r in s]),med([r.get('end') for r in s]),share([r.get('right') for r in s]),share([r.get('old') for r in s])))
print('\n## whole takes: crest dB (mean) / steps (clicks, sum) / accent correlation (mean)')
for k in ORDER:
    if k in D: c,n,r=stats(k); print('%-8s crest %5.1f clicks %5s corr %.2f'%(k,c,n,r))
