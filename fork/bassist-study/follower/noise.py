import os,sys,warnings; warnings.simplefilter("ignore")
sys.path.insert(0,os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct/learn'))
from gs import *
B_=os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/')
for name,src in (('reference (gate 0.004)',BLOCK+'reference.c'),('gate 0.001',B_+'lv_gate4.c'),('gate 0.0004',B_+'lv_gate.c')):
    so=build(src); out=[]
    for n in (-90,-80,-70,-60,-50):
        x=at_level(np.zeros(48000*20),noise=n,seed=1); y,d=run(so,x); t=np.arange(len(x))/48000
        h=at_level(np.sin(2*np.pi*60*t)*10**(n/20)*np.sqrt(2),noise=-120); y2,_=run(so,h)
        f=lambda v:20*np.log10(np.sqrt(np.mean(v[48000:]**2))+1e-9); out.append(f"{n}: {f(y):.0f}/{f(y2):.0f}")
    print(f"{name:24s} bass out, dBFS rms, for input at that rms (white noise / 60 Hz hum):", ' | '.join(out))
