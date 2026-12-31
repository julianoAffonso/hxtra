import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import json,glob,numpy as np,study_lib as L
from scipy.io import wavfile
FS=48000
cent=[31.5,40,50,63,80,100,125,160,200,250,315,400,500,630,800,1000,1250,1600,2000,2500,3150]
def bands(seg):
    sp=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),1<<15))**2; fr=np.fft.rfftfreq(1<<15,1/FS)
    return np.array([sp[(fr>=c/2**(1/6))&(fr<c*2**(1/6))].sum() for c in cent])
res={}
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
tags=['real','efinger','epick','v6']
acc={w:{k:[] for k in tags} for w in ('a50','b100_300')}
for t in takes:
    d=json.load(open(f'pairs/{t}.json'))
    ys={k:wavfile.read(f'pairs/{t}_{k}.wav')[1]/32768. for k in tags}
    for e in d['events']:
        for k in tags:
            y=ys[k]; a=int(e['t']*FS)
            s1=y[a:a+int(.05*FS)]
            acc['a50'][k].append(bands(s1))
            if e['dur']>0.35: acc['b100_300'][k].append(bands(y[a+int(.1*FS):a+int(.3*FS)]))
for w in acc:
    print('\n##',w,'  dB of each 1/3-oct band re the total power 25-450 Hz of the same signal (median over events)')
    print('%-8s'%'Hz',' '.join('%6g'%c for c in cent))
    for k in tags:
        A=np.array(acc[w][k]); tot=A[:,(np.array(cent)>=25)&(np.array(cent)<=450)].sum(1,keepdims=True)
        print('%-8s'%k,' '.join('%6.1f'%v for v in np.median(10*np.log10((A+1e-14)/(tot+1e-14)),axis=0)))
