"""blend.py alpha: voices.py = today + alpha * (the full fit - today), for precision, jazz, hofner, acoustic (tables and fall); then run level.py."""
import sys, re, ast, subprocess, json, numpy as np, common as C
S = C.NEW; full = open(C.R + '/voices.full.py').read()
old = subprocess.run(['git', '-C', S, 'show', 'HEAD:tools/suboct/voices.py'], capture_output=True, text=True).stdout
A = json.loads(sys.argv[1]); out = full
def V(src):
    g = {}; exec(src[src.index('VOICE = {'):src.index('# a fixed tone stage')], g); return g['VOICE']
o, f = V(old), V(full)
for v, a in A.items():
    mix = lambda k: [round(float((1 - a) * p + a * q), 1) for p, q in zip(o[v][k] + [-70.0] * (10 - len(o[v][k])), f[v][k])]
    t = sorted({x for x, _ in o[v]['fall']} | {x for x, _ in f[v]['fall']})
    ts = [0.0, 0.2, 0.55, 1.15]; fall = [(x, round(float((1 - a) * np.interp(x, *zip(*o[v]['fall'])) + a * np.interp(x, *zip(*f[v]['fall']))), 2)) for x in ts]
    m = re.search(r'    "%s": dict\(.*?tone=[\d.]+\),\n' % v, out, re.S); e = m.group(0)
    for k in ('lo', 'hi'): e = re.sub(k + r'=\[[^\]]*\]', f'{k}={mix(k)}', e, count=1)
    for k in ('bright', 'touch'): e = re.sub(k + r'=[\d.\-]+', f'{k}={(1 - a) * o[v][k] + a * f[v][k]:.2f}', e)
    e = re.sub(r'fall=\[[^\]]*\]', 'fall=[' + ', '.join(f'({x}, {y})' for x, y in fall) + ']', e)
    out = out[:m.start()] + e + out[m.end():]
open(S + '/voices.py', 'w').write(out)
