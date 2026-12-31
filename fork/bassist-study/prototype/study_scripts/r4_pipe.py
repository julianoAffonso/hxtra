import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, transcribe as T, voice4 as V
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
def score(notes, ev_t, ev_midi, win=(-0.07,0.03+0.035)):
    st=np.array([n[3] for n in notes]); found=0; right=0
    for t,m in zip(ev_t,ev_midi):
        d=st-t; k=np.nonzero((d>win[0])&(d<0.03))[0]
        if len(k): found+=1; right+=any(notes[j][4]==m+12 for j in k)
    return found,right
if __name__=='__main__':
    rule=sys.argv[1]; Lw=float(sys.argv[2]); sk=float(sys.argv[3])
    TK=['rock_A','s6_rock117','s6_rock90','s6_ss107','s6_rock142','chords_E','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E']
    F=R=N=NF=0; ff=fr=fn=0
    for t in TK:
        x=rd('pairs/%s_guitar.wav'%t); ev=json.load(open('pairs/%s.json'%t))['events']
        notes=T.transcribe(x,rule,Lw,skip=sk); f,r=score(notes,[e['t'] for e in ev],[e['midi'] for e in ev]); F+=f;R+=r;N+=len(ev);NF+=len(notes)
        fe=[e for e in ev if e['dur']<0.2]; f2,r2=score(notes,[e['t'] for e in fe],[e['midi'] for e in fe]); ff+=f2; fr+=r2; fn+=len(fe)
    print('%s skip=%d L=%d ms: bass notes found %d/%d (%.0f%%), right pitch of the found %d (%.0f%%); fast notes found %d/%d, right %d; notes played %d (of which %d not in the bass part)'%(rule,sk*1000,Lw*1000,F,N,100*F/N,R,100*R/max(F,1),ff,fn,fr,NF,NF-F))
