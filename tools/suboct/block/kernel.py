"""kernel.py - writes bass_block.asm, the Bassist block's SHARC kernel: the steps of the study's C (tools/suboct/block/follow.c, the same names), with
the small compiler tosharc.py, the level stage of level.py, and the routines shrink() shares. The numbers come from tables.py.

usage: python3 tools/suboct/block/kernel.py            writes bass_block.asm (numpy only)

In the source it writes, BS_DM_BASE and BS_PM_BASE are the addresses of its data and code. pack.py assembles it, packs it and puts the routine that
opens it in front; do not edit the .asm by hand: tests/test_bassist.py checks that this script still writes it."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'sharc')]

import numpy as np

import level
import tables as T
import tosharc
from tables import BODY, CENTRES, FD, FS, LEVEL, LOUD, ORDER, VOICE, butter

OUT = os.path.join(HERE, 'bass_block.asm')
NB, NH = 8, 10
K = lambda ms: float(1 - np.exp(-1000.0 / (ms * FD)))
def df2(sos): s = np.atleast_2d(sos); return np.concatenate([[-q[5], -q[4], q[2] / q[0], q[1] / q[0]] for q in s]), float(np.prod(s[:, 0]))
IN, GIN = df2(np.vstack([butter(2, 180.0, FS)] * 2 + [butter(4, 1500, FS)])); LP, GLP = df2(butter(4, 2200, FS))
H55, H30 = (butter(2, f, FD, high=True)[0] for f in (55, 30)); T_ = dict(voice=[], far=[])
def split(v, body):
    q = T.params(v, body).astype(float); s = q[:55].reshape(11, 5); r = q[79:]; return dict(bell=np.r_[s[6], s[7]], bank=r[:64].reshape(4, 8, 2).transpose(0, 2, 1).ravel(), cen=r[64:72], lo=r[72:82], dh=r[82:92], sn=r[92:102], dc=r[102:112], ds=r[112:122], touch=r[122], comp=r[123], fill=r[124], body=r[125], two=r[126], det=r[127], ft=r[129:133], fv=r[133:137])
assert len(T.params("jazz")) == 55 + 24 + 137
for v in ORDER:
    a, m = split(v, 0.0), split(v, 5.0); t = a["ft"].copy(); t[1:] = np.maximum(t[1:], t[:-1] + 1e-3); sn = a["sn"]; assert np.allclose(sn[1:], sn[1] + 0.28 * np.arange(9), atol=1e-6) and a["ft"][0] == a["fv"][0] == 0
    T_["voice"] += [*a["lo"], *a["dh"], a["touch"], a["comp"], a["fill"], VOICE[v]["tone"], sn[1] - 0.28, 0.0, *a["ft"][1:], *(np.diff(a["fv"]) / np.diff(t)), *[q[0] for q in BODY[v]], *[q[1] for q in BODY[v]], *(np.array(LEVEL[v]) + 20 * np.log10(VOICE[v]["body"])), VOICE[v].get("die", 0.0)]
STRIDE = len(T_["voice"]) // 5; far = split("moog", 10.0); base = split("moog", 0.0); f_ = VOICE["moog"]["far"]
T_["far"] = [*(far["lo"] - base["lo"]), *(far["dh"] - base["dh"])]; P0 = base
g = tosharc.Gen()
g.sym.update(ivoice=("R", "i", 5, 1), region=("F", "i", 6, 1), body=("F", "i", 7, 1), tone=("F", "i", 8, 1), level=("F", "i", 9, 1), on=("R", "i", 10, 1))
n = g.inst(11, "R", "init kvoice left age re cb cand cnt note loud hc sel nb hp tick five gi moved closed free same near held wait lost go ju gone fr first")
n = g.inst(n, "F", "kbody ktone kregion vbody two top_ touch:12 bd:3 ce q sl ce2 ev e1 e2 dk dkr ex fl pk ref cur hs f1 f2 r1 n1 n2 u v y hl hpk hy hz j1 j2 s1 s2 o1 o2 cr ci er ei t nw top dbtop lvl gl s55a s55b sq:6 bl:7 die d1 tune pb0:2 pa1:2 pb2:2 pa2:2")
TMP = n; n = g.inst(n, "F", "raw ar u_ au A shut hold lone jump p f m big x_ y_ zr zi c_ o_ gh mute grown lev w_ d_ a_ b_ arg res al xa xb semi_c same_p r_ s_")
n = g.inst(n, "R", "stroke up_ b_i q_ h9 lo_i best_ sung rises vt idx nbh"); TEMPS = set(range(TMP, n)); PERSIST = n
n = g.inst(n, "F", f"y0 oc:12 so:6 lo:{NH} dh:{NH} g:{NH} si:8"); t0 = n; n = g.inst(n, "F", "rin:16 e:8 as_h:8"); TEMPS |= set(range(t0, n))
n = g.inst(n, "F", f"zr0:{NB} zi0:{NB} zr1:{NB} zi1:{NB} br:{NB} bi:{NB} as_:{NB} w:{NB} db:{NB}"); n = g.inst(n, "R", f"pl:{NB}"); n = g.inst(n, "F", "hist:168 lpg"); WORDS = n
SAVE_AT = WORDS                                                      # the caller's registers, after the words the first call clears
NT = g.table(0, "F", "PR0:8 PR1:8 PI0:8 PI1:8 CEN:8 DC:10 DS:10 LPC:8 PAL:2 PC2:2"); VT_AT = 0
nt = g.table(NT, "F", f"FAR:20 VT:{5*STRIDE}")
A_ = g.sym['touch'][2]; g.sym.update({q: ('F', 'i', A_ + i, 1) for i, q in enumerate('comp fill fc sn0'.split(), 1)}, ft0=('F', 'i', A_ + 5, 7))
k = {f"K{str(m).replace('.','_')}": K(m) for m in (120, 0.75, 1, 1.2, 1.5, 2, 3, 4, 5, 8, 10, 12, 15, 16, 25, 60, 80, 250, 1500)}; g.consts.update(k); g.consts.update(GIN=GIN, DB=float(20 * np.log10(2)), PEX=float(np.exp(-1 / 720)), PDK=float(np.exp(-20 / FD)), D250=1 - K(250), W0=float(np.pi * 55 / FD))
def hp(name, c, x, s): return f"xb = {x}\ny_ = {float(c[0])!r} * xb + {s}a\n{s}a = {float(c[1])!r} * xb - {float(c[4])!r} * y_ + {s}b\n{s}b = {float(c[2])!r} * xb - {float(c[5])!r} * y_\n"

STEP = "raw = raw * GIN\n" + hp("", H55, "raw", "s55") + """
raw = y_; ar = abs(raw)
'the stroke'
ce = ce + (ar - ce) * (K2 if ar > ce else K250); arg = ce; level_(); u_ = raw * res; au = abs(u_)
q = q + (au - q) * (K1 if au > q else K25); sl = sl + (q - sl) * (K25 if q > sl else K60)
stroke = 0; ex = ex * PEX
if age > 300: dkr = dkr * PDK
if left < 78 and q > 1.6 * sl and q > 0.01:
    left = 156
    if age > 300: age = 0; stroke = 1; ex = PEX; dkr = 1.0
