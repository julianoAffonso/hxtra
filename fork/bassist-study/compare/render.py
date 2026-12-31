import os, sys, json, subprocess as sp, numpy as np
FS=48000; D=os.path.dirname(os.path.abspath(__file__))+'/'; O=D+'out/'; os.makedirs(O,exist_ok=True)
at={'slow-chords':0,'strumming':14*FS,'bossa':26*FS}
N={'0-guitar':('The guitar','no block'),'1-simple-pitch':('Simple Pitch','-12, wet only'),'2-boctaver':('Boctaver','-1 Oct only, no dry'),'3-poly-capo':('Poly Capo','-12'),'4-poly-pitch':('Poly Pitch','-12'),
   '5-chain-poly-pitch':('Poly Pitch, in a chain','crossover at 120 Hz + compressor + Poly Pitch -12'),'6-chain-boctaver':('Boctaver, in a chain','crossover at 120 Hz + compressor + Boctaver'),
   '7-bassist-precision':('Bassist','one block, Precision voice'),'8-bassist-jazz':('Bassist','one block, Jazz voice')}
CUT=[('slow-chords','Slow chords',7.5),('strumming','Fast strumming',5.5)]
def get(k,t,s):
    a=at[t]; y=np.load(D+k+'.npy')[a:a+int(s*FS),:2].mean(1); return y
def loud(y,db=-20.0):
    p=y.astype('<f4').tobytes(); r=sp.run(['ffmpeg','-hide_banner','-f','f32le','-ar','48000','-ac','1','-i','-','-af','ebur128','-f','null','-'],input=p,capture_output=True).stderr.decode()
    i=float(r.rsplit('I:',1)[1].split('LUFS')[0]); z=y*10**((db-i)/20); pk=abs(z).max(); return z*(min(1,.9/pk)), i, pk
cards=[];lst=[];aud=[]
for t,label,s in CUT:
    for k,(a,b) in N.items():
        y,i,pk=loud(get(k,t,s)); f=int(.02*FS); y[:f]*=np.linspace(0,1,f); y[-f*3:]*=np.linspace(1,0,f*3); aud+=[y,np.zeros(int(.5*FS))]
        print(t,k,'%.1f LUFS, peak after %.2f'%(i,pk)); cards.append(f'{a}|{b}|{label}|{t}-{k}.png'); lst.append((f'{t}-{k}.png',s+.5))
sp.run([D+'cards',O]+cards,check=True)
open(O+'list.txt','w').write(''.join(f"file '{f}'\nduration {d}\n" for f,d in lst)+f"file '{lst[-1][0]}'\n")
np.concatenate(aud).astype('<f4').tofile(O+'a.raw')
sp.run(['ffmpeg','-v','error','-y','-f','concat','-i',O+'list.txt','-f','f32le','-ar','48000','-ac','1','-i',O+'a.raw','-filter_complex','[1:a]showwaves=s=1100x200:mode=cline:rate=25:colors=0xF9B84D:draw=full,format=rgba[w];[0:v]fps=25[b];[b][w]overlay=90:400:format=rgb:shortest=1,format=yuv420p[v]','-map','[v]','-map','1:a','-c:v','libx264','-crf','26','-preset','medium','-c:a','aac','-b:a','160k','-movflags','+faststart',O+'bassist-comparison.mp4'],check=True)
os.remove(O+'a.raw'); print(round(os.path.getsize(O+'bassist-comparison.mp4')/1e6,1),'MB')
