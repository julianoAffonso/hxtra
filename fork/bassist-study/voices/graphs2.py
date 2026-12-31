"""grey = the version heard (767), red = new, black = the real notes: graphs/<voice>-2.png; arg: 767 | new (first run saves 767's params)"""
import os, sys, pickle, common as C
H = os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner')
if sys.argv[1] == '767': C.NEW = H + '/ref767/tools/suboct'
import pj, model as M, draw as D
if sys.argv[1] == '767': pickle.dump({v: pj.base(v) for v in ('precision', 'jazz')}, open(H + '/p767.pkl', 'wb'))
else:
    os.makedirs(H + '/graphs', exist_ok=True); P = pickle.load(open(H + '/p767.pkl', 'rb')); M.model = pj.model; D.M.model = pj.model
    for v in P: D.draw(v, P[v], pj.base(v), pj.notes(v), f'{H}/graphs/{v}-2')