if left > 0: left = left - 1
if age < 100000000: age = age + 1
if age == 61:
    for k in range(8): br[k] = 0.0; bi[k] = 0.0
bank()
if tick == 0: choose()
tick = tick + 1
if tick == 6: tick = 0
'the level of the chosen band and its louder neighbour, and the input alone until they have filled'
zr = 0.0; zi = 0.0
for k in range(8):
    w[k] = w[k] + ((1.0 if k == sel or k == nb else 0.0) - w[k]) * K5; zr = zr + w[k] * zr1[k]; zi = zi + w[k] * zi1[k]
x_ = 2.0 * sqrt(zr * zr + zi * zi)
ce2 = ce2 + (x_ - ce2) * (K2 if x_ > ce2 else K250); arg = ce2; level_(); A = x_ * res
ev = ev + (au - ev) * (K1 if au > ev else K60); e1 = e1 + (ev - e1) * K1_2; e2 = e2 + (e1 - e2) * K1_2; dk = dk + (dkr - dk) * K1_2
fl = fl + (max(e2 * fill * dk - A, 0.0) - fl) * K1_2; A = A + fl
turn()
f = 55.0 * exp2(t * 0.08333333333)
w_ = f * %.12f; rotate()
xa = cr * a_ - ci * b_; xb = cr * b_ + ci * a_; o_ = 1.5 - 0.5 * (xa * xa + xb * xb); cr = xa * o_; ci = xb * o_
if two > 0.0:
    w_ = f * %.12f; rotate(); xa = er * a_ - ei * b_; xb = er * b_ + ei * a_; o_ = 1.5 - 0.5 * (xa * xa + xb * xb); er = xa * o_; ei = xb * o_
'steady'
if hold > 0.0: fr = 0
elif fr < 100000: fr = fr + 1
c_ = K2 if fr < 300 else K15
u = u + (A - u) * c_; v = v + (u - v) * c_
if hold > 0.0: y = y + (min(v, y) - y) * K2
else:
    gone = gone + 1 if lone > 0.0 else 0
    if gone > 180: x_ = y * D250; y = min(x_, max(v, x_))
    elif v > y: y = y + (v - y) * (K2 if fr < 300 else K16 if v > 1.584893 * y else K1500)
    else: y = v
'how hard, how long ago'
pk = pk + (ar - pk) * (K1 if ar > pk else K80)
if age == 180:
    if ref == 0.0: ref = pk
    else: ref = ref + 0.25 * (pk - ref)
    cur = min(1.0, max(-1.0, (log2(pk + 0.000001) - log2(ref + 0.000001)) * 0.752574989))
