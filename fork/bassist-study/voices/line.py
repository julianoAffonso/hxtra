import os, json, zipfile, numpy as np
from scipy.io import wavfile
D = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup')
z = zipfile.ZipFile(os.path.expanduser('~/Desktop/hxtra/local/suboct-real/annotation.zip'))
c = []
for n in z.namelist():
    s = os.path.basename(n)[:-5]
    if not n.endswith('_solo.jams') or not os.path.exists(f'{D}/{s}_mix.wav'): continue
    j = json.loads(z.read(n)); ns = sorted((d['time'], d['duration'], d['value']) for a in j['annotations'] if a['namespace'] == 'note_midi' for d in a['data'])
    for i, (t0, _, _) in enumerate(ns):
        w = [q for q in ns if t0 <= q[0] < t0 + 5.5]
        if len(w) < 6 or len(w) > 14 or not all(40 <= round(v) <= 57 for _, _, v in w): continue
        if any(u[0] < t0 < u[0] + u[1] - .05 for u in ns): continue
        ov = sum(max(0, a[0] + a[1] - b[0]) for a, b in zip(w, w[1:])); gap = np.diff([q[0] for q in w]).min()
        if gap < .2: continue
        cover = sum(min(d, (w[k + 1][0] if k + 1 < len(w) else t0 + 5.5) - t) for k, (t, d, v) in enumerate(w)) / 5.5
        c.append((cover - ov - 0.02 * abs(len(w) - 9), s, t0, [(round(t - t0, 3), round(d, 3), int(round(v))) for t, d, v in w]))
c.sort(reverse=True)
for x in c[:5]: print(x)
json.dump(c[0], open(os.path.expanduser('~/Desktop/hxtra/local/bassist-voices/line.json'), 'w'))
