import sys, os, json, glob, zipfile, numpy as np
from scipy.io import wavfile
import model as M, an
os.environ['BASS_C'] = M.S + '/block/follow.c'
import block_c as B
D = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup')
z = zipfile.ZipFile(os.path.expanduser('~/Desktop/hxtra/local/suboct-real/annotation.zip'))
names = {os.path.basename(n)[:-5]: n for n in z.namelist() if n.endswith('.jams')}
found = []
for stem in sorted(names):
    p = f'{D}/{stem}_mix.wav'
    if not os.path.exists(p): continue
    j = json.loads(z.read(names[stem])); ns = sorted((d['time'], d['duration'], d['value']) for a in j['annotations'] if a['namespace'] == 'note_midi' for d in a['data'])
    for i, (t, d, v) in enumerate(ns):
        if d >= 1.0 and 40 <= v <= 58 and not any(t - 0.15 < u < t + 1.0 and k != i for k, (u, _, _) in enumerate(ns)): found.append((p, t, d, v))
print(len(found))
res = {'guitar': []}; V = ('precision', 'jazz', 'hofner', 'acoustic')
for p, t, d, v in found[:40]:
    fs, x = wavfile.read(p); x = x.astype(float) / (32768 if x.dtype == np.int16 else 1)
    if fs != 48000: from scipy.signal import resample_poly; x = resample_poly(x, 48000, fs)
    s = np.r_[np.zeros(9600), x[int((t - .02) * 48000): int((t + 1.4) * 48000)]]; s = s * 0.25 / np.abs(s).max()
    def lev(y):
        y = y[9600:]; on = an.onsets(y) if len(y) else 0; y = y[on:]; pk = an.env(y)[:14400].max()
        return [10 * np.log10(np.mean(y[int(a * 48000):int(b * 48000)] ** 2) + 1e-20) - pk if int(b * 48000) <= len(y) else None for a, b in M.WIN]
    res['guitar'].append(lev(s))
    for vo in V: res.setdefault(vo, []).append(lev(B.bass(s, vo)))
for k, q in res.items():
    print(k.ljust(10), [round(float(np.median([r[i] for r in q if r[i] is not None])), 1) for i in range(4)])
N = json.load(open(M.R + '/notes.json'))
for vo in V:
    q = M.notes(vo); print('real', vo.ljust(9), [round(float(np.median([n['lev'][i] for n in q if n['lev'][i] is not None])), 1) for i in range(4)])