hs = hs + (cur - hs) * K10
x_ = flt(age) * 0.000166666667; d_ = 0.0
for k in range(3): d_ = d_ + (min(max(x_, ft0[k]), ft0[k + 1]) - ft0[k]) * ft0[k + 4]
f1 = f1 + (d_ - f1) * K3; f2 = f2 + (f1 - f2) * K3; n1 = n1 + (ex - n1) * K3; n2 = n2 + (n1 - n2) * K3
d1 = d1 + (min(x_ * 0.833333333, 1.0) - d1) * K120
r1 = r1 + (min(1.0, max(0.0, (f * 0.5 - 41.0) * 0.0243902439)) - r1) * K3; r_ = 0.24 + 0.4 * r1
'the hand'
hl = hl + (ar - hl) * (K1 if ar > hl else K12); x_ = log2(hl + 0.00001) * DB; hpk = max(x_, hpk - 0.00666666667)
xa = min(1.0, max(0.0, flt(min(age, 6000)) * 0.00166666667 - 1.0)); xb = hpk - x_ - 8.0 - 30.0 * xa
gh = 1.0
if xb > 0.0: gh = exp2(max(-60.0, -3.0 * xb) * 0.166096405)
hy = hy + (gh - hy) * (K3 if gh < hy else K8); hz = hz + (hy - hz) * K1
if t > top_: shut = 1.0
j1 = j1 + (jump - j1) * K0_75; j2 = j2 + (j1 - j2) * K0_75; s1 = s1 + (shut - s1) * K1_5; s2 = s2 + (s1 - s2) * K1_5; o1 = o1 + (shut - o1) * K2; o2 = o2 + (o1 - o2) * K2
mute = (1.0 - 0.7 * j2) * (1.0 - 0.95 * max(s2, o2))
'two of the ten gains'
idx = gi; onegain(); idx = gi + 1; onegain(); gi = gi + 2
if gi == 10: gi = 0
harm()
gl = gl + ((lvl if on != 0 else 0.0) - gl) * (K5 if lvl == 0.0 else K10)
y_ = y_ * y * hz * mute * vbody * gl * exp2(f2 * 0.166096405)
""" % (np.pi / FD, np.pi / FD * (1 + P0["det"])) + hp("", H30, "y_", "bqh").replace("bqha", "sq[0]").replace("bqhb", "sq[1]") + "".join(f"""
xb = y_; y_ = pb0[{i}] * xb + sq[{2*i+2}]; sq[{2*i+2}] = pa1[{i}] * (xb - y_) + sq[{2*i+3}]; sq[{2*i+3}] = pb2[{i}] * xb - pa2[{i}] * y_""" for i in (0, 1)) + "\n"
SUBS = dict(
 level_="""
'compress: arg = the follower -> res = the gain'
res = exp2(comp * (-3.05889369 - log2(max(arg, 0.00001))))
if arg < 0.004: x_ = arg * 250.0; res = res * x_ * x_
""".replace("x_", "xa"),
 rotate="""
'a_ + i b_ = exp(i w_), a small angle'
x_ = w_ * w_; a_ = 1.0 - x_ * (0.5 - x_ * 0.0416666667); b_ = w_ * (1.0 - x_ * (0.166666667 - x_ * 0.00833333333))
""",
 semis="""
'idx = a band -> semi_c = what it reads, semitones over 55 Hz, held between 70 and 400 Hz'
x_ = br[idx]; w_ = bi[idx]
if w_ <= 0.0: semi_c = 4.1750797
elif w_ >= 0.4452287 * x_: semi_c = 34.3499577
elif w_ < 0.0734361 * x_: semi_c = 4.1750797
else: w_ = w_ / x_; x_ = w_ * w_; semi_c = 12.0 * log2(w_ * (1.0 - x_ * (0.333333333 - x_ * (0.2 - x_ * 0.142857143))) * 17.3623539)
""",
 louder="""
'idx = a band -> nbh = the louder of its neighbours'
xa = -1.0; xb = -1.0
if idx > 0: xa = as_h[idx - 1]
if idx < 7: xb = as_h[idx + 1]
nbh = idx - 1 if xa > xb else idx + 1
""",
 choose="""
'once a millisecond: which band is the note'
m = 0.0; big = -99.0
for k in range(8):
    as_h[k] = as_[k]; db[k] = log2(as_[k] + 0.00001) * DB; big = max(big, db[k]); e[k] = as_[k] * 1.3 if k == cb else as_[k]; m = max(m, e[k])
if first == 1:
    first = 0; h9 = 0
    while h9 < 168:
        for k in range(8): hist[h9 + k] = db[k]
        h9 = h9 + 8
q_ = 0; x_ = 0.6 * m
if m > 0.0:
    while q_ < 7 and e[q_] <= x_: q_ = q_ + 1
while q_ < 7 and e[q_ + 1] > e[q_]: q_ = q_ + 1
up_ = q_; idx = q_; semis(); d_ = semi_c - 7.0
if d_ > 6.0:
    m = 99.0; b_i = 0
    for k in range(8):
        x_ = abs(CEN[k] - d_)
        if x_ < m: m = x_; b_i = k
    if b_i < q_:
        idx = b_i; semis()
        if abs(semi_c - d_) < 0.4 and db[b_i] > db[q_] - 10.0: q_ = b_i
cnt = cnt + 1 if q_ == cand else 0
cand = q_
if cnt >= 5: cb = q_
note = cb; loud = up_ if q_ == cb else cb
if hc < 0: hc = note
if note != hc:
    m = db[note]; h9 = hp; lo_i = 16
    while lo_i > 0:
        h9 = h9 - 8
        if h9 < 0: h9 = 160
        m = min(m, hist[h9 + note]); lo_i = lo_i - 1
    if age < 480 or db[note] - m > 2.0 or db[note] - db[hc] > 6.0: hc = note
