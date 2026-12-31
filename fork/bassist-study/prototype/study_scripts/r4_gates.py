import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts')
import numpy as np, transcribe as T, voice4 as V, study_lib as L, synth_fast as SF
from scipy.io import wavfile
FS=48000
def rd(p): return wavfile.read(p)[1]/32768.
def wr(name,y): wavfile.write('r4/'+name,FS,np.round(np.clip(y,-1,1)*32767).astype(np.int16))
def offcomb(y,t,f0,a,b):
    """energy of the segment [t+a, t+b] not explained by harmonics of f0 (LS fit of cos/sin at h*f0, h<=20, f<1500 Hz), dB"""
    s=y[int((t+a)*FS):int((t+b)*FS)]; n=len(s)
    if n<int(0.075*FS) or np.abs(s).max()<1e-5: return np.nan
    tt=np.arange(n)/FS; cols=[]
    for h in range(1,21):
        if h*f0>1500: break
        cols+= [np.cos(2*np.pi*h*f0*tt),np.sin(2*np.pi*h*f0*tt),tt*np.cos(2*np.pi*h*f0*tt)/0.1,tt*np.sin(2*np.pi*h*f0*tt)/0.1]
    A=np.array(cols).T; c,*_=np.linalg.lstsq(A,s,rcond=None); r=s-A@c
    return 10*np.log10((r**2).sum()/((s**2).sum())+1e-12)
def run(rule,Lw,skip,x,total):
    notes=T.transcribe(x,rule,Lw,skip=skip)
    y=V.render([(n[0],n[1],n[2]) for n in notes],total,overlap=False); return notes,y
def passage(name,x,real,A,ev,a,b,rule,Lw,skip):
    total=len(x)/FS; notes,y=run(rule,Lw,skip,x,total); y*=0.3/np.abs(y).max()
    st=np.array([n[3] for n in notes]); ns=np.array([n[0] for n in notes])
    evs=[e for e in ev if a<=e['t']<b]
    found=right=0
    for e in evs:
        k=np.nonzero((st-e['t']>-0.07)&(st-e['t']<0.03))[0]; found+=len(k)>0; right+=any(notes[j][4]==e['midi']+12 for j in k)
    inp=[n for n in notes if a-0.05<=n[3]<b]
    oc={'real':[],'A':[],'new':[]}
    for e in evs:
        f0=L.midi_hz(e['midi'])
        for k,sig in (('real',real),('A',A),('new',y)):
            v=offcomb(sig,e['t'],f0,0.045,e['dur']-0.01); 
            if not np.isnan(v): oc[k].append(v)
    print('%-5s %-6s L=%d+%d: strokes with a note %d/%d (%.0f%%), right pitch %d/%d (%.0f%%); notes played %d (extra %d); off-comb median real %.1f A %.1f new %.1f dB (n=%d)'%(name,rule,skip*1000,Lw*1000,found,len(evs),100*found/len(evs),right,len(evs),100*right/len(evs),len(inp),len(inp)-found,np.median(oc['real']),np.median(oc['A']),np.median(oc['new']),len(oc['new'])))
    return y
if __name__=='__main__':
    rule=sys.argv[1]; Lw=float(sys.argv[2]); skip=float(sys.argv[3]); tag=sys.argv[4]
    d=json.load(open('pairs/s6_rock90.json')); x=rd('pairs/s6_rock90_guitar.wav')
    y=passage('rep',x,rd('pairs/s6_rock90_efinger.wav'),rd('pairs/s6_rock90_A_di.wav'),d['events'],4.0,6.6,rule,Lw,skip); wr('rep_new_%s.wav'%tag,y[int(4.0*FS):int(6.6*FS)])
    s=json.load(open('pairs/synthline.json')); ev=[{'t':t,'midi':m-12,'dur':(s['t'][i+1]-t if i+1<len(s['t']) else 0.5)} for i,(t,m) in enumerate(zip(s['t'],s['midi']))]
    y=passage('line',rd('pairs/synthline_guitar.wav'),rd('pairs/synthline_efinger.wav'),rd('pairs/synthline_A_di.wav'),ev,0.3,2.9,rule,Lw,skip); wr('line_new_%s.wav'%tag,y[int(0.3*FS):int(2.9*FS)])
