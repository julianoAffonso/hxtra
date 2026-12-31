"""The final fit (one-word fall: ramp of 1.2 s; sustain windows count to 55 dB down) -> voices.py. usage: pj_write.py precision|jazz [jazz's weight of the high notes]"""
import sys, re, json, numpy as np
import pj, model as M, common as C, voices as V
v = sys.argv[1]; wh = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
assert not V.VOICE[v].get('die')
N = pj.notes(v)
if wh != 1:
    N = N + [dict(n) for n in N if n['f0'] >= 62 and not n['unseen']]
pj.FL = [40, 40, 55, 55]; Q, x = pj.fit(v, 'v2', .3, -1.2, N, reg=5.0)
un = [n for n in pj.notes(v) if n['unseen']]
def rep(tag, P):
    a = pj.distance(P, un); pj.FL = [40] * 4; b = pj.distance(P, un); j = pj.distance(P, pj.notes(v, pj.JUDGE[v])); pj.FL = [40, 40, 55, 55]
    print(tag, 'unseen40', {k: round(b[k], 1) for k in ('all', 'low', 'high', 'w0', 'w1', 'w2', 'w3')}, 'judge', round(j['all'], 1), '| floor55', {k: round(a[k], 1) for k in ('all', 'low', 'high', 'w2', 'w3')})
rep('767', pj.base(v)); rep('new', Q)
die = -float(Q['dec'][2])
v24, v64 = x[:10].copy(), x[10:20].copy()
def power(P, f0):
    g = pj.model(P, dict(f0=f0, strength=.5), 1); f = M.K * f0; return 10 * np.log10(np.sum(10 ** (g / 10) * f * f / (f * f + 60 ** 2)))
B0 = pj.base(v); d41, d82 = power(Q, 41.0) - power(B0, 41.0), power(Q, 82.0) - power(B0, 82.0)      # the register keeps the loudness it had: only the colour moves
v24 -= d41; v64 -= d82; print('register level taken out: %.1f dB at 41 Hz, %.1f dB at 82 Hz' % (d41, d82))
dh = (v64 - v24) / 0.4; lo = v24 - 0.24 * dh; hi = lo + dh
K = M.K; tilt = np.where(K >= 3, 1.44 * (K - 6) + 0.7 * V.VOICE[v]['clear'], 0); lo, hi = lo - tilt, hi - tilt
bright = x[21] / 0.4 - 0.7
old = V.VOICE[v]; f = lambda a: '[' + ', '.join(f'{q:.1f}' for q in a) + ']'
fall = '[' + ', '.join(f'({a}, {b})' for a, b in old['fall']) + ']'
entry = (f'    "{v}": dict(lo={f(lo)}, hi={f(hi)},\n' + ' ' * 18 + f'comp={old["comp"]}, bright={bright:.2f}, clear={old["clear"]}, touch={Q["touch"]:.1f}, fill={old["fill"]}, die={die:.2f}, body={old["body"]}, fall={fall}, tone={old["tone"]}),\n')
p = C.NEW + '/voices.py'; s = open(p).read()
s, n = re.subn(r'    "%s": dict\(lo=.*?tone=[\d.]+\),\n' % v, lambda m: entry, s, count=1, flags=re.S); assert n == 1; open(p, 'w').write(s)
print(entry)
