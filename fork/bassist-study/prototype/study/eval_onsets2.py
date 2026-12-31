import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS'])
import numpy as np, transcribe as T
from scipy.io import wavfile
def rd(p): return wavfile.read(p)[1]/32768.
x=rd('pairs/s6_rock90_guitar.wav'); ev=[e for e in json.load(open('pairs/s6_rock90.json'))['events'] if 4.0<=e['t']<6.6]
for thr in (4.0,6.0):
    o,_,_=T.onsets(x,thr_db=thr); o=o[(o>3.9)&(o<6.7)]
    for lo,hi in ((-0.04,0.04),(-0.07,0.03)):
        h=sum(((o-e['t']>lo)&(o-e['t']<hi)).any() for e in ev); print('thr',thr,'window',lo,hi,'found',h,'/',len(ev),'detected in passage',len(o))
    print('  event times',np.round([e['t'] for e in ev],2)); print('  onsets      ',np.round(o,2))
