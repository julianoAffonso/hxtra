import numpy as np, json, subprocess, os, wave
FS=48000; A='voices5-13/'; B='voices5/'; at=json.load(open(A+'info.json'))['at']; D=os.path.expanduser('~/Downloads/bassist-pedaleira/')
d=lambda z: float(10*np.log10(np.mean(z**2)+1e-20))
def track(y):
    q=y[::12]; fs=FS/12; n=256; r=[]          # 64 ms windows, 8 ms hops, 32..260 Hz
    top=np.abs(q).max()
    for i in range(0,len(q)-2*n,32):
        w=q[i:i+2*n]; w=w-w.mean()
        if np.sqrt(np.mean(w**2))<top*.03: r.append(np.nan); continue
        lo,hi=int(fs/260),int(fs/32); c=np.array([np.dot(w[:n],w[k:k+n])/np.sqrt(np.dot(w[:n],w[:n])*np.dot(w[k:k+n],w[k:k+n])+1e-20) for k in range(lo,hi)])
        m=c.max(); ok=[k for k in range(1,len(c)-1) if c[k]>.93*m and c[k]>=c[k-1] and c[k]>=c[k+1]]
        if m<.8 or not ok: r.append(np.nan); continue
        k=ok[0]; p=(c[k-1]-c[k+1])/(2*(c[k-1]-2*c[k]+c[k+1])+1e-12); r.append(69+12*np.log2(fs/(k+lo+p)/440))
    return np.array(r)
def src(k,v,n):
    p=k+v+'.npy'
    if os.path.exists(p): return np.load(p).mean(1).astype('float64')
    print('   (new from the listening file: levels relative only)')
    r=subprocess.run(['ffmpeg','-nostdin','-v','error','-i',D+n+'.m4a','-f','f32le','-ac','1','-ar','48000','-'],capture_output=True,check=True).stdout
    z=np.frombuffer(r,'float32').astype('float64'); T=sum(at['notas fracas'])+FS//2; return np.r_[z,np.zeros(max(0,T-len(z)))][:T]
def off(t):
    v=t[~np.isnan(t)]; tun=np.angle(np.mean(np.exp(2j*np.pi*v)))/(2*np.pi); e=np.abs((v-tun+.5)%1-.5); return round(100*float(np.mean(e>.25)),1),round(100*float(np.mean(~np.isnan(t))),0)
for v,n in zip(('precision','jazz','hofner','acoustic','moog'),('1-Precision','2-Jazz','3-Hofner','4-Acoustic','5-Moog')):
    y={k:src(k,v,n) for k in (A,B)}; seg=[]
    for name,k in (('1.3',A),('new',B)):
        s=lambda p: y[k][at[p][0]:sum(at[p])]
        print(v,name,'strong/soft dB',round(d(s('notas')),1),round(d(s('notas fracas')),1),'| between notes %, voiced %:',off(track(s('notas'))),'soft',off(track(s('notas fracas'))))
    g={k:10**(-20/20)/np.sqrt(np.mean(y[k][:at['notas'][0]]**2)) for k in y}
    for p in ('batida','notas','notas fracas'):
        for k in (A,B): a,l=at[p]; seg+=[y[k][a:a+l]*g[k],np.zeros(FS//2)]
        seg+=[np.zeros(FS//2)]
    z=np.concatenate(seg); z*=min(1,.9/abs(z).max()); w='ab.wav'
    with wave.open(w,'wb') as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(FS); f.writeframes((z*32767).astype('<i2').tobytes())
    subprocess.run(['afconvert','-f','m4af','-d','aac','-b','160000',w,D+n+'-antigo-e-novo.m4a'],check=True,timeout=20)
os.remove('ab.wav')
