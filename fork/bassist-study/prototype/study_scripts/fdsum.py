import json,glob,numpy as np
R=[r for f in glob.glob('fd_*.json') for r in json.load(open(f))]
def cls(r): return 'fast <200' if r['sp']<0.2 else ('mid 200-450' if r['sp']<0.45 else 'slow >450')
def med(v):
    v=[x for x in v if x is not None and not np.isnan(x)]; return (np.median(v),len(v)) if v else (np.nan,0)
for c in ('fast <200','mid 200-450','slow >450'):
    s=[r for r in R if cls(r)==c]; print('\n##',c,'n=%d  median spacing %.0f ms; stroke registered near the event: %.0f%%'%(len(s),1000*np.median([r['sp'] for r in s]),100*np.mean([r['reg'] for r in s])))
    print('  age of the brightness table at +30 ms / +80 ms after the stroke (ms; 0-30 = bright, 100+ = dark): %.0f / %.0f ; share of events whose age at +30 ms is over 60 ms: %.0f%%'%(med([r['age30'] for r in s])[0],med([r['age80'] for r in s])[0],100*np.mean([r['age30']>60 for r in s])))
    for k in ('real','v6','A','guitar'):
        t50=med([r.get('t50_'+k) for r in s]); t50h=med([r.get('t50h_'+k) for r in s]); sp=np.median([r['sp'] for r in s])*1000
        print('  %-7s body (harm 1-4) half-rise %5.1f ms (%2.0f%% of the note; n=%d) | harm 3-12 half-rise %5.1f ms (%2.0f%% of note) | harm 3-12 at the note end re its peak %5.1f dB | level at the end re start %5.1f dB'%(k,t50[0],100*t50[0]/sp,t50[1],t50h[0],100*t50h[0]/sp,med([r.get('hend_'+k) for r in s])[0],med([r.get('fall_'+k) for r in s])[0]))
    print('  pitch of the block against the guitar partial in the first 120 ms (cents rms): v6 %.0f  A %.0f (n=%d)'%(med([r.get('pj_v6') for r in s])[0],med([r.get('pj_A') for r in s])[0],med([r.get('pj_v6') for r in s])[1]))
