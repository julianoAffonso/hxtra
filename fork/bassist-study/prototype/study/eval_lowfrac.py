import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS'])
import numpy as np, transcribe as T
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
TAKES=['rock_A','s6_rock117','s6_rock90','s6_ss107','s6_rock142','chords_E','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E']
F=[];Y=[]
def band(S,lo,hi,nfft=16384): return S[int(lo/FS*nfft):int(hi/FS*nfft)+1]
for t in TAKES:
    x=rd('pairs/%s_guitar.wav'%t); ev=json.load(open('pairs/%s.json'%t))['events']; et=np.array([e['t'] for e in ev])
    o,_,_=T.onsets(x,thr_db=5.0)
    for t0 in o:
        L=0.035; a,b=int((t0-0.002)*FS),int((t0-0.002+L)*FS)
        SA=T._spec(x,a,b); SB=T._spec(x,int((t0-0.003-L)*FS),int((t0-0.003)*FS)); N=np.maximum(SA-0.7*SB,0)
        tot=(band(N,70,1500)**2).sum()+1e-12; lowf=(band(N,70,210)**2).sum()/tot
        lowabs=20*np.log10((band(N,70,210)**2).sum()**.5+1e-9)-20*np.log10((band(SB,70,210)**2).sum()**.5+1e-9)   # new low energy re what was there
        F.append((lowf,lowabs,20*np.log10((band(SA,70,210)**2).sum()**.5+1e-9)-20*np.log10((band(SA,210,1500)**2).sum()**.5+1e-9)))
        Y.append(((et-t0>-0.03)&(et-t0<0.07)).any())
F=np.array(F);Y=np.array(Y)
def auc(s,y):
    o=np.argsort(s); r=np.empty(len(s)); r[o]=np.arange(len(s)); n1=y.sum(); n0=len(y)-n1; return (r[y].sum()-n1*(n1-1)/2)/(n1*n0)
print('onsets',len(Y),'matched',Y.sum())
for j,nm in enumerate(['low share of the new energy','new low energy re before (dB)','low vs mid in the window (dB)']): print('%-32s AUC %.2f'%(nm,auc(F[:,j],Y)))
for thr in (0.1,0.2,0.3,0.4):
    k=F[:,0]>=thr; print('play if low share >= %.1f: plays %d of %d onsets, keeps %d of %d bass-part strokes (%.0f%%), false notes %d'%(thr,k.sum(),len(Y),(k&Y).sum(),Y.sum(),100*(k&Y).sum()/Y.sum(),(k&~Y).sum()))
