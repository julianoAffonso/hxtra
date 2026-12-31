import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, study_lib as L, transcribe as T, synth_fast as SF
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
# realism: level of the guitar's own fundamental of the note, 150 and 300 ms after the stroke, relative to its level just after (real takes with annotations vs the simulated pluck)
def lvl_f(x,t,f,a,b):
    seg=x[int((t+a)*FS):int((t+b)*FS)]; n=len(seg); 
    if n<500: return np.nan
    S=np.abs(np.fft.rfft(seg*np.hanning(n),32768)); k=int(f/FS*32768); return 20*np.log10(S[int(k*.97):int(k*1.03)+1].max()+1e-9)
dr=[]
for t in ['rock_A','s6_rock117','s6_rock90','s6_ss107','s6_rock142','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','chords_E']:
    x=rd('pairs/%s_guitar.wav'%t); ev=json.load(open('pairs/%s.json'%t))['events']
    for i,e in enumerate(ev):
        nxt=ev[i+1]['t']-e['t'] if i+1<len(ev) else 9
        if nxt<0.34: continue
        f=L.midi_hz(e['midi']+12); a=lvl_f(x,e['t'],f,0.0,0.06); b=lvl_f(x,e['t'],f,0.15,0.21); c=lvl_f(x,e['t'],f,0.30,0.36); dr.append((b-a,c-a))
dr=np.array(dr); print('REAL guitar, own fundamental, level 150-210 ms / 300-360 ms after the stroke vs the first 60 ms: median %.1f / %.1f dB (n=%d, spread 25-75%%: %.1f..%.1f / %.1f..%.1f)'%(np.nanmedian(dr[:,0]),np.nanmedian(dr[:,1]),len(dr),*np.nanpercentile(dr[:,0],[25,75]),*np.nanpercentile(dr[:,1],[25,75])))
x=SF.pluck(110.0,1.0); print('SIMULATED pluck (110 Hz): %.1f / %.1f dB'%(lvl_f(x,0,110,0.15,0.21)-lvl_f(x,0,110,0,0.06),lvl_f(x,0,110,0.30,0.36)-lvl_f(x,0,110,0,0.06)))
# larger synthetic test: 3 random lines x 20 notes, ringing, random amplitudes; guitar notes in E2..D3
pool=[82.4,87.3,92.5,98.0,103.8,110.0,116.5,123.5,130.8,138.6,146.8]
rng=np.random.RandomState(3)
def mkline(seq,sp,amps,rings=True):
    T_=sp*len(seq)+0.6; y=np.zeros(int(T_*FS))
    for i,(f,a) in enumerate(zip(seq,amps)):
        s=SF.pluck(f,T_-i*sp)*a; i0=int(i*sp*FS); y[i0:i0+len(s)]+=s[:len(y)-i0]
    return 0.5*y/np.abs(y).max()
res={}
for sp in (0.20,0.15,0.12,0.10,0.08):
    for rule,Lw in (('loud',0.025),('loud',0.035),('loud',0.050),('soft2',0.035),('soft2',0.050)):
        ok=n=0
        for k in range(3):
            seq=[pool[i] for i in rng.randint(0,len(pool),20)]; 
            for j in range(1,20):
                while seq[j]==seq[j-1]: seq[j]=pool[rng.randint(0,len(pool))]
            amps=0.6+0.4*rng.rand(20); x=mkline(seq,sp,amps)
            for i in range(20):
                m=T.pitch(x,i*sp,rule,L=min(Lw,sp-0.005)); ok+=m==int(round(69+12*np.log2(seq[i]/440))); n+=1
        print('spacing %3d ms %-5s L=%2d ms: right %d/%d = %2.0f%%'%(sp*1000,rule,Lw*1000,ok,n,100*ok/n),flush=True)