sel = loud if hc == note else hc
idx = sel; louder(); nb = nbh
dbtop = max(big, dbtop - 0.02); h9 = hp - 72
if h9 < 0: h9 = h9 + 168
for k in range(8):
    if db[k] - hist[h9 + k] > 9.0 and db[k] > dbtop - 8.0: pl[k] = 150
    else: pl[k] = max(pl[k] - 1, -1)
if five == 0:
    for k in range(8): hist[hp + k] = db[k]
    hp = hp + 8
    if hp == 168: hp = 0
five = five + 1
if five == 5: five = 0
""",
 turn="""
'the note: turn'
idx = hc; semis(); p = semi_c; louder(); idx = nbh; semis(); same_p = abs(p - semi_c); shut = 0.0; hold = 0.0; lone = 0.0; jump = 0.0; lev = db[hc]; grown = lev - hist[hp + hc]
if stroke == 1: re = 0; wait = 0; same = 0; near = 0; moved = 0; closed = 0; free = 0
same = same + 1 if same_p < 0.5 else 0
d_ = abs(p - t)
if moved == 0 and free == 0:
    hold = 1.0
    if re >= 63:
        near = near + 1 if d_ <= 0.6 else 0
        if near == 0: closed = 1
        if near >= 30: free = 1
        if closed == 1: shut = 1.0
if go > 0:
    if go > 18: shut = 1.0
    go = go - 1
    if go == 0:
        t = nw
        if vt != 4: t = flt(fix(p - tune)) + tune
elif moved == 0:
    if re >= 150 and same > (120 if p > 14.5 else 24) or re >= 540:
        moved = 1; wait = 0; held = 0; lost = 0; top = -99.0
        if d_ >= 0.6:
            nw = p; go = 18; ju = 18
            if vt != 4 and closed == 0: go = 72
elif d_ < 0.6:
    if vt == 4:
        if held < 600: t = t + (p - t) * 0.004
        elif same > 0: t = t + (p - t) * 0.0008
    elif held == 600 and same > 0:
        x_ = p - tune; tune = tune + (x_ - flt(fix(x_))) * 0.5
    wait = 0; lost = 0; held = held + 1; top = max(top, lev)
else:
    if wait == 0 or abs(p - nw) > 0.5: nw = p; wait = 0
    wait = wait + 1; lost = lost + 1; nw = nw + (p - nw) * 0.1; sung = 1 if held > 480 else 0; lone = flt(sung); rises = 1 if nw > t else 0; best_ = 0
    if wait > 300:
        if pl[hc] > 0 and (nw < t or lost > 600): best_ = 1
        elif held < 480 or lost < 660:
            if held < 360: best_ = 1
            elif rises == 1:
                if grown > 2.0 and lev > top - 6.0: best_ = 1
            elif (sung == 0 or grown > 2.0) and lev > top - 12.0: best_ = 1
        d_ = nw - t
        if best_ == 1 and min(abs(d_ - 12.0), abs(d_ - 19.0)) > 0.8: held = 0; lost = 0; top = -99.0; ju = 18; wait = 0; go = 66 if vt != 4 else 18
if vt != 4 and moved == 1 and go == 0 and re > 300 and re < 900 and same > 30:
    if abs(p - t) > 0.75: go = 66; ju = 18
if p > 25.5: shut = 1.0
if db[7] > lev - 9.0:
    if bi[7] > 0.0 and bi[7] > br[7] * 0.2566578: shut = 1.0
if ju > 0: jump = 1.0; ju = ju - 1
if re < 100000000: re = re + 1
""",
 onegain="""
x_ = lo[idx] + dh[idx] * r_
if idx > 1: x_ = x_ + (sn0 + 0.28 * flt(idx)) * n2 + touch[0] * hs - die * d1 * flt(idx - 1)
g[idx] = exp2(x_ * 0.166096405)
""",
 knobs="""
'a knob has moved (or the first call): its numbers again'
vt = min(max(kvoice, 0), 4); idx = vt; h9 = 0
while idx > 0: h9 = h9 + STRIDE; idx = idx - 1
two = 0.0; x_ = kbody * 0.2; d_ = 0.0
if vt == 4: d_ = x_ * 0.5; two = d_ * TWO
for k in range(10): lo[k] = VT[h9 + k] + d_ * FAR[k]; dh[k] = VT[h9 + k + 10] + d_ * FAR[k + 10]
for k in range(12): touch[k] = VT[h9 + k + 20]
die = VT[h9 + STRIDE - 1]
fc = fc + d_ * 600.0
if x_ > 1.0: x_ = x_ - 1.0; h9 = h9 + 1
for k in range(3): idx = h9 + (k + k + k); bd[k] = VT[idx + 32] + (VT[idx + 33] - VT[idx + 32]) * x_
vbody = exp2(bd[2] * 0.166096405)
'two peaking filters: 95 Hz and 350 Hz (R. Bristow-Johnson)'
for k in range(2):
    a_ = exp2(bd[k] * 0.0830482024); b_ = PAL[k] / a_; a_ = PAL[k] * a_; d_ = 1.0 / (1.0 + b_); pb0[k] = (1.0 + a_) * d_; pa1[k] = PC2[k] * d_; pb2[k] = (1.0 - a_) * d_; pa2[k] = (1.0 - b_) * d_
