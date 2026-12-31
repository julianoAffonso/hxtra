import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, study_lib as L, transcribe as T, synth_fast as SF
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
rules=['loud_stay']
TAKES={'strums':['rock_A','s6_rock117','s6_rock90','s6_ss107','s6_rock142','chords_E'],'lines/comping':['bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E']}
for Lw in (0.035,):
  for r in rules:
    row=[]
    for grp,ts in TAKES.items():
        ok=n=fo=fn=0
        for t in ts:
            last=None
            x=rd('pairs/%s_guitar.wav'%t)
            for e in json.load(open('pairs/%s.json'%t))['events']:
                m=T.pitch(x,e['t'],r,L=Lw,last=last); last=m; ok+=m==e['midi']+12; n+=1
                if e['dur']<0.2: fn+=1; fo+=m==e['midi']+12
        row.append('%s %d/%d=%.0f%% (fast %d/%d)'%(grp,ok,n,100*ok/n,fo,fn))
    print('L=%2d ms %-6s | %s'%(Lw*1000,r,' | '.join(row)),flush=True)
