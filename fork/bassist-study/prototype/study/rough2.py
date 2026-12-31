import sys,json,glob,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,hilbert
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
sos=butter(2,[5,60],btype='band',fs=FS,output='sos')
def rough(seg,lo,hi):
    b=sosfilt(butter(2,[lo,hi],btype='band',fs=FS,output='sos'),seg); e=np.abs(hilbert(b))[1000:-1000]
    m=e.mean()+1e-12; return float(np.std(sosfilt(sos,e)[2000:])/m)
def crest(seg): return 20*np.log10(np.abs(seg).max()/(np.sqrt(np.mean(seg**2))+1e-12))
R={k:{'lo':[],'hi':[],'crest':[]} for k in ('efinger','v6','ex06')}
for t in ['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']:
    d=json.load(open('pairs/%s.json'%t)); ys={k:rd('pairs/%s_%s.wav'%(t,k)) for k in R}
    for e in d['events']:
        if e['dur']<0.5: continue
        a=int((e['t']+0.1)*FS); b=int(min(e['t']+0.4,e['t']+e['dur']-0.02)*FS)
        for k in R:
            s=ys[k][a:b]; R[k]['lo'].append(rough(s,60,400)); R[k]['hi'].append(rough(s,400,2000)); R[k]['crest'].append(crest(s))
for k in R: print(k,'AM roughness 5-60 Hz (std/mean of the envelope) band 60-400: %.3f  400-2000: %.3f  crest %.1f dB'%tuple(np.median(R[k][q]) for q in ('lo','hi','crest')))
