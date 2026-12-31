import sys; sys.path.insert(0,'PATH_TO/prototype')
import numpy as np, real, study_lib as L
from suboct import suboct
lib=L.Library()
print(sorted(set(m for m,d in lib.notes)), len(lib.notes))
for k in sorted(lib.notes)[:6]:
    s=lib.notes[k]; t,f,lv,cf=L.f0_track(s[:24000]); print(k, len(s)/48000, np.median(f[2:8]), L.midi_hz(k[0]))
x=real.strings('00_SS1-68-E_comp',(0,1),0,18)
y=suboct(x)
print([ (round(a,2),round(b,2),m,round(p)) for a,b,m,p in L.segment(y)])
nts=real.notes('00_SS1-68-E_comp',0,18,(0,1))
print([(round(n.t,2),round(12*np.log2(n.f0/440)+69)-12) for n in nts if n.f0<200][:25])