top_ = 99.0 if kregion >= 9.99 else 12.5 + 1.3 * kregion
'the tone low-pass, second order'
w_ = fc * exp2((ktone - 5.0) * 0.2) * 0.000130899694; x_ = w_ * w_; b_ = w_ * (1.0 - x_ * (0.166666667 - x_ * (0.00833333333 - x_ * 0.000198412698))); a_ = 1.0 - x_ * (0.5 - x_ * (0.0416666667 - x_ * (0.00138888889 - x_ * 0.0000248015873)))
al = b_ * 0.707106781; d_ = 1.0 / (1.0 + al); oc[8] = (al - 1.0) * d_; oc[9] = 2.0 * a_ * d_; oc[10] = 1.0; oc[11] = 2.0; vbody = vbody * (1.0 - a_) * 0.5 * d_ * GLP; c_ = (1.0 - a_) * d_
'its gain goes in before filters that remember: what they hold is brought to the new one, or Tone turned down bursts (not at the first call: they are empty)'
x_ = lpg; lpg = c_
if x_ > 0.0:
    c_ = c_ / x_; y0 = y0 * c_
    for k in range(6): sq[k] = sq[k] * c_
    for k in range(4): so[k] = so[k] * c_
""")
bk = P0['bank'].reshape(8, 8); assert np.ptp(bk[:4], axis=1).max() < 1e-8 and abs(bk[0, 0] - bk[1, 0]) + abs(bk[2, 0] + bk[3, 0]) < 1e-8; w = 2 * np.pi * np.array([95.0, 350.0]) / FD; PAL, PC2 = np.sin(w) / [1.4, 1.2], -2 * np.cos(w)
g.consts.update(GR=float(bk[0, 0]), GI=float(bk[2, 0]), STRIDE=STRIDE, TWO=f_["two"], GLP=GLP, SLEW=0.2 / 3); INITV = dict(age=1000000, hc=-1, first=1, moved=1, free=1, held=1 << 28, fr=6000)

SUBS["bank"] = f"""
'eight bands, two complex poles each; their level and the turn from sample to sample'
for k in range(8):
    x_ = zr0[k]; y_ = zi0[k]; c_ = PR0[k]; d_ = PI0[k]; a_ = raw * GR + x_ * c_ - y_ * d_; b_ = raw * GI + x_ * d_ + y_ * c_; zr0[k] = a_; zi0[k] = b_
    x_ = zr1[k]; y_ = zi1[k]; zr = a_ * GR + b_ * GI; zi = b_ * GR - a_ * GI; c_ = PR1[k]; d_ = PI1[k]; zr = zr + x_ * c_ - y_ * d_; zi = zi + x_ * d_ + y_ * c_; zr1[k] = zr; zi1[k] = zi
    br[k] = br[k] + (zr * x_ + zi * y_ - br[k]) * K10; bi[k] = bi[k] + (zi * x_ - zr * y_ - bi[k]) * K10
    arg = sqrt(zr * zr + zi * zi); as_[k] = as_[k] + (arg + arg - as_[k]) * K4
"""
SUBS["harm"] = """
'ten harmonics of the phase cr + i ci; a second oscillator er + i ei beside them for the Moog, but for the first harmonic'
y_ = 0.0 - two * er * g[0]; a_ = cr; b_ = ci; c_ = er; d_ = ei
for k in range(10):
    p = DC[k]; s_ = DS[k]; y_ = y_ + (a_ * p - b_ * s_ + two * (c_ * p - d_ * s_)) * g[k]
    x_ = a_ * cr - b_ * ci; b_ = a_ * ci + b_ * cr; a_ = x_; x_ = c_ * er - d_ * ei; d_ = c_ * ei + d_ * er; c_ = x_
"""
BEGIN = "if init == 0:\n" + "".join(f"    {n} = {v}\n" for n, v in INITV.items()) + """    t = nw = 10.0; top = dbtop = hpk = -99.0; hy = 1.0; cr = 1.0; er = 1.0; kvoice = ivoice; ktone = tone; kbody = body
    for k in range(8): oc[k] = LPC[k]
    if ktone - ktone != 0.0: ktone = 5.0
    if kbody - kbody != 0.0: kbody = 5.0
    ktone = min(max(ktone, 0.0), 10.0); kbody = min(max(kbody, 0.0), 10.0)
