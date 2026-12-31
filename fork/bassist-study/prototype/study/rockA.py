import sys; sys.path.insert(0,'PATH_TO/prototype')
import json,numpy as np,study_lib as L,real
from scipy.io import wavfile
t='rock_A'; d=json.load(open(f'pairs/{t}.json')); y=wavfile.read(f'pairs/{t}_v6.wav')[1]/32768.
tt,f,lv,cf=L.f0_track(y)
from render import REAL
tr,w,a,b=REAL[t]; nts=real.notes(tr,a,b,None)
for e in d['events'][:14]:
    i=int(np.argmin(abs(tt-(e['t']+0.12)))); m=12*np.log2(f[i]/440)+69
    sounding=sorted(set(round(12*np.log2(n.f0/440)+69-12) for n in nts if n.t<=e['t']+0.12<n.end+0.12 and n.f0<260))
    new=sorted(set(round(12*np.log2(n.f0/440)+69-12) for n in nts if e['t']-0.03<=n.t<=e['t']+0.12 and n.f0<260))
    print('t %.2f target %d  v6 %.1f  fresh notes %s  all sounding %s dur %.2f'%(e['t'],e['midi'],m,new,sounding,e['dur']))
