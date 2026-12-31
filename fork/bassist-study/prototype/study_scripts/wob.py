import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import json,numpy as np,study_lib as L
from scipy.io import wavfile
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142']
R=[]
for t in takes:
    d=json.load(open(f'pairs/{t}.json'))
    yv=wavfile.read(f'pairs/{t}_v6.wav')[1]/32768.; yg=wavfile.read(f'pairs/{t}_guitar.wav')[1]/32768.; yr=wavfile.read(f'pairs/{t}_real.wav')[1]/32768.
    for e in d['events']:
        if e['dur']<0.25: continue
        f1=L.midi_hz(e['midi'])
        out=[]
        for y in (yv,yg,yr):
            tt,f,a=L.inst_freq(y,e['t'],f1,h=2,pre=0.0,post=0.30)
            out.append((tt,1200*np.log2(np.maximum(f*2,1)/(2*f1)),a))
        (tv,cv,av),(tg,cg,ag),(tr,cr,ar)=out
        n=min(len(tv),len(tg)); 
        ok=(av[:n]>0.25*av[:n].max())&(ag[:n]>0.25*ag[:n].max())
        for lo,hi in ((0.0,0.05),(0.05,0.10),(0.10,0.20),(0.20,0.30)):
            m=ok&(tv[:n]>=lo)&(tv[:n]<hi)
            if m.sum()>20:
                R.append((lo,'dv',np.sqrt(np.mean((cv[:n][m]-cg[:n][m])**2)),np.sqrt(np.mean((cv[:n][m]-np.median(cv[:n][tv[:n]>0.15]))**2)),np.sqrt(np.mean((cg[:n][m]-np.median(cg[:n][tg[:n]>0.15]))**2)),np.sqrt(np.mean((cr[:n][(tr[:n]>=lo)&(tr[:n]<hi)]-np.median(cr[:n][tr[:n]>0.15]))**2))))
import collections
for lo in (0.0,0.05,0.10,0.20):
    s=np.array([r[2:] for r in R if r[0]==lo])
    print('window %3d-%3d ms n=%3d  rms cents: v6 minus guitar-partial med %.0f (p90 %.0f) | v6 own scatter vs settled med %.0f | guitar scatter %.0f | real note scatter %.0f'%(lo*1000,(lo+0.05)*1000 if lo<0.1 else (lo+0.1)*1000,len(s),np.median(s[:,0]),np.percentile(s[:,0],90),np.median(s[:,1]),np.median(s[:,2]),np.nanmedian(s[:,3])))

# does the wobble depend on how far the guitar note is from the nearest band centre?
from suboct import design_bank
cent=design_bank(6000.0,200.0)[0]
print('centres',np.round(cent,1))
rows=[]
for t in takes:
    d=json.load(open(f'pairs/{t}.json'))
    yv=wavfile.read(f'pairs/{t}_v6.wav')[1]/32768.
    for e in d['events']:
        if e['dur']<0.25: continue
        f1=L.midi_hz(e['midi'])
        tt,f,a=L.inst_freq(yv,e['t'],f1,h=2,pre=0.0,post=0.30)
        ok=a>0.25*a.max()
        m=ok&(tt<0.06)
        if m.sum()<20: continue
        c=1200*np.log2(np.maximum(f*2,1)/(2*f1))
        # guitar note frequency measured from the settled v6: 2*settled bass fundamental; offset to nearest band centre
        f_g=2*f1*2**(np.median(c[(tt>0.15)&ok])/1200) if ((tt>0.15)&ok).any() else 2*f1
        off=np.min(np.abs(cent-f_g))
        rows.append((off,np.sqrt(np.mean((c[m]-np.median(c[(tt>0.15)&ok]))**2)) if ((tt>0.15)&ok).any() else np.nan))
rows=np.array(rows); rows=rows[~np.isnan(rows[:,1])]
print('n',len(rows),'corr(offset to band centre, wobble in first 60 ms)=%.2f'%np.corrcoef(rows[:,0],rows[:,1])[0,1])
for lo,hi in ((0,2),(2,4),(4,6),(6,9)):
    m=(rows[:,0]>=lo)&(rows[:,0]<hi); print('offset %d-%d Hz: n=%d wobble median %.0f cents'%(lo,hi,m.sum(),np.median(rows[m,1]) if m.any() else np.nan))