'the float knobs, held to their ranges; a NaN or an infinity, which min and max would hand on, is the default'
a_ = level
if a_ - a_ != 0.0: a_ = 0.0
lvl = exp2(min(max(a_, -60.0), 12.0) * 0.166096405)
x_ = tone
if x_ - x_ != 0.0: x_ = 5.0
y_ = body
if y_ - y_ != 0.0: y_ = 5.0
d_ = region
if d_ - d_ != 0.0: d_ = 10.0
d_ = min(max(d_, 0.0), 10.0)
'Tone and Body go to where they are set at 0.2 a millisecond; another voice comes in when this one has faded out: thrown at once, all three click'
x_ = min(max(min(max(x_, 0.0), 10.0), ktone - SLEW), ktone + SLEW); y_ = min(max(min(max(y_, 0.0), 10.0), kbody - SLEW), kbody + SLEW)
if kvoice != ivoice:
    if gl > 0.004 * lvl: lvl = 0.0
    else: kvoice = ivoice; init = 0
if init == 0 or x_ != ktone or y_ != kbody or kregion != d_: init = 1; ktone = x_; kbody = y_; kregion = d_; knobs()
"""
c_ = np.linspace(0, 1, 400); lg = np.polyfit(c_, (np.log2(1 + c_) / np.where(c_ == 0, 1, c_) + (c_ == 0) / np.log(2)), 6)[::-1]; e_ = np.linspace(-.5, .5, 400); ep = np.polyfit(e_, 2 ** e_, 5)[::-1]
P = lambda v: g.pool.at(tosharc.bits(v))
def math():
    return f"""LOG2:                                   // F0 > 0 -> its log2. These four change R0-R3 only
    R1 = LOGB F0;
    R3 = -R1;
    F0 = SCALB F0 BY R3, R2 = {P(1.0)};
    F2 = F0 - F2;
    F3 = FLOAT R1;
    I11 = BS_POLY;
    CALL horner;
    F0 = F0 * F2;
    F0 = F0 + F3;
    RTS;
horner:                                 // I11: seven coefficients, the highest first; F2 the argument
    R0 = PM(I11, M12);
    LCNTR = 6, DO ho_e UNTIL LCE;
        F0 = F0 * F2, R1 = PM(I11, M12);
        NOP;
ho_e:   F0 = F0 + F1;
    RTS;
EXP2:                                   // 2 ^ F0
    R3 = FIX F0;
    F2 = FLOAT R3;
    F2 = F0 - F2;
    I11 = BS_POLY + 7;
    CALL horner;
    F0 = SCALB F0 BY R3;
    RTS;
DIV:                                    // F0 / F1
    F2 = RECIPS F1;
    F0 = F0 * F2, R3 = {P(2.0)};
    F1 = F1 * F2;
    LCNTR = 3, DO dv_e UNTIL LCE;
        F2 = F3 - F1;
        F0 = F0 * F2;
dv_e:   F1 = F1 * F2;
    RTS;
SQRT:                                   // F0 >= 0; the seed from the exponent's bits: RSQRTS has not been measured on the unit
    R1 = {P(1e-24)};
    F0 = MAX(F0, F1);
    R1 = LSHIFT R0 BY -1;
    R2 = {P(0x5f3759df)};
    R1 = R2 - R1;
    LCNTR = 3, DO sr_e UNTIL LCE;
        F2 = F1 * F1;
        F2 = F2 * F0, R3 = {P(3.0)};
        F2 = F3 - F2;
        F1 = F1 * F2, R3 = {P(0.5)};
sr_e:   F1 = F1 * F3;
    F0 = F0 * F1;
    RTS;
"""
SAVE = [f"I{i}" for i in range(1, 13)] + [f"L{i}" for i in range(1, 13)] + ["M4", "M12"]
def words(a): return "".join("    .word " + ", ".join(f"{q:#x}" for q in a[i:i + 8]) + "\n" for i in range(0, len(a), 8))
fw = lambda a: words([tosharc.bits(float(q)) for q in a])
def generate(alone=True):
    """alone: with the caller's registers all saved here; False: R0-R15, I4-I7, L4-L7 and MODE1 are the opener's to save (pack.py), and I1, I2 are read where it calls"""
    save = [r for r in SAVE if alone or r not in [f"{q}{i}" for q in 'IL' for i in range(4, 8)]]; k0 = 1 + len(save); rs = range(16 if alone else 0)
    at = lambda n: g.sym[n][2]; fns = {**SUBS, "step": STEP, "begin": BEGIN}; g.pool.v = []; g.n = 0; P(0.125); m = math()
    code = g.program(fns, TEMPS, {"step": {at("y_")}, "begin": set()}); fn = lambda n: f"{n}:\n" + re.sub(r"JUMP (_b\d+);", r"JUMP (PC, \1);", "\n".join(code[n])) + "\n    RTS;\n"
    ptr = "".join(f"    {r} = I0;\n    MODIFY({r}, {b});\n" for r, b in tosharc.BASES[1:])
    out = lambda i: f"""    R0 = DM({at('rin') + 8 * i}, I0);
    DM({at('raw')}, I0) = R0;
    CALL step;
    R9 = DM({at('y_')}, I0);
    R13 = DM({at('y0')}, I0);
    DM({at('y0')}, I0) = R9;
    F9 = F9 - F13, R4 = {P(0.125)};
    F14 = F9 * F4;
    R10 = I0;
    R11 = {at('so')};
    R10 = R10 + R11;
    I10 = I0;
    MODIFY(I10, {at('oc')});
    R11 = 3;
    LCNTR = 8, DO bs_o{i} UNTIL LCE;
        F8 = PASS F13;
        CALL cascade;
        F13 = F13 + F14;
        NOP;
