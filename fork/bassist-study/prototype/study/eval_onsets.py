import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, transcribe as T
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
TAKES=['rock_A','s6_rock117','s6_rock90','s6_ss107','s6_rock142','chords_E','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E']
for thr in (4.0,6.0,9.0):
  for refr in (60.0,):
    tot=hit=fast=fasth=det=0; lat=[]; 
    for t in TAKES:
        x=rd('pairs/%s_guitar.wav'%t); ev=json.load(open('pairs/%s.json'%t))['events']
        o,_,_=T.onsets(x,thr_db=thr,refr_ms=refr); det+=len(o)
        for e in ev:
            d=o-e['t']; m=np.abs(d)<0.04; tot+=1; hit+=m.any()
            if m.any(): lat.append(d[np.argmin(np.abs(d))])
            if e['dur']<0.2: fast+=1; fasth+=m.any()
    print('thr %.0f dB refr %.0f ms: bass-part strokes found %d/%d = %.0f%% (fast notes %d/%d = %.0f%%), median offset %+.1f ms, onsets in total %d (strokes with a bass note: %d)'%(thr,refr,hit,tot,100*hit/tot,fasth,fast,100*fasth/fast,1000*np.median(lat),det,tot))
# synthetic line, 24 notes
d=json.load(open('pairs/synthline.json')); x=rd('pairs/synthline_guitar.wav')
for thr in (4.0,6.0,9.0):
    o,_,_=T.onsets(x,thr_db=thr); ts=np.array(d['t']); h=sum(np.abs(o-t).min()<0.04 for t in ts); print('synthline thr %.0f: %d/%d found, %d detected'%(thr,h,len(ts),len(o)))
