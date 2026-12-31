from common import *
import real
from scipy.signal import butter,sosfilt
h=real._read('00_SS1-68-E_comp_hex_cln.wav')+0.0; m=real._read('00_SS1-68-E_comp_mix.wav'); nts=real.notes('00_SS1-68-E_comp',18,None)
def spec(s):
    F=np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<17)); fr=np.fft.rfftfreq(1<<17,1/48000); z=(fr>65)&(fr<250); k=np.argmax(F*z); return fr[k], F[k]/len(s)*4
for t in (14.63,15.55,16.38,19.53):
    a=int((18+t+.05)*48000); b=a+int(.25*48000)
    print('t',t,'annotated sounding:',[(n.sid,round(n.f0,1),round(n.t,2),round(n.end,2)) for n in nts if n.t<t+.3 and n.end>t-.1])
    for i in range(6):
        f,v=spec(h[a:b,i]); print('   string %d: peak %.1f Hz (%.1f st) %.1f dB'%(i,f,12*np.log2(f/55),20*np.log10(v+1e-9)))
    F=np.abs(np.fft.rfft(m[a:b]*np.hanning(b-a),1<<17)); fr=np.fft.rfftfreq(1<<17,1/48000)
    for f0 in (110,165): k=(fr>f0-4)&(fr<f0+4); print('   mix at %d Hz %.1f dB'%(f0,20*np.log10(F[k].max()/(b-a)*4)))