bs_o{i}:  DM(I7, M4) = R8;
"""
    main = f"""CUSTOM_AMP_ENTRY:
""" + ("    DM(BS_SAVE) = MODE1;\n" if alone else "") + "".join(f"    DM(BS_SAVE + {i+1}) = {r};\n" for i, r in enumerate(save)) + "".join(f"    DM(BS_SAVE + {i+k0}) = R{i};\n" for i in rs) + f"""    BIT CLR MODE1 0xE0A000;            // no SIMD, broadcast, truncation or integer saturation
    BIT SET MODE1 0x1010000;
    NOP;
    R0 = 0;
""" + "".join(f"    L{i} = R0;\n" for i in range(1, 13)) + f"""    M4 = 1;
    M12 = 1;
    I8 = BS_POOL + 32;
    I9 = BS_POOL + 96;
    R1 = DM({at('init')}, I0);
    R1 = PASS R1;
    IF NE JUMP bs_go;                    // the first call: every word of ours to 0, then what does not start there
    I4 = I0;
    MODIFY(I4, 11);
    LCNTR = {WORDS - 11}, DO su_z UNTIL LCE;
su_z:   DM(I4, M4) = R0;
bs_go:
{ptr}    CALL begin;
    I6 = DM(BS_SAVE + 1);               // the input's low side, sample by sample; the first of each eight goes on
    I7 = I0;
    MODIFY(I7, {at('rin')});
    R10 = I0;
    R11 = {at('si')};
    R10 = R10 + R11;
    I10 = BS_IN;
    R11 = 4;
    LCNTR = 16, DO bs_i UNTIL LCE;
        R8 = DM(I6, M4);
        CALL cascade;
        NOP;
        NOP;
