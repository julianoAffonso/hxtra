from common import *
import real
h=real._read('00_SS1-68-E_comp_hex_cln.wav'); m=real._read('00_SS1-68-E_comp_mix.wav'); nts=real.notes('00_SS1-68-E_comp',18,None)
def lv(s,f0):
    F=np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<17)); fr=np.fft.rfftfreq(1<<17,1/48000); k=(fr>f0-3)&(fr<f0+3); return 20*np.log10(F[k].max()/len(s)*4+1e-9)
print('t    | mix110 mix166 mix221 | A-string-chan1@110 chan2@110 chan2@166 chan0@110')
for t in np.arange(11,19.5,.5):
    a=int((18+t)*48000); b=a+int(.3*48000)
    print('%5.1f | %5.0f %5.0f %5.0f | %5.0f %5.0f %5.0f %5.0f'%(t,lv(m[a:b],110),lv(m[a:b],166),lv(m[a:b],221.5),lv(h[a:b,1],110),lv(h[a:b,2],110),lv(h[a:b,2],166),lv(h[a:b,0],110)))
for n in nts:
    if n.f0<120 and 8<n.t<19: print('annot low',n.sid,round(n.f0,1),round(n.t,2),round(n.end,2))
