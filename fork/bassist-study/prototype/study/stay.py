import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts'); sys.path.insert(0,'r4')
import numpy as np, transcribe as T, eval5 as E, curve_lines as C
for Lw in (0.035,0.065):
  for stay in (0.0,0.1,0.25,0.5):
    fn=lambda x,t,last=None,**k:T.pitch_pk(x,t,L=Lw,skip=0.015,last=last,hexp=0.0,root_r=0.75,stay=stay)
    a=E.run(fn,E.TUNE); b=E.run(fn,E.HELD)
    out=[]
    for sp,L_ in C.lines.items():
        ok=n=0
        for seq,x in L_:
            last=None
            for i in range(20):
                m=T.pitch_pk(x,0.1+i*sp-0.018,L=min(Lw,sp+0.02),skip=0.015,hexp=0.0,root_r=0.75,stay=stay,last=last); last=m; ok+=m==int(round(69+12*np.log2(seq[i]/440))); n+=1
        out.append('line %d ms %.0f%%'%(sp*1000,100*ok/n))
    print('delay %d stay %.2f: tune %.0f%% held %.0f%% | %s'%((Lw+0.015)*1000,stay,100*a[1].get('right',0)/a[0],100*b[1].get('right',0)/b[0],' | '.join(out)),flush=True)
