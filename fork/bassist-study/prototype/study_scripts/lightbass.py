import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import numpy as np,study_lib as L
from scipy.signal import butter,sosfilt
y=L.read(L.STUDY+'/data/light-stone/bass48.wav')
lp=sosfilt(butter(2,250,fs=48000,output='sos'),y)
e=L.env_db(lp,5.0)               # 200/s
# onsets: 8 dB rise over 20 ms from a level >= 12 dB under the 95th pct
top=np.percentile(e,97); on=[]
for k in range(8,len(e)):
    if e[k]-e[k-4]>8 and e[k]>top-30 and (not on or k-on[-1]>20): on.append(k)
print(len(on),'onsets; first 40 ms after each:')
cent=[63,80,100,125,160,200,250,315,400,500,630,800,1000,1250,1600,2000,2500,3150]
def bands(seg):
    sp=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),1<<15))**2; fr=np.fft.rfftfreq(1<<15,1/48000)
    return np.array([sp[(fr>=c/2**(1/6))&(fr<c*2**(1/6))].sum() for c in cent])
A=[];B=[];F=[]
for k in on:
    t=k/200; a=int(t*48000)
    if a+int(.35*48000)>len(y): continue
    A.append(bands(y[a:a+2400])); B.append(bands(y[a+4800:a+14400]))
    # falls
    lv=[L.level_db(y,t+d,t+d+0.05,25,450) for d in (0.05,0.15,0.25,0.35)]; F.append([v-lv[0] for v in lv[1:]])
for nm,X in (('first 50 ms',A),('100-300 ms',B)):
    X=np.array(X); tot=X[:,(np.array(cent)>=63)&(np.array(cent)<=400)].sum(1,keepdims=True)
    print(nm,' '.join('%d:%.0f'%(c,v) for c,v in zip(cent,np.median(10*np.log10((X+1e-14)/(tot+1e-14)),axis=0))))
print('fall dB at +100,+200,+300 ms re +50ms, median',np.round(np.median(F,axis=0),1))
