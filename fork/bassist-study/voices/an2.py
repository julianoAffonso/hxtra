"""the second references -> ../notes2.json"""
import os, re, glob, json, numpy as np, an
from concurrent.futures import ProcessPoolExecutor
R = an.R; S = os.path.expanduser('~/Desktop/hxtra/local/bassist-voices')
J = []
for line in open(S + '/FILES.pbass-finger.txt'):
    m = re.search(r'(pbass-finger|squier-p)/(\d+)\.mp3\s+"([^"]+)"', line)
    if not m or m.group(1) == 'pbass-finger': continue
    t = m.group(3); n = re.search(r'([A-G]#?)(\d)', t) or re.search(r'Single ([A-G]#?)', t)
    J.append(('pfinger' if m.group(1) == 'pbass-finger' else 'squierp', f'{R}/wav/{m.group(1)}/{m.group(2)}.wav', n.group(1).lower(), .66, m.group(2)))
for p in sorted(glob.glob(R + '/wav/pbass-finger-orig/*.wav')): J.append(('pfinger', p, re.search(r'bass-([a-g]#?)\d', p).group(1), .66, os.path.basename(p)[:5]))
for i, n in ((396122, 'a'), (396121, 'c'), (396119, 'e'), (396120, 'g')): J.append(('jazz2', f'{R}/wav/cabled_mess/{i}.wav', n, .66, str(i)))
for p in glob.glob(R + '/wav/freepats/*.wav'): J.append(('yamaha', p, os.path.basename(p)[:-4].lower(), .66, ''))
import multiprocessing
if __name__ != '__main__': raise SystemExit
with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context('fork')) as ex: out = list(ex.map(an.one, J))
json.dump(out, open(os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner/notes2.json'), 'w'))
for v in ('pfinger', 'squierp', 'jazz2', 'yamaha'):
    q = [o for o in out if o['voice'] == v]
    print(v, len(q), 'f0', sorted(round(o['f0']) for o in q), 'attack', round(1000 * float(np.median([o['attack'] for o in q]))), 'lev', [round(float(np.median([o['lev'][i] for o in q if o['lev'][i] is not None])), 1) if any(o['lev'][i] is not None for o in q) else None for i in range(4)])
    for w in (1, 3):
        H = [np.array(o['H'][w][:10]) - o['H'][w][0] for o in q if o['H'][w] is not None and 58 <= o['f0'] <= 118]
        if H: print('    62-118', an.WIN[w], np.round(np.median(H, 0)).astype(int).tolist(), len(H))
import model as M
for v in ('precision', 'jazz'):
    q = [o for o in M.notes(v) if o['f0'] >= 58]
    for w in (1, 3):
        H = [np.array(o['H'][w][:10]) - o['H'][w][0] for o in q if o['H'][w] is not None]
        print(v, '62-118', an.WIN[w], np.round(np.median(H, 0)).astype(int).tolist(), len(H))
