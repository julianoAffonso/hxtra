from common import *
import block_c as B, refine as R
from scipy.signal import butter,sosfilt
def one(key):
    x,nts=T.get(key); part=[q for q in E.part_from_annotation(nts,len(x)/48000) if q[0]>=0]; d={}; y=B.bass(x,'precision',dbg=d)
    w=12*np.log2(d['f0']/55); A=np.sqrt(np.convolve(y**2,np.ones(480)/480,'same'))[::8][:len(w)]
    h=sosfilt(butter(2,1000,'high',fs=48000,output='sos'),x); e=np.array([np.sqrt(np.mean(h[i:i+96]**2)) for i in range(0,len(h)-96,48)])
    out=[];prev=None;pt=None
    for t,f,m,te in part:
        i=int(t*6000); ee=min(int(te*6000),i+1500); want=12*np.log2(2*f/55); new=prev is None or abs(prev-want)>.8; pv=prev; prev=want
        # audio onset: biggest rise of the >1 kHz envelope within -60..+100 ms
        k=int(t*1000); a,b=max(k-60,1),min(k+100,len(e)-1); rise=[e[j]-np.min(e[max(j-8,0):j]) for j in range(a,b)]; off=a+int(np.argmax(rise))-k
        if ee-i<480 or ee>len(w): out.append(('skip',t,(te-t)*1000)); continue
        out.append(('ev',t,(te-t)*1000,new,pv,want,w[max(i-60,0)],w[i],off))
    return out
for k in keys(TUNE):
    o=one(k); ev=[q for q in o if q[0]=='ev']; sk=[q for q in o if q[0]=='skip']
    nz=[q for q in ev if q[3] and (abs(q[7]-q[5])<.8 or abs(abs(q[7]-q[5])-12)<.8)]
    off=np.array([q[8] for q in ev])
    print(f"{k[:26]:26s} ev {len(ev)} skipped {len(sk)} gap<120ms {sum(q[2]<120 for q in ev)} | changed {sum(q[3] for q in ev)}, of which already on it at t {len(nz)} (octave only {sum(abs(q[7]-q[5])>=.8 for q in nz)}) | onset offset ms med {np.median(off):.0f} p10 {np.percentile(off,10):.0f} p90 {np.percentile(off,90):.0f}")
    for q in nz[:6]: print('    t %.2f gap %.0f prev want %s want %.1f block at t-10ms %.1f at t %.1f off %d'%(q[1],q[2],'%.1f'%q[4] if q[4] is not None else '-',q[5],q[6],q[7],q[8]))
