from srcdiff import *
import collections
if __name__=="__main__":
    so=build(BLOCK+'reference.c'); H={'pickup':collections.Counter(),'mic':collections.Counter()}; C=[]
    for p in P:
        xs={}
        for n,t in (('pickup',p),('mic',M[p[0]])):
            x,nts,part=load(t); xs[n]=x; y,d=run(so,x); w=12*np.log2(d[:,0]/55)
            for tt,f,m,te in part:
                i=int(tt*6000); e=min(int(te*6000),i+1500); want=12*np.log2(2*f/55)
                z=w[i+360:e]; z=z[np.abs(z-want)>.8]
                for v in z: H[n][int(round(v))]+=1/6
        a,b=xs['pickup'].astype(float),xs['mic'].astype(float); n=min(len(a),len(b)); a=a[:n];b=b[:n]
        c=np.fft.irfft(np.fft.rfft(b,2*n)*np.conj(np.fft.rfft(a,2*n))); C.append(np.abs(np.r_[c[-960:],c[:960]]).max()/np.linalg.norm(a)/np.linalg.norm(b))
    print('peak correlation mic/pickup per take', np.round(C,2))
    names=lambda v: ['A1','Bb','B','C','C#','D','Eb','E','F','F#','G','Ab'][v%12]
    for n,h in H.items():
        tot=sum(h.values()); print(n,'ms on a wrong note, by semitones over 55 Hz (share):',', '.join(f"{k} {100*v/tot:.0f}%" for k,v in h.most_common(8)),f'| total {tot/1000:.1f} s')
