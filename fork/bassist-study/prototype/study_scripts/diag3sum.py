import json,glob,numpy as np
D=[json.load(open(f)) for f in glob.glob('diag3_*.json')]
for k in ('efinger','v6','A','A_di','B','B_di'):
    H=np.array([h for d in D for h in d[k]['h']]); N=np.array([h for d in D for h in d[k]['hnr']])
    print('%-8s n=%d harmonics 1-20 (dB re strongest): %s'%(k,len(H),' '.join('%.0f'%v for v in np.nanmedian(H,axis=0))))
    print('         HNR per band 100-400/400-800/800-1600: %s'%np.round(np.nanmedian(N[:,:3],axis=0),1))
