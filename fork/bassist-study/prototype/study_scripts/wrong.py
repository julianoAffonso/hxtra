import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import json,numpy as np,study_lib as L,collections
from scipy.io import wavfile
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
c=collections.Counter(); n=0; tk=collections.Counter()
for t in takes:
    d=json.load(open(f'pairs/{t}.json')); y=wavfile.read(f'pairs/{t}_v6.wav')[1]/32768.
    tt,f,lv,cf=L.f0_track(y); top=np.percentile(lv,95)
    for e in d['events']:
        if e['dur']<0.17: continue
        i=int(np.argmin(abs(tt-(e['t']+0.12))))
        if lv[i]<top-30: continue
        m=round(12*np.log2(f[i]/L.midi_hz(e['midi']))); n+=1
        if m!=0: c[m]+=1; tk[t]+=1
print('events',n,'wrong by semitones (v6 minus target):',sorted(c.items()))
print(dict(tk))
