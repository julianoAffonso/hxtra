"""the stage alone (lv_in in the DSP simulator) against follow.c, every step, on whole signals"""
import sys, os, ctypes, json, multiprocessing
H=os.path.expanduser("~"); V=H+"/Desktop/hxtra-worktrees/v14-level/tools"; R=H+"/Desktop/hxtra-worktrees/bassist-refine/tools/suboct"; D="PATH_TO/port"
sys.path.insert(0,V+"/sharc"); import sasm, ssim
sys.path.insert(0,R+"/learn"); os.chdir(R); import gs, levelrule as L, numpy as np
I0=0xB3000; W=("gain","pkr","now","nf","isopen","shut","hum","st"); A=dict(zip("w20 w20p wn wsum wmin wmax nf pkr gain p1 smax prev now half c20 c100 cw sage rose isopen known flat shut sref st hum".split(), range(517,543)))
secs, sym = sasm.assemble(open(V+"/suboct/block/bass_block.asm").read().replace("BS_DM_BASE","0xC0000").replace("BS_PM_BASE","0x8C200"), "bass.asm")
def signal(name):
    FS=48000
    if name.startswith("h/"):
        import humrule as Q; how,what,f,pk=name[2:].split("/"); return Q.signal((how,what,int(f),int(pk)))[0].astype(float)
    if name.startswith("unit"):
        return np.load(H+"/Desktop/hxtra/local/bassist-compare/level2/input.npy").astype(float)*10**(float(name[4:])/20)
    f=L.files("judge")[int(name[-1])]; x=L.take(f); kind=name[:-1]
    if kind=="seq": return np.concatenate([x*10**(g/20) for g in np.random.default_rng(int(name[-1])).permutation(L.LEVELS)])
    first, lv, what = kind.split(":"); x=L.take(f,8)*10**(float(first)/20); n=20*FS
    q=np.sin(2*np.pi*50*np.arange(n)/FS) if what=="hum" else np.random.default_rng(3).normal(0,1,n)
    return np.r_[x, q*10**(float(lv)/20)/np.sqrt(np.mean(q**2))]
def job(a):
    name, so = a
    z=np.ascontiguousarray(signal(name),np.float32); z=z[:len(z)//8*8]; n=len(z)//8
    raw=np.zeros(n,np.float32); st=np.zeros((n,8),np.float32)
    Lb=ctypes.CDLL(so); F=ctypes.POINTER(ctypes.c_float); c=lambda q:q.ctypes.data_as(F); Lb.bass_logs(c(raw),c(st)); gs.run(so,z); Lb.bass_logs(None,None)
    s=ssim.Sim(); s.load(secs)
    for q in range(517,543): s.wr(I0+q,0)
    for r,v in ((0x10,I0),(0x12,I0+128),(0x18,sym["BS_POOL"]+32),(0x2C,1),(0x24,1)): s.set(r,v)
    got=np.zeros((n,8),np.float32); top=total=0; ru=raw.view(np.uint32); out=np.zeros(n,np.uint32)
    for i in range(n):
        s.wr(I0+131,int(ru[i])); c0=s.cycles; s.call(sym["LV_IN"],limit=5000); d=s.cycles-c0; total+=d; top=max(top,d); out[i]=s.rd(I0+131)
        for j,w in enumerate(W): v=s.rd(I0+A[w]); got[i,j]=ssim.b2f(v) if j<4 else v
    def off(j):
        m=(st[:,j]>0)&(got[:,j]>0); return float(np.max(np.abs(20*np.log10(got[m,j]/st[m,j])))) if m.any() else 0.0
    y=out.view(np.float32).astype(float); ref=(raw*st[:,0]).astype(float); err=20*np.log10(np.std(y-ref)/(np.std(ref)+1e-20)+1e-12)
    one=st[:,0]==1
    return ("%-14s %6d steps | off by at most gain %.4f peak %.4f half %.4f noise %.4f dB, one side zero %d; open differs %d, shut differs %d, hum-shut %d, still %d | samples %.1f dB | gain to %.1f, shut %d, at gain 1 untouched %s | instr %.0f mean %d max"
            %(name,n,off(0),off(1),off(2),off(3),max(int(((got[:,j]>0)!=(st[:,j]>0)).sum()) for j in range(4)),(got[:,4]!=st[:,4]).sum(),(got[:,5]!=st[:,5]).sum(),(got[:,6]!=st[:,6]).sum(),(got[:,7]!=st[:,7]).sum(),err,st[:,0].max(),st[:,5].sum(),bool((out[one]==ru[one]).all()),total/n,top))
if __name__=="__main__":
    so=gs.build(D+"/follow_log.c")
    jobs=["h/ramp:0.0/soft/60/-52","h/ramp:1/solo/60/-52","h/ramp:3/soft/50/-52","h/under/soft/60/-60","h/plugged/none/50/-45","unit0","unit-12","seq0","seq1","seq2","seq3","seq4","seq5","0:-70:hum0","0:-60:hiss1","0:-50:hiss1","-30:-70:hum0","-30:-60:hum1","-30:-50:hiss0"]
    with multiprocessing.get_context("fork").Pool(4) as p:
        for r in p.imap(job,[(j,so) for j in jobs],chunksize=1): print(r,flush=True)
