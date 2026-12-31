import zipfile, json, os, glob
D = os.path.expanduser('~/Desktop/hxtra/local/bassist-refine/dl-guitarset-1230/pickup')
have = {os.path.basename(p)[:-8]: p for p in glob.glob(D + '/*_mix.wav')}
z = zipfile.ZipFile(os.path.expanduser('~/Desktop/hxtra/local/suboct-real/annotation.zip'))
out = []
for name in z.namelist():
    stem = os.path.basename(name)[:-5]
    if stem not in have or not stem.endswith('solo'): continue
    ev = []
    for a in json.loads(z.read(name))['annotations']:
        if a['namespace'] == 'note_midi': ev += [(o['time'], o['duration'], round(o['value'])) for o in a['data']]
    ev.sort()
    for i, (t, d, m) in enumerate(ev):
        q = [e for e in ev if t <= e[0] < t + 4.3]
        if len(q) < 5 or len(q) > 12: continue
        low = sum(40 <= e[2] <= 45 for e in q) / len(q); over = sum(max(0, a[0] + a[1] - b[0]) for a, b in zip(q, q[1:]))
        if low >= .6 and over < .5 and min(e[2] for e in q) >= 40 and max(e[2] for e in q) <= 50 and (i == 0 or t - ev[i - 1][0] > .15):
            out.append((low - over * .2, len({e[2] for e in q}), stem, t, [(round(e[0] - t, 3), round(e[1], 3), e[2]) for e in q]))
for r in sorted(out, reverse=True, key=lambda r: (r[1], r[0]))[:5]: print(r)
print(len(out), len(have))
