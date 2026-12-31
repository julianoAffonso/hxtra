import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, study_lib as L, transcribe as T, synth_fast as SF
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
TAKES=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
res={}
Ls=[0.025,0.035,0.050]
rules=['loud','flux','root','flux_hold']
for t in TAKES:
    x=rd('pairs/%s_guitar.wav'%t); ev=json.load(open('pairs/%s.json'%t))['events']
    for Lw in Ls:
        for r in rules:
            last=None; ok=0; oct=0; n=0; fast_ok=0; fast_n=0
            for e in ev:
                g=e['midi']+12; m=T.pitch(x,e['t'],r,L=Lw,last=last); last=m
                ok+=m==g; oct+=(m-g) in (12,-12); n+=1
                if e['dur']<0.2: fast_n+=1; fast_ok+=m==g
            res.setdefault((Lw,r),[0,0,0,0,0]); a=res[(Lw,r)]; a[0]+=ok; a[1]+=n; a[2]+=oct; a[3]+=fast_ok; a[4]+=fast_n
print('REAL TAKES (rule evaluated at the TRUE stroke times; the guitar note = bass part + 12)')
for k,a in res.items(): print('L=%2d ms %-10s right %3d/%d = %2.0f%%  octave errors %2d  fast notes %2d/%d'%(k[0]*1000,k[1],a[0],a[1],100*a[0]/a[1],a[2],a[3],a[4]))
