from common import *
from cause import *
def pk(s,f0):
    F=np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<17)); fr=np.fft.rfftfreq(1<<17,1/48000)
    z=(fr>65)&(fr<260); k=(fr>f0*2**(-.7/12))&(fr<f0*2**(.7/12)); j=np.nonzero(k)[0][np.argmax(F[k])]
    return 20*np.log10(F[j]/F[z].max()), bool(F[j]>=F[j-1] and F[j]>=F[j+1]), fr[j]
def go(key):
    x,nts=T.get(key); out=[]
    for r in one(key):
        if r['right'] or 'wrong_note' not in r: continue
        a=int((r['t']+.03)*48000); b=min(a+int(.25*48000),int((r['t']+r['gap']/1000+.05)*48000))
        wl,wp,wf=pk(x[a:b],55*2**(r['wrong_note']/12)); tl,tp,tf=pk(x[a:b],55*2**(r['want']/12))
        out.append((key[4:20],r['t'],r['want'],r['wrong_note'],r['why'],r['wn_is'],round(wl),wp,round(float(wf),1),round(tl),tp))
    return out
if __name__=="__main__":
    with Pool(4) as p: o=[r for q in p.map(go,keys(TUNE),chunksize=1) for r in q]
    for r in o: print("%-16s t %6.2f want %4.1f got %4.1f %-28s %-11s | got: %3d dB peak=%d %.1f Hz | want: %3d dB peak=%d"%r)
    print('wrong note is a real peak within 6 dB of the strongest:',sum(r[7] and r[6]>=-6 for r in o),'of',len(o))
