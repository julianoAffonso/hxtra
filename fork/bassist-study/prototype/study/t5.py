import sys; sys.path.insert(0,'PATH_TO/prototype')
import numpy as np, study_lib as L
lib=L.Library()
bad=0
for (m,d),s in sorted(lib.notes.items()):
    x=s[1200:1200+28800]; f=L.refine(x,L.midi_hz(m)); c=1200*np.log2(f/L.midi_hz(m))
    if abs(c)>40: bad+=1; print('off',m,d,round(c))
print('bad',bad, 'lens', [round(len(s)/48000,1) for k,s in sorted(lib.notes.items()) if k[1]=='mf'])
