import sys,os,json; sys.path.insert(0,os.environ['SUBOCT_TOOLS']); sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts'); sys.path.insert(0,'r4')
import numpy as np, gates as G
t='s6_rock142'; d=json.load(open('pairs/%s.json'%t)); x=G.rd('pairs/%s_guitar.wav'%t)
y=G.passage('strum',x,G.rd('pairs/%s_efinger.wav'%t),G.rd('pairs/%s_A_di.wav'%t),d['events'],3.0,5.6,'soft2_stay',0.035,0.015)
FS=48000
for k,src in (('real',G.rd('pairs/%s_efinger.wav'%t)),('A',G.rd('pairs/%s_A_di.wav'%t)),('new',y)):
    G.wr('strum_%s.wav'%k,src[int(3.0*FS):int(5.6*FS)])
