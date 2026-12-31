"""The comparison video: stock octave blocks, their chains and the five voices of Bassist; then loud against soft, the former Bassist and this one."""
import re
src=open('render.py').read(); D0=src.index("cards=[];lst=[];aud=[]"); exec(src[:D0].replace("os.path.abspath(__file__)","os.path.abspath('render.py')").replace("D+'out/'","D+'out14/'"))
for k in list(N):
    if 'bassist' in k: del N[k]
for i,(v,n) in enumerate((('precision','Precision'),('jazz','Jazz'),('hofner','Hofner'),('acoustic','Acoustic'),('moog','Moog'))): N['new14-7-bassist-%d-%s'%(i,v)]=('Bassist','one block, %s voice'%n)
cards=[];lst=[];aud=[]
def add(y,a,b,label,f):
    n=int(.02*FS); y=y.astype('float64').copy(); y[:n]*=np.linspace(0,1,n); y[-3*n:]*=np.linspace(1,0,3*n); aud.extend([y,np.zeros(int(.5*FS))]); cards.append(f'{a}|{b}|{label}|{f}.png'); lst.append((f+'.png',len(y)/FS+.5))
for t,label,s in CUT:
    for k,(a,b) in N.items(): y,i,pk=loud(get(k,t,s)); print(t,k,'%.1f LUFS'%i); add(y,a,b,label,t+'-'+k)
p=json.load(open('voices5/info.json'))['at']; L='Loud, then the same notes 18 dB softer. Nothing evened out in the video'
def both(z): return np.concatenate([z[p[q][0]:p[q][0]+int(5*FS)] for q in ('notas','notas fracas')])
g=both(np.load('voices5/input.npy').astype('float64')); add(g*(10**(-20/20)/np.sqrt(np.mean(g[:5*FS]**2)))*.7,'The guitar','no block',L,'soft-guitar')
for f,b in (('voices5-13/','before, Precision voice'),('voices5/','now, Precision voice')):
    y=both(np.load(f+'precision.npy').mean(1).astype('float64')); add(y*(10**(-20/20)/np.sqrt(np.mean(y[:5*FS]**2))),'Bassist',b,L,'soft-'+f.strip('/'))
print('longest peak',max(abs(a).max() for a in aud)); aud=[np.clip(a,-.95,.95) for a in aud]
rest=src[src.index("sp.run([D+'cards',O]+cards"):]; exec(rest)
