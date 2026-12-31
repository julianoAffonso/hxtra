import numpy as np, os; exec(open('look.py').read().split("print('%-22s")[0])
def series(sp,fr,f,k):
    m=np.zeros(len(fr),bool)
    for h_ in range(1,k+1): m|=(fr>f*h_*2**(-.45/12))&(fr<f*h_*2**(.45/12))
    return m
print('%-22s %-12s %6s | share in ONE harmonic series | that note is: lowest, other sounding, none | swing dB'%('','take','n'))
for f in sorted(x for x in os.listdir('.') if x.endswith('.npy')):
    Y=np.load(f)[:,:2].mean(1); d=0 if f[0]=='0' else -12
    for t,(a,l) in at.items():
        y=Y[a:a+l+FS//2]; sh=[];w=[0,0,0]; lv=[]
        for b,e,on in strokes(t):
            z=y[int((b+.12)*FS):int((b+.12)*FS)+int(min(e-b,.45)*FS)]; sp=np.abs(np.fft.rfft(z*np.hanning(len(z)),1<<17))**2; fr=np.fft.rfftfreq(1<<17,1/FS); g=(fr>28)&(fr<1500); T=sp[g].sum()+1e-30
            best=None
            for m in range(28+(12 if d==0 else 0),64+(12 if d==0 else 0)):
                F=hz(m+0.0); q=series(sp,fr,F,8)&g; s=sp[q].sum()/T; s2=s-0.006*q.sum()/g.sum()*20-(0 if lvl(sp,F,fr)>sp[g].max()*.004 else .5)
                if best is None or s2>best[0]: best=(s2,s,m)
            sh.append(best[1]); n=best[2]-d; r=0 if n==on[0] else 1 if n%12 in [o%12 for o in on] else 2; w[r]+=1; lv.append(10*np.log10(np.mean(z**2)+1e-20))
        k=len(sh); print('%-22s %-12s %6d | %3.0f%% | %3.0f%% %3.0f%% %3.0f%% | %4.1f'%(f[:-4],t,k,100*np.median(sh),*[100*v/k for v in w],np.percentile(lv,90)-np.percentile(lv,10)))
