"""What each recording is: notes sounding, how even, how much above/below. Uses the takes' own annotations."""
import json, os, sys, numpy as np
FS=48000; D=os.path.dirname(os.path.abspath(__file__))+'/'; info=json.load(open(D+'info.json')) if os.path.exists(D+'info.json') else {}
J={'slow-chords':'00_SS1-68-E','strumming':'00_Rock1-130-A','bossa':'00_BN3-154-E'}
L=[13,11,11]; at={}; p=0
for n,l in zip(J,L): at[n]=(p,l*FS); p+=(l+1)*FS
def notes(t):
    j=json.load(open(os.path.expanduser(f'~/Desktop/hxtra/local/suboct-real/{J[t]}_comp.jams'))); r=[]
    for a in j['annotations']:
        if a['namespace']=='note_midi': r+=[(d['time'],d['time']+d['duration'],d['value']) for d in a['data']]
    return sorted(r)
def strokes(t):
    ns=notes(t); s=[]
    for a in ns:
        if not s or a[0]-s[-1][0]>.12: s.append([a[0],[]])
    out=[]
    for i,(b,_) in enumerate(s):
        e=min(s[i+1][0] if i+1<len(s) else b+.6,b+.6); on=[int(round(v)) for x,y,v in ns if x<b+.12 and y>b+.1]
        if e-b>.2 and on and e<at[t][1]/FS: out.append((b,e,sorted(on)))
    return out
hz=lambda m:440*2**((m-69)/12)
def lvl(sp,f,fr):
    k=(fr>f*2**(-.5/12))&(fr<f*2**(.5/12)); return sp[k].max() if k.any() else 0
def lag(y,x,t):
    return 0
print('%-22s %-12s %7s %9s %9s %9s %8s'%('','take','level','low note','chord','spread','bass%'))
for f in sorted(x for x in os.listdir(D) if x.endswith('.npy')):
    Y=np.load(D+f)[:,:2].mean(1)
    for t,(a,l) in at.items():
        y=Y[a:a+l+FS//2]; st=strokes(t); low=[];ch=[];lv=[]
        for b,e,on in st:
            w=y[int((b+.1)*FS):int((b+.1)*FS)+int(min(e-b,.45)*FS)]; n=1<<17; sp=np.abs(np.fft.rfft(w*np.hanning(len(w)),n))**2; fr=np.fft.rfftfreq(n,1/FS)
            top=sp[(fr>30)&(fr<1500)].max()+1e-30; d=0 if f[0]=='0' else -12
            low.append(lvl(sp,hz(on[0]+d),fr)/top>.03 or lvl(sp,2*hz(on[0]+d),fr)/top>.1)
            up=[m for m in on if (m-on[0])%12 not in(0,7)]                    # notes of the chord that are no low partial of its lowest
            if up: ch.append(max(lvl(sp,hz(m+d),fr) for m in up)/top)
            lv.append(10*np.log10(np.mean(w**2)+1e-20))
        S=np.abs(np.fft.rfft(y))**2; F=np.fft.rfftfreq(len(y),1/FS)
        print('%-22s %-12s %7.1f %8.0f%% %8.1f %8.1f %7.0f%%'%(f[:-4],t,10*np.log10(np.mean(y**2)+1e-20),100*np.mean(low),10*np.log10(np.median(ch)+1e-12),np.std(lv),100*S[(F>30)&(F<200)].sum()/S.sum()))
