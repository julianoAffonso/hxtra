"""Jazz = 767's row and only the fall of the highs: distances for some slopes. 'set D' writes it into voices.py"""
import sys, re, numpy as np, pj, common as C
if len(sys.argv) > 2:
    p = C.NEW + '/voices.py'; s = open(p).read(); ref = open(sys.argv[3]).read()
    row = re.search(r'    "jazz": dict\(lo=.*?tone=[\d.]+\),\n', ref, re.S).group(0).replace('fill=0.9, ', f'fill=0.9, die={float(sys.argv[2])}, ')
    s = re.sub(r'    "jazz": dict\(lo=.*?tone=[\d.]+\),\n', lambda m: row, s, count=1, flags=re.S)
    L = re.search(r'"jazz": (\([^)]*\))', ref[ref.index('LEVEL = {'):]).group(1); i = s.index('LEVEL = {'); s = s[:i] + re.sub(r'"jazz": \([^)]*\)', '"jazz": ' + L, s[i:], count=1); open(p, 'w').write(s)
else:
    N = pj.notes('jazz'); un = [n for n in N if n['unseen']]; B = pj.base('jazz')
    for d in (0, .6, .9, 1.33, 1.8):
        Q = dict(B, dec=-d * np.maximum(np.arange(1, 11) - 2, 0), tau=-1.2); a = pj.distance(Q, un); pj.FL = [40, 40, 55, 55]; b = pj.distance(Q, un); pj.FL = [40] * 4
        print(d, {k: round(a[k], 1) for k in ('all', 'low', 'high', 'w3')}, 'floor55', {k: round(b[k], 1) for k in ('all', 'w3')}, 'judge', round(pj.distance(Q, pj.notes('jazz', pj.JUDGE['jazz']))['all'], 1))
