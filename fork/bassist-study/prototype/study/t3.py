import sys; sys.path.insert(0,'PATH_TO/prototype')
import numpy as np, real, study_lib as L
from suboct import suboct
x=real.strings('00_SS1-68-E_comp',(0,1),0,18)
y=suboct(x)
def pk(s,lo,hi):
    sp=np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<18)); fr=np.fft.rfftfreq(1<<18,1/48000)
    m=(fr>lo)&(fr<hi); i=np.argmax(sp[m]); return fr[m][i]
for t0 in (1.2,1.5,2.0,2.4):
    a=int(t0*48000); b=a+4800*2
    print(t0,'guitar',round(pk(x[a:b],100,150),2),'(x2 partial:',round(pk(x[a:b],220,260),1),') bass fund',round(pk(y[a:b],45,80),2),'h2',round(pk(y[a:b],110,150),2),'h3',round(pk(y[a:b],170,200),2))
