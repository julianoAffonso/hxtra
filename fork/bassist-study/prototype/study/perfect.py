import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS'])
import numpy as np, study_lib as L, voice4 as V
from scipy.io import wavfile
FS=48000
def wr(name,y): wavfile.write('r4/'+name,FS,np.round(np.clip(y,-1,1)*32767).astype(np.int16))
def rd(p): return wavfile.read(p)[1]/32768.
def cut(y,a,b): return y[int(a*FS):int(b*FS)]
# repeated notes
d=json.load(open('pairs/s6_rock90.json')); ev=d['events']
g=np.array([e['guitar']['peak'] for e in ev]); lv=10**((g-g.max())/20)
notes=[(e['t'],L.midi_hz(e['midi']),l) for e,l in zip(ev,lv)]
y=V.render(notes,d['total']); y*=0.3/np.abs(y).max()
for nm,a,b in (('rep',4.0,6.6),):
    wr('rep_perfect.wav',cut(y,a,b)); wr('rep_real.wav',cut(rd('pairs/s6_rock90_efinger.wav'),a,b)); wr('rep_A.wav',cut(rd('pairs/s6_rock90_A_di.wav'),a,b)); wr('rep_guitar.wav',cut(rd('pairs/s6_rock90_guitar.wav'),a,b))
# line
s=json.load(open('pairs/synthline.json')); ts=s['t']; mi=s['midi']
notes=[(t,L.midi_hz(m-12),1.0) for t,m in zip(ts,mi)]
tot=len(rd('pairs/synthline_guitar.wav'))/FS
y=V.render(notes,tot); y*=0.3/np.abs(y).max()
wr('line_perfect.wav',cut(y,0.3,2.9)); wr('line_real.wav',cut(rd('pairs/synthline_efinger.wav'),0.3,2.9)); wr('line_A.wav',cut(rd('pairs/synthline_A_di.wav'),0.3,2.9)); wr('line_guitar.wav',cut(rd('pairs/synthline_guitar.wav'),0.3,2.9))
