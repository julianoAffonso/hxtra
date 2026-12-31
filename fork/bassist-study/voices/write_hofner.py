import json, re, common as C, opts
O = opts.O_['B']; t = dict(O, **opts.CH['B']); p = C.NEW + '/voices.py'; s = open(p).read()
fall = '[' + ', '.join(f'({a}, {b})' for a, b in t['fall']) + ']'
entry = (f'    "hofner": dict(lo={t["lo"]}, hi={t["hi"]},\n                  comp={t["comp"]}, bright={t["bright"]}, clear={t["clear"]}, touch={t["touch"]}, fill={t["fill"]}, body={O["body_set"]:.3f}, fall={fall}, tone={t["tone"]}),\n')
s, n = re.subn(r'    "hofner": dict\(lo=.*?tone=[\d.]+\),\n', lambda m: entry, s, count=1, flags=re.S); assert n == 1
g = {}; exec(s[s.index('LEVEL = {'):].split('\n')[0], g); L = g['LEVEL']
# the Body knob keeps the loudness: the steps measured for this table, on the 0 of Body 5
L['hofner'] = tuple(round(L['hofner'][1] + O['level'][i], 2) for i in range(3))
s = re.sub(r'LEVEL = \{.*?\}', 'LEVEL = {' + ', '.join(f'"{k}": {v}' for k, v in L.items()) + '}', s, count=1)
s = s.replace('"hofner" is NOT measured\n# on a Hofner: it follows Karoryfer\'s darkblack (hollow body) and Swagbass (old flatwounds).', '"hofner" is not measured\n# on a Hofner (no open recording found): it is calculated from the 500/1\'s geometry, with flatwound losses fitted on Swagbass (CHAIN.md).')
open(p, 'w').write(s)
