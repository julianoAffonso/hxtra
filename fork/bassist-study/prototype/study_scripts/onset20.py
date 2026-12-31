import sys,json,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
FS=48000
T=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142','s12_padayon','s12_dust','s12_land','s12_padayon2']
sos=butter(2,[60,3000],btype='band',fs=FS,output='sos')
for k in sys.argv[1:]:
    R=[]
    for t in T:
        d=json.load(open('pairs/%s.json'%t)); y=sosfilt(sos,wavfile.read('pairs/%s_%s.wav'%(t,k))[1]/32768.)
        for e in d['events']:
            a=int((e['t']-0.02)*FS); seg=y[a:a+int(0.2*FS)]
            if len(seg)<4000: continue
            n=240; env=np.array([np.sqrt(np.mean(seg[i:i+n]**2)) for i in range(0,len(seg)-n,48)])
            pk=env[:int(0.17*FS/48)].max()
            if pk<1e-5: continue
            for thr,name in ((0.1,'-20'),(0.3,'-10')):
                pass
            R.append([ (np.argmax(env>=pk*0.1)*48+n/2)/FS*1000-20, (np.argmax(env>=pk*0.316)*48+n/2)/FS*1000-20, (np.argmax(env>=pk*0.5)*48+n/2)/FS*1000-20])
    R=np.array(R); print('%-8s ms from the stroke to broadband (60-3000 Hz) level reaching -20 / -10 / -6 dB of the note peak: median %s'%(k,np.round(np.median(R,axis=0),1)))
