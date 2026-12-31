import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts'); sys.path.insert(0,'r4')
import numpy as np, transcribe as T, voice4 as V, eval5 as E
from scipy.io import wavfile
FS=48000
rd=E.rd
def wr(name,y): wavfile.write('r4/'+name,FS,np.round(np.clip(y,-1,1)*32767).astype(np.int16))
def match(notes,ev,a=None,b=None):
    st=np.array([n['t_stroke'] for n in notes]); res=[]
    for e in ev:
        if a is not None and not (a<=e['t']<b): continue
        k=np.nonzero((st-e['t']>-0.07)&(st-e['t']<0.03))[0]
        res.append((e,k))
    return res
def tally(notes,ev,a=None,b=None):
    r=match(notes,ev,a,b); found=right=right_early=0; cats={}; rev=fix=brk=0
    for e,k in r:
        if not len(k): continue
        found+=1; g=e['midi']+12; n=notes[k[0]]
        c=E.cat(n['midi'],g); cats[c]=cats.get(c,0)+1; right+=c=='right'; right_early+=n['midi_early']==g
        if n['midi_rev'] is not None:
            rev+=1; fix+=(n['midi_early']!=g and n['midi']==g); brk+=(n['midi_early']==g and n['midi']!=g)
    return len(r),found,right,right_early,cats,rev,fix,brk
def lvl_std(y,ts):
    v=[20*np.log10(np.sqrt(np.mean(y[int(t*FS):int((t+0.15)*FS)]**2))+1e-9) for t in ts]; return float(np.std(v))
def decay(y,ts,nxt):
    from scipy.signal import butter,sosfilt
    b=sosfilt(butter(2,[40,400],btype='band',fs=FS,output='sos'),y); k=int(0.005*FS); e=20*np.log10(np.sqrt(np.convolve(b**2,np.ones(k)/k,mode='same'))+1e-9); out=[]
    for t,n in zip(ts,nxt):
        if n-t>0.30:
            s=np.arange(int((t+0.08)*FS),int((n-0.03)*FS),int(0.01*FS)); 
            if len(s)>5: out.append(np.polyfit(s/FS,e[s],1)[0])
    return out
def passage(name,take,x,ev,a,b,real=None,A=None):
    notes=T.transcribe2(x); total=len(x)/FS; y=V.render2(notes,total,guitar=x); y*=0.3/np.abs(y).max()
    n,f,r,re,c,rev,fix,brk=tally(notes,ev,a,b)
    inn=[q for q in notes if a-0.05<=q['t_stroke']<b]
    evs=[e for e in ev if a<=e['t']<b]; ts=[e['t'] for e in evs]
    dn=decay(y,[q['t_start'] for q in inn],[q2['t_start'] for q2 in inn[1:]]+[b])
    print('%-6s strokes with an attack %d/%d (%.0f%%) | right note %d/%d (%.0f%%; early %d) | other %s | notes played %d (re-attacks %d) | revisions %d (fixed %d, broke %d) | stroke-level std: new %.1f dB, guitar %.1f, real(assembled) %.1f | decay new %.1f dB/s (n=%d)'%(name,f,n,100*f/n,r,n,100*r/n,re,{k:v for k,v in c.items() if k!='right'},len(inn),sum(q['reattack'] for q in inn),rev,fix,brk,lvl_std(y,[q['t_start'] for q in inn]),lvl_std(x,ts),lvl_std(real,ts) if real is not None else np.nan,np.median(dn) if dn else np.nan,len(dn)))
    return y
if __name__=='__main__':
    t='s6_rock90'; d=json.load(open('pairs/%s.json'%t)); x=rd('pairs/%s_guitar.wav'%t)
    y=passage('rep',t,x,d['events'],4.0,6.6,rd('pairs/%s_efinger.wav'%t)); wr('rep5_new.wav',y[int(4.0*FS):int(6.6*FS)])
    t='s6_rock142'; d=json.load(open('pairs/%s.json'%t)); x=rd('pairs/%s_guitar.wav'%t)
    y=passage('strum',t,x,d['events'],3.0,5.6,rd('pairs/%s_efinger.wav'%t)); wr('strum5_new.wav',y[int(3.0*FS):int(5.6*FS)])
    s=json.load(open('pairs/synthline.json')); ev=[{'t':t_,'midi':m-12,'dur':0.15} for t_,m in zip(s['t'],s['midi'])]; x=rd('pairs/synthline_guitar.wav')
    y=passage('line',None,x,ev,0.3,2.9,rd('pairs/synthline_efinger.wav')); wr('line5_new.wav',y[int(0.3*FS):int(2.9*FS)])
    for nm,takes in (('TUNE',E.TUNE),('HELD-OUT',E.HELD)):
        tot=[0,0,0,0,{},0,0,0]
        for t in takes:
            d=json.load(open('pairs/%s.json'%t)); x=rd('pairs/%s_guitar.wav'%t); notes=T.transcribe2(x); r=tally(notes,d['events'])
            for i in (0,1,2,3,5,6,7): tot[i]+=r[i]
            for k,v in r[4].items(): tot[4][k]=tot[4].get(k,0)+v
        print('%-8s all strokes with a bass note: attack %d/%d (%.0f%%), right %d (%.0f%% of found; early %d) %s, revisions %d (fixed %d, broke %d)'%(nm,tot[1],tot[0],100*tot[1]/tot[0],tot[2],100*tot[2]/tot[1],tot[3],{k:v for k,v in tot[4].items() if k!='right'},tot[5],tot[6],tot[7]),flush=True)
