import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import sys
V=sys.argv[1] if len(sys.argv)>1 else 'v6'
import json,numpy as np,study_lib as L
from scipy.io import wavfile
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
rows=[]
for t in takes:
    d=json.load(open(f'pairs/{t}.json')); y=wavfile.read('pairs/%s_%s.wav'%(t,V))[1]/32768.
    tt,f,lv,cf=L.f0_track(y)
    top=np.percentile(lv,95)
    for e in d['events']:
        # frame centred 120 ms after the stroke (covers 80..160 ms): the note should be settled
        c=e['t']+0.12
        if e['dur']<0.17: continue
        i=int(np.argmin(abs(tt-c)))
        if lv[i]<top-30: cls='silent'
        else:
            m=hz_m=12*np.log2(f[i]/L.midi_hz(e['midi']))
            cls='right' if abs(m)<0.5 else ('octave' if abs(abs(m)-12)<0.7 or abs(abs(m)-24)<0.7 else ('semitone' if abs(m)<1.6 else 'wrong'))
        rows.append((t,e['kinds'],cls))
import collections
def rep(sel,l):
    s=[r for r in rows if sel(r)]; c=collections.Counter(r[2] for r in s); n=len(s)
    print('%-8s n=%3d '%(l,n),' '.join('%s %4.1f%%'%(k,100*c[k]/n) for k in ('right','semitone','octave','wrong','silent')))
rep(lambda r:True,'all')
for k in ('fast','mid','long','repeat','step','leap','low','midreg','high','hard','soft'): rep(lambda r,k=k:k in r[1],k)
for t in takes: rep(lambda r,t=t:r[0]==t,t)
