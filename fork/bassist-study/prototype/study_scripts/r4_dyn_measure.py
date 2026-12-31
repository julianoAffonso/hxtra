import sys,os,glob; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
import study_lib as L
FS=48000
def env_db(y,ms=10.0):
    n=int(ms*1e-3*FS); e=np.sqrt(np.convolve(y**2,np.ones(n)/n,mode='same')); return 20*np.log10(e+1e-9)
def notes_of(y):
    """onsets of a played bass line: jumps of the 10 ms envelope of the 40-400 Hz band"""
    b=sosfilt(butter(2,[40,400],btype='band',fs=FS,output='sos'),y); e=env_db(b,8.0); hop=int(0.005*FS); ee=e[::hop]
    on=[]; last=-1
    for i in range(12,len(ee)-4):
        if ee[i+2]-ee[max(0,i-8):i].max()>8 and ee[i+2]>ee.max()-40 and i-last>25: on.append(i*hop/FS); last=i
    return b,np.array(on)
def stats(y,label):
    b,on=notes_of(y); lv=[];dec=[];att=[]
    e=env_db(b,5.0)
    for i,t in enumerate(on[:-1]):
        nxt=on[i+1] if i+1<len(on) else t+1.0; d=nxt-t
        a=int(t*FS); pk_i=a+np.argmax(e[a:a+int(0.12*FS)]); pk=e[pk_i]; lv.append(pk)
        # attack: 10 -> 90 % of the amplitude (linear) before the peak
        amp=10**(e[a-int(0.02*FS):pk_i+1]/20); amp/= amp.max(); k10=np.argmax(amp>0.1); k90=np.argmax(amp>0.9); att.append((k90-k10)/FS*1000)
        if d>0.35:
            s=np.arange(int(0.10*FS),int((d-0.03)*FS),int(0.01*FS)); 
            if len(s)>5: dec.append(np.polyfit(s/FS,e[a+s],1)[0])
    lv=np.array(lv); print('%s: %d notes; stroke level spread std %.1f dB (10-90%% range %.1f dB); decay in notes over 350 ms: median %.1f dB/s (n=%d, quartiles %.1f..%.1f); attack 10-90%% median %.1f ms'%(label,len(on),lv.std(),np.percentile(lv,90)-np.percentile(lv,10),np.median(dec) if dec else np.nan,len(dec),*(np.percentile(dec,[25,75]) if dec else (np.nan,np.nan)),np.median(att)))
y=wavfile.read('data/light-stone/bass48.wav')[1]; y=y.astype(float)/ (32768. if y.dtype==np.int16 else 1.0); y=y if y.ndim==1 else y.mean(1)
stats(y[:FS*120],'REAL played dub bass line (CC BY stem, first 120 s)')
# single FreePats notes
lib=L.ElectricLibrary('finger'); dec=[];att=[]
for m in range(28,41):
    s=lib.get(m,None)
    if s is None: continue
    s=np.asarray(s,float); e=env_db(sosfilt(butter(2,[40,400],btype='band',fs=FS,output='sos'),s),5.0); pk=int(np.argmax(e[:int(0.2*FS)])); 
    amp=10**(e[:pk+1]/20); amp/=amp.max(); att.append((np.argmax(amp>0.9)-np.argmax(amp>0.1))/FS*1000)
    t=np.arange(int(0.1*FS),min(len(s)-1,int(0.6*FS)),int(0.01*FS)); dec.append(np.polyfit(t/FS,e[t],1)[0])
print('FreePats finger single notes (12): decay 100-600 ms median %.1f dB/s (quartiles %.1f..%.1f); attack 10-90%% median %.1f ms'%(np.median(dec),*np.percentile(dec,[25,75]),np.median(att)))
# my assembled 'real' part and the guitar, stroke level spread
import json
for t in ('s6_rock90','s6_rock142','rock_A','low_strings_Eb'):
    d=json.load(open('work/pairs/%s.json'%t)); g=np.array([e['guitar']['peak'] for e in d['events']]); r=np.array([e['real']['peak'] for e in d['events']]) if 'real' in d['events'][0] else None
    print('%-14s guitar stroke level std %.1f dB; assembled real part std %.1f dB'%(t,g.std(),r.std() if r is not None else np.nan))
