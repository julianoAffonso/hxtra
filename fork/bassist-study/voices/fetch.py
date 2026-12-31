import json,os,sys,hashlib,urllib.parse,subprocess,concurrent.futures as F
A='audio'
SETS={'growlybass':('master','sustain',['e2','gb2','a2','c3','eb3','gb3','a3','c4','eb4','gb4'],['pp','p','f','ff'],'{n}_{v}_rr1.wav'),
 'meatbass':('master','Samples/pizz',['eb1','gb1','a1','c2','eb2','gb2','a2','c3','eb3'],['vl1','vl2','vl3','vl4'],'{n}_{v}_rr1.wav'),
 'black-and-blue-basses':('main','Samples/darkblack/reg',['e2','g2','bb2','db3','e3','g3','bb3','db4','e4'],['p','mp','mf','f'],'darkblack_{n}_{v}_rr1.wav'),
 'swagbass':('master','notes',['c2','eb2','gb2','a2','c3','eb3','gb3','a3','c4'],['p','f','fff'],'{n}_{v}_rr1.wav')}
extra={'growlybass':[('a2','f'),('e2','p'),('a3','ff')],'meatbass':[('a1','vl3'),('gb1','vl2')],'black-and-blue-basses':[('g2','mf'),('db3','p')],'swagbass':[('eb2','f'),('c3','p')]}
tot=0;jobs=[]
for r,(br,d,notes,vs,pat) in SETS.items():
    sizes={e['path']:e.get('size',0) for e in json.load(open(f'meta/karoryfer.{r}.tree.json'))['tree']}
    names=[pat.format(n=n,v=v) for n in notes for v in vs]+[pat.format(n=n,v=v).replace('rr1','rr2') for n,v in extra[r]]
    for f in names:
        p=f'{d}/{f}'
        if p not in sizes: print('missing',r,p); continue
        tot+=sizes[p]; jobs.append((r,br,p,sizes[p]))
print(len(jobs),'files',tot/1e6,'MB',flush=True)
def get(j):
    r,br,p,size=j; o=f'{A}/{r}/{os.path.basename(p)}'; os.makedirs(os.path.dirname(o),exist_ok=True)
    url=f'https://raw.githubusercontent.com/sfzinstruments/karoryfer.{r}/{br}/'+urllib.parse.quote(p)
    if not (os.path.exists(o) and os.path.getsize(o)==size): subprocess.run(['curl','-sf','--retry','2','-o',o,url],check=True,timeout=40)
    b=open(o,'rb').read(); return f'{hashlib.sha256(b).hexdigest()}  {o}  {len(b)}  {url}', len(b)==size
with F.ThreadPoolExecutor(4) as ex:
    res=list(ex.map(get,jobs))
open('FILES.sha256.txt','w').write('\n'.join(a for a,_ in res)+'\n'); print('bad sizes',sum(not b for _,b in res))
