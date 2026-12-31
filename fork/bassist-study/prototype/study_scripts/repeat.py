import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import json,numpy as np,study_lib as L
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142','s12_padayon','s12_dust','s12_land','s12_padayon2']
def env(y): 
    b=sosfilt(butter(2,[30,250],btype='band',fs=48000,output='sos'),y); n=480
    return 10*np.log10(np.array([np.mean(b[i:i+n]**2) for i in range(0,len(b)-n,240)])+1e-12)  # 5 ms hop, 10 ms win
R={'v6':[],'guitar':[]}
for t in takes:
    d=json.load(open(f'pairs/{t}.json')); E={k:env(wavfile.read(f'pairs/{t}_{k}.wav')[1]/32768.) for k in R}
    for i in range(1,len(d['events'])):
        e,p=d['events'][i],d['events'][i-1]
        if e['t']-p['t']>0.45 or e['t']-p['t']<0.12: continue
        a=int(e['t']*200)
        for k in R:
            ev=E[k]; dip=ev[a-12:a+1].min(); pk=ev[a:a+25].max(); R[k].append(pk-dip)
for k in R: print(k,'re-articulation depth (peak in 125 ms after the stroke minus the dip in the 60 ms before), dB: median %.1f  p25 %.1f  p75 %.1f  n=%d'%(np.median(R[k]),np.percentile(R[k],25),np.percentile(R[k],75),len(R[k])))
