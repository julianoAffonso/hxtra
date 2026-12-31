import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, transcribe as T
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
TUNE=['rock_A','s6_rock117','s6_ss107','bossa_Eb','comp_Bb','low_strings_Eb']; HELD=['s6_rock90','s6_rock142','bossa_E','low_strings_E','chords_E']
def cat(m,g):
    d=(m-g); 
    if d==0: return 'right'
    if abs(d)==12: return 'octave'
    if abs(d)<=2: return 'neighbour'
    if (d%12) in (3,4,7,8,9): return 'chordtone'
    return 'other'
def run(fn,takes,**kw):
    c={}
    for t in takes:
        x=rd('pairs/%s_guitar.wav'%t); last=None
        for e in json.load(open('pairs/%s.json'%t))['events']:
            m=fn(x,e['t'],last=last,**kw); last=m; k=cat(m,e['midi']+12); c[k]=c.get(k,0)+1
    n=sum(c.values()); return n,c
def fmt(n,c): return '%3.0f%% right | '%(100*c.get('right',0)/n)+' '.join('%s %d'%(k,c.get(k,0)) for k in ('octave','chordtone','neighbour','other'))+' (n=%d)'%n
if __name__=='__main__':
    cfgs=[]
    for L in (0.050,0.080):
        for r in (None,0.6,0.75,0.9):
            for pen in (0.5,1.5):
                cfgs.append(('pk L%d root%s pen%.1f'%(L*1000,r,pen),(lambda L,r,pen:(lambda x,t,last=None,**k:T.pitch_pk(x,t,L=L,skip=0.015,last=last,hexp=0.0,root_r=r,pen=pen)))(L,r,pen)))
    for nm,fn in cfgs:
        print('%-26s tune: %s'%(nm,fmt(*run(fn,TUNE))),flush=True)
