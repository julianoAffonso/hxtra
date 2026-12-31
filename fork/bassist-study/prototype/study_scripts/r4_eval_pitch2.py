import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, study_lib as L, transcribe as T, synth_fast as SF
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
rules=['loud','loud_ac','soft2_ac']
TAKES={'strums':['rock_A','s6_rock117','s6_rock90','s6_ss107','s6_rock142','chords_E'],'lines/comping':['bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E']}
for Lw in (0.035,):
  for r in rules:
    row=[]
    for grp,ts in TAKES.items():
        ok=n=fo=fn=0
        for t in ts:
            x=rd('pairs/%s_guitar.wav'%t)
            for e in json.load(open('pairs/%s.json'%t))['events']:
                m=T.pitch(x,e['t'],r,L=Lw); ok+=m==e['midi']+12; n+=1
                if e['dur']<0.2: fn+=1; fo+=m==e['midi']+12
        row.append('%s %d/%d=%.0f%% (fast %d/%d)'%(grp,ok,n,100*ok/n,fo,fn))
    print('L=%2d ms %-6s | %s'%(Lw*1000,r,' | '.join(row)),flush=True)
# synthetic ringing line (truth known)
seq=[82.4,110.0,98.0,123.5,82.4,110.0,146.8,98.0,82.4,123.5,110.0,98.0,82.4,98.0,110.0,123.5]
mi=[int(round(69+12*np.log2(f/440))) for f in seq]
print('SYNTHETIC line of %d notes (ringing strings / stopped strings), right-note share at the true stroke times'%len(seq))
for sp in (0.20,0.15,0.12,0.10,0.08):
    for damp in (False,True):
        x=SF.line(seq,sp,damp); out=[]
        for r in rules:
            ok=0
            for i in range(len(seq)):
                m=T.pitch(x,i*sp+0.0,r,L=min(0.035,sp-0.01) if False else 0.035); ok+=m==mi[i]
            out.append('%s %2d/%d'%(r,ok,len(seq)))
        print(' spacing %3d ms %-7s %s'%(sp*1000,'stopped' if damp else 'ringing',' | '.join(out)),flush=True)
