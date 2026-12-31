import sys; sys.path.insert(0,__import__('os').environ.get('SUBOCT_TOOLS','.'))
import json,numpy as np,study_lib as L
from scipy.io import wavfile
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142','s12_padayon','s12_dust','s12_land','s12_padayon2']
tags=['real','efinger','epick','v6','guitar']
grid=np.arange(-0.03,0.451,0.02)
out={w:{k:[] for k in tags} for w in ('long','fast','mid')}
pk={w:{k:[] for k in tags} for w in out}
for t in takes:
    d=json.load(open(f'pairs/{t}.json'))
    ys={k:wavfile.read(f'pairs/{t}_{k}.wav')[1]/32768. for k in tags}
    for e in d['events']:
        w='long' if e['dur']>0.5 else ('fast' if e['dur']<0.2 else 'mid')
        f1=L.midi_hz(e['midi'])
        for k in tags:
            ff=f1*(2 if k=='guitar' else 1)
            tt,en=L.note_env(ys[k],e['t'],ff,post=0.46,pre=0.04)
            if len(tt)<10: continue
            db=20*np.log10(np.interp(grid,tt,en)+1e-9)
            m=grid<=min(e['dur'],0.44)
            sel=db.copy(); sel[~m]=np.nan
            i=np.nanargmax(sel); out[w][k].append(sel-sel[i]); pk[w][k].append(grid[i]*1000)
for w in out:
    print('\n##',w,'envelope dB re own peak (harmonics 1-4 of the note, 10ms RMS), median over events; time ms from stroke')
    print('%-8s'%'t_ms',' '.join('%5d'%(g*1000) for g in grid[::1]))
    for k in tags:
        A=np.array(out[w][k]); print('%-8s'%k,' '.join('%5.1f'%v for v in np.nanmedian(A,axis=0)),'| peak at %.0f ms (n=%d)'%(np.median(pk[w][k]),len(A)))
