import wave
import numpy as np, json, subprocess, os
FS=48000; O='voices5/'; i=json.load(open(O+'info.json')); at=i['at']; x=np.load(O+'input.npy')
d=lambda z: float(10*np.log10(np.mean(z**2)+1e-20))
D=os.path.expanduser('~/Downloads/bassist-pedaleira/')
names=dict(precision='1-Precision',jazz='2-Jazz',hofner='3-Hofner',acoustic='4-Acoustic',moog='5-Moog')
for v,n in names.items():
    y=np.load(O+v+'.npy'); m=y.mean(1).astype('float64'); assert np.isfinite(m).all()
    a,l=at['notas']; b,k=at['notas fracas']; dy=np.abs(np.diff(m))
    print(v,'L-R',round(float(abs(y[:,0]-y[:,1]).max()),5),'peak',round(float(abs(m).max()),4),'strong/soft dB',round(d(m[a:a+l]),1),round(d(m[b:b+k]),1),'step/peak',round(float(dy.max()/abs(m).max()),3))
    z=np.clip(np.round(m*min(10**(-20/20)/np.sqrt(np.mean(m**2)),.9/abs(m).max())*32767),-32768,32767).astype('<i2'); w=O+v+'.wav'
    with wave.open(w,'wb') as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(FS); f.writeframes(z.tobytes())
    subprocess.run(['afconvert','-f','m4af','-d','aac','-b','160000',w,D+n+'.m4a'],check=True,timeout=20); os.remove(w)
