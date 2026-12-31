import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import json,numpy as np,study_lib as L
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
def band(y,t0,t1,f,rel=0.10):
    seg=y[int(t0*48000):int(t1*48000)]
    if len(seg)<200: return np.nan
    b=sosfilt(butter(2,[f*(1-rel),f*(1+rel)],btype='band',fs=48000,output='sos'),seg)
    return 10*np.log10(np.mean(b**2)+1e-14)
R={k:[] for k in ('v6','guitar','real')}
for t in takes:
    d=json.load(open(f'pairs/{t}.json')); ev=d['events']
    ys={'v6':wavfile.read(f'pairs/{t}_v6.wav')[1]/32768.,'guitar':wavfile.read(f'pairs/{t}_guitar.wav')[1]/32768.,'real':wavfile.read(f'pairs/{t}_real.wav')[1]/32768.}
    for i in range(1,len(ev)):
        dm=abs(ev[i]['midi']-ev[i-1]['midi'])
        if not (3<=dm<=10) or ev[i-1]['dur']<0.15: continue
        fo=L.midi_hz(ev[i-1]['midi']); t0=ev[i]['t']
        for k,y in ys.items():
            ff=fo*(2 if k=='guitar' else 1)
            # old fundamental band (bass) or its octave for the guitar; reference: just before the new stroke
            base=band(y,t0-0.06,t0-0.01,ff)
            R[k].append([band(y,t0+a,t0+a+0.03,ff)-base for a in (0.0,0.03,0.06,0.10,0.15)])
for k in R:
    A=np.array(R[k]); print('%-7s n=%d  old fundamental level re before the stroke, at +0/+30/+60/+100/+150 ms: '%(k,len(A)),np.round(np.nanmedian(A,axis=0),1))