bs_i:   DM(I7, M4) = R8;
    I7 = DM(BS_SAVE + 2);
    R8 = BCLR R8 BY 31;                  // a sample that is no number, infinite or beyond all sense stays in the filters for good: silence, and
    R4 = {tosharc.bits(LOUD / GIN):#x};                    // the next call starts afresh. As bits, a NaN is the largest of all
    COMP(R8, R4);
    IF LT JUMP bs_ok;
    R0 = 0;
    DM({at('init')}, I0) = R0;
    LCNTR = 16, DO bs_z UNTIL LCE;
bs_z:   DM(I7, M4) = R0;
    JUMP bs_x;
bs_ok:
{out(0)}{out(1)}bs_x:
""" + "".join(f"    R{i} = DM(BS_SAVE + {i+k0});\n" for i in rs) + "".join(f"    {r} = DM(BS_SAVE + {i+1});\n" for i, r in enumerate(save)) + ("    MODE1 = DM(BS_SAVE);\n    NOP;\n    RTS (LR);\n" if alone else "    RTS;\n") + """cascade:                                // F8 through R11 sections: state at R10, coefficients at I10
    I4 = R10;
    I5 = R10;
    R4 = I10;
    I12 = R4;
    R12 = R12 - R12, F2 = DM(I4, M4), F4 = PM(I12, M12);
    LCNTR = R11, DO bs_p UNTIL LCE;
        F12 = F2 * F4, F8 = F8 + F12, F3 = DM(I4, M4), F4 = PM(I12, M12);
        F12 = F3 * F4, F8 = F8 + F12, DM(I5, M4) = F3, F4 = PM(I12, M12);
        F8 = F8 + F12;                  // a store takes the value from before its own instruction
        F12 = F2 * F4, DM(I5, M4) = F8, F4 = PM(I12, M12);
bs_p:   F12 = F3 * F4, F8 = F8 + F12, F2 = DM(I4, M4), F4 = PM(I12, M12);
    F8 = F8 + F12;
    RTS;
"""
    return f"""// bass_block.asm - the Bassist block's kernel: guitar in, one bass voice an octave down, out. Made by tools/suboct/block/kernel.py from
// the steps of the study's follow.c; do not edit by hand.
//
// Called once per 16 samples with I0 the instance ({WORDS} words), I1 the input, I2 the output. Knobs (the generic store puts
// pid p in DM(p, I0)): DM(5) Voice 0..4, DM(6) Range, DM(7) Body, DM(8) Tone 0..10, DM(9) Level (dB), DM(10) On (the block's
// on/off). {"Every register is saved here." if alone else "The caller saves R0-R15, I4-I7, L4-L7 and MODE1 (tools/suboct/block/pack.py)."}
.section dm BS_DM_BASE
BS_CON:
{fw(np.r_[P0['bank'][32:], P0['cen'], P0['dc'], P0['ds'], LP, PAL, PC2, T_['far'], T_['voice']])}BS_IN:
{fw(IN)}BS_POLY:
{fw(np.r_[lg[::-1], 0.0, ep[::-1]])}BS_POOL:
{words(g.pool.v)}BS_SAVE: .space {k0 + len(rs)}
.section pm BS_PM_BASE
{main}{"".join(fn(n) for n in code)}{m}"""
def build(alone=False, stage=True):
    """The text of bass_block.asm, or without the stage of bass_plain.asm (no level stage: the block fades as the player plays softer, a
    build without HX_BASSIST_LEVEL); alone: with the caller's registers all saved in it and no level stage (the study's use)."""
    text = generate(alone)
    return text if alone else shrink(level.splice(text, WORDS)[0] if stage else text)


def shrink(t):
    """What the compiler writes twice, once: each a routine. The same results as the text written out."""
    def sub(old, new):
        nonlocal t
        assert t.count(old) == 1, (old, t.count(old))
        t = t.replace(old, new)
    # the two halves of a call differ in the input sample they take
    a, m, b = t.index('    R0 = DM(236, I0);\n    DM(131, I0) = R0;'), t.index('    R0 = DM(244, I0);'), t.index('bs_x:\n')
    first, second = (t[t.index('    DM(131, I0) = R0;\n    CALL step;', i):j] for i, j in ((a, m), (m, b)))
    assert first.replace('bs_o0', 'bs_o1') == second
    t = t[:a] + '    R0 = DM(236, I0);\n    CALL out8;\n    R0 = DM(244, I0);\n    CALL out8;\n' + t[b:]
    sub('cascade:                                // F8', 'out8:                                   // R0 the input at 6 kHz: a step, then its eight samples out at I7\n'
        + first.replace('bs_o0', 'bs_o') + '    RTS;\ncascade:                                // F8')
    # the two oscillators are turned and held at size 1 the same way
    # (its lines are read from the text: the numbers in the constants' places are the compiler's)
    found = re.findall(r'    F5 = F5 \* F7, R8 = DM\(29, I2\);\n((?:    .*;\n){9})', t)
    assert len(found) == 2 and found[0] == found[1] and found[0].endswith('    F5 = F5 - F7;\n'), found
    body = found[0]
    def turned(old_a, old_b, mid, end, new):
        nonlocal t
        head = f'    R4 = DM({old_a});\n    R5 = DM(28, I2);\n    F6 = F4 * F5, R7 = DM({old_b});\n    F5 = F5 * F7, R8 = DM(29, I2);\n'
        assert t.count(head) == 1
        a = t.index(head)
        assert t[a:].startswith(head + body + mid + end)
        t = t[:a] + f'    R4 = DM({old_a});\n    R7 = DM({old_b});\n    CALL spin;\n' + new + t[a + len(head + body + mid + end):]
    turned('31, I1', '-32, I2', '    F4 = F4 * F5;\n', '    F6 = F6 * F5, DM(-32, I2) = R4;\n    R4 = DM(-19, I1);\n    F4 = PASS F4, DM(31, I1) = R6;\n',
           '    DM(-32, I2) = R4;\n    R4 = DM(-19, I1);\n    F4 = PASS F4, DM(31, I1) = R6;\n')
    turned('-31, I2', '-30, I2', '    F6 = F6 * F5;\n', '    F4 = F4 * F5, DM(-31, I2) = R6;\n    DM(-30, I2) = R4;\n', '    DM(-31, I2) = R6;\n    DM(-30, I2) = R4;\n')
    sub('begin:\n    R4 = DM(11, I0);', 'spin:                                   // the oscillator (R4, R7) turned by (DM(28), DM(29)) and held at size 1: -> (R4, R6)\n'
        '    R5 = DM(28, I2);\n    F6 = F4 * F5, R8 = DM(29, I2);\n    F5 = F5 * F7;\n' + body + '    F4 = F4 * F5;\n    F6 = F6 * F5;\n    RTS;\nbegin:\n    R4 = DM(11, I0);')
    # the eight levels into the history, at a slot
    loop = lambda end, off: (f'    I4 = I0;\n    MODIFY(I4, 364);\n    I5 = 0;\n    LCNTR = 8, DO {end} UNTIL LCE;\n    R5 = DM({off});\n    R6 = I5;\n'
                             f'    R6 = R5 + R6, R7 = I0;\n    R6 = R6 + R7, R4 = DM(-32, I4);\n    I6 = R6;\n    DM(348, I6) = R4;\n    MODIFY(I4, M4);\n{end}:  MODIFY(I5, M4);\n')
    for off in ('-21, I3', '24, I0'):
        ends = re.findall(r'DO (_b\d+) UNTIL LCE;\n    R5 = DM\(' + off + r'\);\n    R6 = I5;\n    R6 = R5 \+ R6, R7 = I0;\n', t)
        assert len(ends) == 1, (off, ends)
        sub(loop(ends[0], off), f'    R5 = DM({off});\n    CALL copy8;\n')
    sub('turn:\n// the note', 'copy8:                                  // the eight levels into the history at slot R5\n'
        + loop('cp_e', '0, I0').replace('    R5 = DM(0, I0);\n', '') + '    RTS;\nturn:\n// the note')
    return t


def main():
    texts = {OUT: build(), OUT.replace('bass_block', 'bass_plain'): build(stage=False)}     # before a file is opened: a failure leaves both as they were
    for path, text in texts.items():
        open(path, 'w').write(text)
        print(f'[+] Wrote {os.path.relpath(path)}')


if __name__ == '__main__':
    main()
