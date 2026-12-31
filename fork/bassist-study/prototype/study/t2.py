import sys; sys.path.insert(0,'PATH_TO/prototype')
import numpy as np, real, study_lib as L
from suboct import suboct
x=real.strings('00_SS1-68-E_comp',(0,1),0,18)
y=suboct(x)
t,f,lv,cf=L.f0_track(y)
for i in range(80,160,2): print(round(t[i],2), round(f[i],1), round(lv[i]), round(cf[i],1))
# guitar f0 for comparison (x one octave up?)
