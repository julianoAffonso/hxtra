import json, re, numpy as np, model as M, voices as V
F = json.load(open(M.R + '/fit.json')); K = M.K
FALL = dict(precision=[(0.0, 0.0), (0.15, -0.5), (0.55, 0.0), (1.15, 3.0)], jazz=[(0.0, 0.0), (0.2, -3.0), (0.55, -3.5), (1.15, -2.0)],
            hofner=[(0.0, 0.0), (0.1, -0.3), (0.55, -1.0), (1.15, -1.0)], acoustic=[(0.0, 0.0), (0.2, -3.5), (0.55, -5.0), (1.15, -5.0)])
import subprocess
import os, ast as _a
FALL.update(_a.literal_eval(os.environ.get('FALL', '{}')))
src = subprocess.run(['git', '-C', M.S, 'show', 'HEAD:tools/suboct/voices.py'], capture_output=True, text=True).stdout
for v in FALL:
    x = np.array(F[v]['x']); v24, v64 = x[:10], x[10:20]; dh = (v64 - v24) / 0.4; lo = v24 - 0.24 * dh; hi = lo + dh
    tilt = np.where(K >= 3, 1.44 * (K - 6) + 0.7 * V.VOICE[v]['clear'], 0)
    lo, hi = lo - tilt, hi - tilt; top = lo[0] - V.VOICE[v]['lo'][0]; lo, hi = lo - top, hi - top          # the fundamental stays where it was at 41 Hz
    bright = x[20] / 0.4 - 0.7
    f = lambda a: '[' + ', '.join(f'{q:.1f}' for q in a) + ']'
    fall = '[' + ', '.join(f'({a}, {b})' for a, b in FALL[v]) + ']'
    old = V.VOICE[v]
    entry = (f'    "{v}": dict(lo={f(lo)}, hi={f(hi)},\n' + ' ' * 18 + f'comp={old["comp"]}, bright={bright:.2f}, clear={old["clear"]}, touch={x[21]:.1f}, fill={old["fill"]}, body={old["body"]}, fall={fall}, tone={old["tone"]}),\n')
    pat = re.compile(r'    "%s": dict\(lo=.*?tone=[\d.]+\),\n' % v, re.S)
    assert len(pat.findall(src)) >= 1; src = pat.sub(lambda m: entry, src, 1)
m = json.load(open(M.R + '/moog.json'))
src, n = re.subn(r'far=dict\(lo=\[[^\]]*\], hi=\[[^\]]*\]', f'far=dict(lo={m["lo"]}, hi={m["hi"]}', src); assert n == 1
src = src.replace('# dB of harmonics 1.. for a bass note of 41 Hz and of 82 Hz; straight line between\n', '''# dB of harmonics 1.. for a bass note of 41 Hz and of 82 Hz; straight line between.
# Fitted on 2026-12-30 to single notes of real instruments (CHAIN.md, "Five voices"; the tables before: tag bassist-voices-before). Precision: an old
# Fender P-Bass, picked (tim.kahn, CC BY 4.0). Jazz: Karoryfer Growlybass. Acoustic: Karoryfer Meatbass and the Iowa double bass. "hofner" is NOT measured
# on a Hofner: it follows Karoryfer's darkblack (hollow body) and Swagbass (old flatwounds). Moog: only the far end of its Body knob moved, a little.
''').replace('    # from the Precision by where the pickups sit (pickups.py); no recording of either was at hand\n', '')
open(M.S + '/voices.py', 'w').write(src)
