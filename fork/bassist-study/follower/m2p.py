from srcdiff import *
import eval as EV
from scipy.signal import fftconvolve
N=8192
def spectra(a,b):
    """a pickup, b mic: cross and auto spectra"""
    w=np.hanning(N); C=np.zeros(N//2+1,complex); A=np.zeros(N//2+1)
    n=min(len(a),len(b))
    for i in range(0,n-N,N//4):
        P_=np.fft.rfft(a[i:i+N]*w); Mi=np.fft.rfft(b[i:i+N]*w); C+=P_*np.conj(Mi); A+=np.abs(Mi)**2
    return C,A
def filt(S):
    C=sum(s[0] for s in S); A=sum(s[1] for s in S); H=C/(A+1e-3*np.median(A))
    h=np.fft.irfft(H); h=np.roll(h,N//2)*np.hanning(N)        # centred: delay N//2 samples
    return h
def apply(h,x):
    y=fftconvolve(x.astype(float),h)[N//2:N//2+len(x)]; return np.ascontiguousarray(y*(0.6/np.abs(y).max()),np.float32)
if __name__=="__main__":
    so=build(BLOCK+'reference.c'); D_=[(load(p),load(M[p[0]])[0]) for p in P]; S=[spectra(d[0][0].astype(float),d[1].astype(float)) for d in D_]
    A=[];B_=[]
    for i,((x,nts,part),m) in enumerate(D_):
        z=apply(filt(S[:i]+S[i+1:]),m)
        for out,s in ((A,x),(B_,z)):
            y,d=run(so,s); out.append(measures(s,nts,part,y,d,strokes_of(d)))
    EV.table(A,'pickup mix'); EV.table(B_,'mic through the filter (LOO)',A)
    np.save('m2p.npy',filt(S))
