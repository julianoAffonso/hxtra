import sys, glob, os, numpy as np
from scipy.io import wavfile
sys.path.insert(0, os.path.dirname(__file__)); import an
for p in sorted(glob.glob(an.R+'/wav/freesound/*.wav')):
    fs,x=wavfile.read(p); x=x.astype(float); print(os.path.basename(p), len(x)/fs)
    for t in np.arange(0,len(x)/fs-0.25,0.35):
        s=x[int(t*fs):int((t+.25)*fs)]; l=10*np.log10(np.mean(s**2)+1e-20)
        if l<-50: continue
        s=s-s.mean(); r=np.fft.irfft(np.abs(np.fft.rfft(s,1<<16))**2); lo,hi=int(fs/400),int(fs/25); r_=r[lo:hi]*len(s)/(len(s)-np.arange(lo,hi)); k=np.argmax(r_>0.9*r_.max()); k=k+np.argmax(r_[k:k+20]); f=fs/(lo+k)
        H=an.fit(s,f,0,10); print(f'  t {t:.2f} {l:.0f} dB f {f:.1f}', ' '.join(f'{v-H.max():.0f}' for v in H))
