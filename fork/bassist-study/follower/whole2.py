"""the whole kernel in the simulator: loud against 1.4 bit for bit, soft and soft-after-loud against follow.c"""
exec(open("proof.py").read().split("def job_same")[0])
import json
D2=H+"/Desktop/hxtra/local/bassist-compare/level2/"
def sig(name):
    x=np.load(D2+"input.npy"); at=json.load(open(D2+"info.json"))["at"]
    seg=lambda k,a=0.0,b=3.0: x[at[k][0]+int(a*48000):at[k][0]+int(b*48000)]
    if name=="loud +0": return seg("4: -12")*10**(12/20)
    if name=="loud -12": return seg("4: -12")
    if name=="soft -24": return np.r_[seg("0: -24",4,7),seg("1: -24",0,2)]
    if name=="soft -30": return np.r_[seg("10: -30",4,7),seg("11: -30",0,2)]
    if name=="loud then soft": return np.r_[seg("4: -12",4,6),seg("5: -24",0,3.5)]
    if name=="soft then hum": return np.r_[seg("7: -24",0,2), np.load(H+"/Desktop/hxtra/local/bassist-compare/level3/input.npy")[4032000:4032000+int(3*48000)]]
    if name=="soft then loud": return np.r_[seg("7: -24",0,4),seg("4: -12",0,1.5)]
def job(a):
    name,voice,so=a; z=np.ascontiguousarray(sig(name),np.float32); z=z[:len(z)//48*48]
    y,cyc,_=play(NEW,z,voice)
    if name.startswith("loud +") or name.startswith("loud -"):
        o,cyc0,_=play(OLD,z,voice); return "%-15s %-9s: samples differing from 1.4: %d of %d | instr/call 1.4 %.0f, new %.0f max %d"%(name,voice,int((y!=o).sum()),len(y),cyc0.mean(),cyc.mean(),cyc.max())
    c,_=crun(so,z,voice); ref,_=crun(gs.build(R+"/block/reference.c"),z,voice)
    e=lambda a,b:20*np.log10(np.std(a-b)/(np.std(b)+1e-20)+1e-12); lv=lambda v:20*np.log10(np.std(v)+1e-12)
    return "%-15s %-9s: kernel-follow.c %.1f dB, level kernel %.1f / follow.c %.1f / today %.1f dBFS | instr/call mean %.0f max %d"%(name,voice,e(y,c),lv(y),lv(c),lv(ref),cyc.mean(),cyc.max())
if __name__=="__main__":
    so=gs.build(R+"/block/follow.c")
    J=[("loud +0","precision"),("loud +0","moog"),("loud -12","jazz"),("loud -12","hofner"),("soft -24","precision"),("soft -30","acoustic"),("loud then soft","precision"),("soft then loud","jazz"),("soft then hum","precision")]
    with multiprocessing.get_context("fork").Pool(4) as p:
        for r in p.imap(job,[(*j,so) for j in J],chunksize=1): print(r,flush=True)
