import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfiltfilt
FS=48000
T=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142','s12_padayon','s12_dust','s12_land','s12_padayon2']
hp=butter(4,2400,btype='high',fs=FS,output='sos')
def steps(y):
    h=sosfiltfilt(hp,y); n=FS//100; e=np.sqrt(np.mean(h[:len(h)//n*n].reshape(-1,n)**2,axis=1)); d=20*np.log10(e/(np.std(y)+1e-12)+1e-9); return int((d>-50).sum())
print('%-9s %8s %8s %10s %12s'%('signal','crest dB','p99.9/rms','2.4k+ frames','rms dBFS'))
for k in sys.argv[1:]:
    C=[];P=[];S=[];R=[]
    for t in T:
        y=wavfile.read('pairs/%s_%s.wav'%(t,k))[1]/32768.
        r=np.sqrt(np.mean(y**2)); C.append(20*np.log10(np.abs(y).max()/r)); P.append(20*np.log10(np.percentile(np.abs(y),99.9)/r)); S.append(steps(y)); R.append(20*np.log10(r))
    print('%-9s %8.1f %8.1f %10d %12.1f'%(k,np.median(C),np.median(P),sum(S),np.median(R)))
