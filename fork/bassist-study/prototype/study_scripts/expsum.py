import json,glob,numpy as np,sys
V=sys.argv[1:] or ['base','li10','li10c6','li07','ex10','li10ex10']
takes=['chords_E','rock_A','bossa_Eb','bossa_E','comp_Bb','low_strings_Eb','low_strings_E','s6_rock117','s6_rock90','s6_ss107','s6_rock142','s12_padayon','s12_dust','s12_land','s12_padayon2']
def med(v):
    v=[x for x in v if x is not None and not np.isnan(x)]; return np.median(v) if v else np.nan
print('%-9s %6s %6s %6s %6s %6s %6s %6s %6s %6s %6s %s'%('variant','t50','t50fast','hi2_30','hi2_100','peakms','at50','at400','corr','sd','<-10%','clicks per take'))
for v in V:
    R=[json.load(open(f'pairs/{t}_{v}.json')) for t in takes if glob.glob(f'pairs/{t}_{v}.json')]
    if len(R)<len(takes): print(v,'incomplete',len(R)); 
    ev=[e for r in R for e in r['events']]
    f=lambda k,sel=lambda e:True: med([e.get(k) for e in ev if sel(e)])
    de=np.array([q for r in R for q in r['deficit']])
    print('%-9s %6.1f %6.1f %6.1f %6.1f %6.0f %6.1f %6.1f %6.2f %6.2f %6.1f  %s  rms %+.1f'%(v,f('t50'),f('t50',lambda e:'fast' in e['kinds']),f('hi2_first30'),f('hi2_100_200'),f('peak_ms'),f('at50'),f('at400'),np.mean([r['corr'] for r in R]),np.mean([r['sd'] for r in R]),100*np.mean(de<-10),sum(r['clicks'] for r in R),np.mean([r['rms_db'] for r in R])))
