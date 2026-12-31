"""Two basses on the tracked divider: "precision" and "acoustic".   python -I voices.py check|tour <out dir>|score:<key>

The divider's wave has a strong 3rd harmonic and hardly a 2nd (nearly a square: the owner heard it tear). Real basses are the other
way round. So after the attack the note is built from the chosen band's own phase, halved, with the harmonics a bass has:
levels measured on the Iowa double bass (pizzicato) and on a P-style electric riff (see SOURCES.md). The attack is still the
plain divider, darkened to match."""
import os, sys, subprocess, tempfile, warnings
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import butter, lfilter, sosfilt
import chain as C, track as T
FS, FD = C.FS, C.FD
# dB of harmonics 1.. for a bass note of 41 Hz and of 82 Hz; straight line between. die: dB per harmonic above the second that the highs lose, along
# a 1.2 s ramp from the stroke (block/follow.c only).
# Fitted on 2026-12-30 to single notes of real instruments (CHAIN.md, "Five voices"; the tables before: tag bassist-voices-before). Precision: an old
# Fender P-Bass, fingers and pick (tim.kahn, CC BY 4.0; one bass, old strings). Jazz: Karoryfer Growlybass. Acoustic: Karoryfer Meatbass and the Iowa double bass. "hofner" is not measured
# on a Hofner (no open recording found): it is calculated from the 500/1's geometry, with flatwound losses fitted on Swagbass (CHAIN.md). Moog: only the far end of its Body knob moved, a little.
VOICE = {
    "precision": dict(lo=[-1.4, 0.3, -6.9, -7.3, -24.9, -21.2, -11.7, -14.4, -28.0, -39.7], hi=[1.3, -1.8, -1.7, -22.7, -27.1, -37.5, -46.6, -52.2, -50.1, -50.0],
                  comp=0.6, bright=4.00, clear=2.0, touch=2.9, fill=0.9, die=2.41, body=0.931, fall=[(0.0, 0.0), (0.2, -0.44), (0.55, -0.01), (1.15, 2.25)], tone=2200.0),
    "acoustic": dict(lo=[-1.0, -0.9, -6.1, -12.9, -31.0, -37.0, -28.7, -42.2, -41.9, -55.8], hi=[1.4, -26.9, -35.1, -42.9, -41.8, -46.0, -58.7, -57.0, -61.9, -61.8],
                  comp=0.45, bright=5.00, clear=2.0, touch=1.5, fill=0.9, body=2.961, fall=[(0.0, 0.0), (0.2, -3.5), (0.55, -5.0), (1.15, -5.0)], tone=1300.0),
    "jazz": dict(lo=[-2.0, -4.5, -7.6, 3.5, 0.8, -9.0, -14.1, -18.3, -20.0, -18.0], hi=[0.0, 6.0, 4.9, -9.0, -22.7, -17.0, -22.0, -20.5, -23.0, -31.0],
                  comp=0.6, bright=5.00, clear=2.0, touch=4.0, fill=0.9, die=1.0, body=0.994, fall=[(0.0, 0.0), (0.2, -3.0), (0.55, -3.5), (1.15, -2.0)], tone=2300.0),
    "hofner": dict(lo=[-1.0, -1.7, -9.0, -20.8, -16.5, -17.0, -20.0, -26.0, -32.0, -29.0], hi=[-0.5, -3.5, -14.5, -19.4, -23.6, -30.4, -39.5, -38.5, -44.5, -52.5],
                  comp=0.5, bright=3.0, clear=2.0, touch=3.0, fill=0.9, body=2.002, fall=[(0.0, 0.0), (0.1, -1.0), (0.25, -3.0), (0.6, -5.0)], tone=1500.0),
    # no string: a saw through a soft low-pass over a strong fundamental. Held level (more compression), hardly brighter at the stroke, so that it opens without a wah
    "moog": dict(lo=[1, -4, -5, -9, -14, -19, -25, -31, -37, -43], hi=[1, -6, -9, -15, -22, -29, -36, -43, -50, -56],
                  comp=0.85, bright=1.0, clear=2.0, touch=1.0, fill=0.9, body=0.629, fall=[(0.0, 0.0), (0.6, 1.0), (2.0, 3.0)], tone=1800.0,
                  # where its Body knob goes: the filter opens, a resonance stands on the 3rd and 4th harmonic, and a second oscillator, `cents` sharp, joins from the 2nd harmonic up
                  far=dict(lo=[1, -1, -1, -2, -8, -14, -18, -22, -27, -30], hi=[1, -2, -3, -7, -15, -22, -28, -33, -39, -43], tone=2400.0, two=0.45, cents=9.0))}

# a fixed tone stage at the very end, as on a record: nothing below 30 Hz, body at 95 Hz, less box at 350 Hz (dB). It never moves, so it cannot sound like a wah
# The Body knob, 0 .. 10: (body, box) at 0, at 5 (the sound the owner approved) and at 10; straight lines between
BODY = {"precision": ((0.0, 0.0), (3.0, -4.0), (5.0, -6.5)), "jazz": ((0.0, 0.0), (4.0, -5.5), (6.0, -8.0)),
        "hofner": ((-3.0, 3.0), (0.0, 0.0), (2.5, -3.5)), "acoustic": ((-3.0, 3.0), (0.0, 0.0), (2.5, -3.5)), "moog": ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0))}
LEVEL = {"precision": (0.92, 0.0, -0.9), "jazz": (-0.3, 0.0, -0.44), "hofner": (0.83, 0.0, -0.68), "acoustic": (1.89, 0.0, -1.48), "moog": (-0.16, -2.0, -4.44)}      # dB, so that the knob changes the body and not the loudness (body_eval.py)

def bell(f, db, q):
    """Audio EQ Cookbook (R. Bristow-Johnson), the peaking filter as one section."""
    A = 10 ** (db / 40); w = 2 * np.pi * f / FS; c, al = np.cos(w), np.sin(w) / (2 * q)
    return np.array([1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A]) / (1 + al / A)

def fuller(y, voice, body=5.0):
    low, mid = (np.interp(body, (0.0, 5.0, 10.0), q) for q in zip(*BODY[voice])); y = y * 10 ** (np.interp(body, (0.0, 5.0, 10.0), LEVEL.get(voice, (0.0, 0.0, 0.0))) / 20)
    return sosfilt(np.vstack([butter(2, 30.0, "high", fs=FS, output="sos"), bell(95.0, low, 0.7), bell(350.0, mid, 0.6)]), y)

def one(x, z, a, sel):
    """The chosen band and the louder of its neighbours, complex."""
    n = z.shape[1]; s = np.repeat(sel, T.HOP)[:n]; t = np.arange(n); w = np.zeros(z.shape); w[s, t] = 1.0
    A = np.repeat(a, T.HOP, axis=1)[:, :n]; g = lambda j: np.where((j >= 0) & (j < len(z)), A[np.clip(j, 0, len(z) - 1), t], -1.0)
    w[np.where(g(s - 1) > g(s + 1), s - 1, s + 1), t] = 1.0
    p = np.exp(-1 / (0.005 * FD)); return np.sum(lfilter([1 - p], [1, -p], w, axis=1) * z, axis=0)

def pitches(z, ages, slow=10.0, start=10.0, lo=70.0, hi=235.0):
    """What every band reads, in semitones over 55 Hz: the turn of its signal from sample to sample, weighted by its strength, begun afresh `start` ms into a stroke."""
    n = z.shape[1]; pr = np.array([prod(q) for q in z]); cuts = np.unique(np.r_[0, np.minimum(np.nonzero(np.diff(ages) < 0)[0] + 1 + int(start * FD / 1000), n), n])
    B = np.concatenate([smooth(pr[:, p:q], slow) for p, q in zip(cuts[:-1], cuts[1:])], axis=1); return 12 * np.log2(np.clip(np.angle(B) * FD / (2 * np.pi), lo, hi) / 55.0)

def root(a, L, thr=0.6, keep=1.3, wait=5, fifth=10.0, tol=0.4):
    """The band of the note, and the band its loudness is taken from. As T.choose: the lowest strong one. But a power chord's fifth is often louder
    than its root, and a bassist plays the root: where a band seven semitones lower reads just that and lies within `fifth` dB, it is the note."""
    k, n = a.shape; C_ = 12 * np.log2(T.CENTRES / 55.0); dB = 20 * np.log10(a + 1e-5); P = L[:, ::T.HOP]; note, loud = np.zeros(n, int), np.zeros(n, int); cur = cand = cnt = 0
    for i in range(n):
        s = a[:, i].copy(); s[cur] *= keep; q = int(np.argmax(s > thr * s.max()))
        while q + 1 < k and s[q + 1] > s[q]: q += 1
        w = P[q, i] - 7.0; b = int(np.argmin(np.abs(C_ - w))); up = q
        if w > 6.0 and b < q and abs(P[b, i] - w) < tol and dB[b, i] > dB[q, i] - fifth: q = b
        cnt = cnt + 1 if q == cand else 0; cand = q
        if cnt >= wait: cur = q
        note[i] = cur; loud[i] = up if q == cur else cur
    return note, loud

def plucks(a, span=45, rise=9.0, under=8.0, stay=150):
    """Per band and millisecond: was this string just played? Its band has grown by `rise` dB within `span` ms to within `under` dB of the loudest lately. The stroke
    finder listens to the whole and misses a string played into a ringing chord (180 of 472 bass notes); this finds three in four of those, and one in sixteen of its finds is false."""
    dB = 20 * np.log10(a + 1e-5); g = np.zeros(a.shape); g[:, span:] = dB[:, span:] - dB[:, :-span]; top = np.empty(a.shape[1]); t = -99.0
    for i, m in enumerate(dB.max(0)): t = max(m, t - 0.02); top[i] = t
    hit = (g > rise) & (dB > top - under); out = np.zeros(a.shape, bool); left = np.zeros(len(a), int)
    for i in range(a.shape[1]): left = np.where(hit[:, i], stay, left - 1); out[:, i] = left > 0
    return out

def turn(z, a, sb, L, ages, stay=25.0, last=4.0, late=50.0, cap=90.0, agree=0.5, up=2.0, firm=60.0, mute=3.0, step=0.6, damp=10.5, sure=5.0, high=14.5, proof=20.0, sung=80.0, gain=2.0, under=12.0, over=6.0, ended=110.0, soon=50.0, done=100.0):
    """The note's phase from its measured pitch alone. Following the guitar's own phase meant catching up after every slip, at up to
    twice the speed for some ms, and that chirp of the harmonics was the click. The pitch is the turn of the signal from sample to sample,
    weighted by its strength (an instant of cancelling says nothing). Every band keeps its own and starts it afresh `start` ms into a stroke.
    For `stay` ms after a stroke the bass stays on its note. Then it moves once: when the chosen band and the louder of its neighbours have read the
    same pitch (within `agree` semitones) for `last` ms, or `cap` ms after the stroke at the latest. Two bands on one string agree; a transient
    does not. Without that question 190 of 202 double changes went to a wrong note first. Later a new pitch must be steady for `late` ms,
    and its band must have grown over the last 100 ms (`up` dB, for a higher note only: going down is mostly a wrong high note put right): a string that merely rings on is no new note.
    An octave or a twelfth up without a stroke is never taken: it is the note's own harmonic outliving it.
    A stroke that brings another note must not be heard on the old one: its force is held back until the reading has agreed with the old note for `sure` ms
    (the same note again) or the new one is known, and a reading that differs damps the old string meanwhile. A high guess (over `high` semitones) needs `proof` ms:
    it is often the string that sounded first, with the bass note still to come.
    A note held for `sung` ms is left only for a string that was played: grown by `gain` dB, and within `under` dB of this note's own best. Otherwise the bass
    keeps its note and dies with it (`lone`), and `ended` ms later nothing but a stroke brings it back: it used to look for another string at the end, and that sounded like doubt.
    A string just played into the ringing chord (`plucks`) may take over after `soon` ms if it is a lower one, or if the bass's own note has been over for `done` ms.
    A note that never held for `firm` ms was a wrong guess (a thump, a string that hums) and may be left at once;
    then the bass is muted for `mute` ms and jumps to it, as a finger on a fret does. It used to slide for some 45 ms: that was the wah,
    and it took the certainty out of the note."""
    n = z.shape[1]; k = np.arange(n); W = np.repeat(a, T.HOP, axis=1)[:, :n]; g = lambda j: np.where((j >= 0) & (j < len(z)), W[np.clip(j, 0, len(z) - 1), k], -1.0)
    same = np.abs(L[sb, k] - L[np.where(g(sb - 1) > g(sb + 1), sb - 1, sb + 1), k]) < agree; moved = True; cnt = near = 0; held = n; closed = False; free = True
    dB = 20 * np.log10(a + 1e-5); grown = np.repeat(dB - np.c_[np.repeat(dB[:, :1], 100, axis=1), dB[:, :-100]], T.HOP, axis=1)[:, :n]
    new_string = np.repeat(plucks(a), T.HOP, axis=1)[sb, np.minimum(k, a.shape[1] * T.HOP - 1)]                  # the chosen band was just played
    lev = dB; top = -99.0; lost = 0
    t = new = 12 * np.log2(100.0 / 55.0); a0 = wait = go = 0; f = np.empty(n); jump = np.zeros(n); shut = np.zeros(n); hold = np.zeros(n); lone = np.zeros(n); D = int(mute * FD / 1000)
    for i in range(n):
        if i and ages[i] < ages[i - 1]: a0 = i; wait = cnt = near = 0; moved = closed = free = False
        p = L[sb[i], i]; cnt = cnt + 1 if same[i] else 0; age = (i - a0) * 1000 / FD
        if not moved and not free:                                  # whose stroke is it? its force waits for the answer (`hold`), and another note damps the old string (`shut`)
            hold[i] = 1.0
            if age >= damp:
                near = near + 1 if abs(p - t) <= step else 0; closed = closed or near == 0; free = near >= sure * FD / 1000
                if closed: shut[i] = 1.0
        if go:                                                      # the string is damped: change note at the quietest point
            go -= 1
            if go == 0: t = new
        elif not moved:
            if age >= stay and cnt > (proof if p > high else last) * FD / 1000 or age >= cap:
                moved = True; wait = held = lost = 0; top = -99.0
                if abs(p - t) >= step: new = p; go = D; jump[i:i + D] = 1.0
        else:
            if abs(p - t) < step: t += (p - t) * (0.004 if held < 0.1 * FD else 0.0008 if same[i] else 0.0); wait = lost = 0; held += 1; top = max(top, lev[sb[i], min(i // T.HOP, a.shape[1] - 1)])   # on the note at first, then hardly moved by the next strokes
            else:
                if wait == 0 or abs(p - new) > 0.5: new = p; wait = 0
                wait += 1; lost += 1; new += (p - new) * 0.1; lone[i] = float(held > sung * FD / 1000)       # the note's own string is gone: it may only die away
                if (new_string[i] and wait > soon * FD / 1000 and (new < t or lost > done * FD / 1000) or wait > late * FD / 1000 and (held < sung * FD / 1000 or lost < ended * FD / 1000) and (held < firm * FD / 1000 or grown[sb[i], i] > (up if new > t else gain if held > sung * FD / 1000 else -99.0) and lev[sb[i], min(i // T.HOP, a.shape[1] - 1)] > top - (over if new > t else under))) and min(abs(new - t - 12), abs(new - t - 19)) > 0.8: held = lost = 0; top = -99.0; go = D; jump[i:i + D] = 1.0; wait = 0
        f[i] = 55.0 * 2 ** (t / 12)
    return np.cumsum(2 * np.pi * f / FD), f, jump, shut, hold, lone

def steady(A, ages, hold, lone, fall=30.0, rise=1500.0, near=4.0, die=250.0):
    """The level of one string, from bands that hold two. Two strings make it tremble at the difference of their pitches (41 Hz for E and B), and on the
    bass's harmonics that is a slow sweep of the brightness: a wah on every long chord. After the first 60 ms of a stroke the level is averaged (two poles),
    and it hardly climbs back: a plucked string only falls. A climb of more than `near` dB is a new note, and is followed at once."""
    a_, b_, c_ = 1 - pole(fall / 2), 1 - pole(rise), 1 - pole(BACK); up = 10 ** (near / 20); u = v = y = 0.0; out = np.empty(len(A)); q = 1 - pole(2.0); free = FD; dying = pole(die); gone = 0
    for i, e in enumerate(A):
        wait = hold[i] > 0; free = 0 if wait else free + 1; new = free < 0.05 * FD; k = q if new or wait else a_
        u += k * (e - u); v += k * (u - v)
        if wait: y += (min(v, y) - y) * q; out[i] = y; continue     # the stroke's force waits until it is known whose it is: it must not go to the old note
        gone = gone + 1 if lone[i] else 0
        if gone > 0.03 * FD: y = min(y * dying, max(v, y * dying)); out[i] = y; continue
        y += (v - y) * ((q if new else c_ if v > up * y else b_) if v > y else 1.0); out[i] = y
    return out

def hand(raw, ages, free=8.0, slope=3.0, fall=40.0, rel=12.0, late=30.0, early=100.0, shut=3.0, back=8.0):
    """A string damped by the hand dies some ten times faster than one left to ring, and the bands that feed the level ring on after it: a thump on every damped
    stroke. The input's own quick envelope is held against a peak that falls `fall` dB per second; more than `free` dB below it the bass goes down `slope` dB per dB.
    `early` ms after the stroke it takes `late` dB more: two strings beating in a held chord dip as well, and that must not shake the bass. It opens slower than it shuts."""
    L = 20 * np.log10(C.follow(np.abs(raw), 1.0, rel) + 1e-5); p = -99.0; k = fall / FD; g = np.empty(len(L))
    for i, l in enumerate(L): p = max(l, p - k); g[i] = -slope * max(0.0, p - l - free - late * min(1.0, max(0.0, ages[i] * 1000 / early - 1.0)))
    g = 10 ** (np.maximum(g, -60.0) / 20); y = 1.0; a, b = 1 - pole(shut), 1 - pole(back)
    for i, v in enumerate(g): y += (v - y) * (a if v < y else b); g[i] = y
    return smooth(g, 1.0)

BACK = 16.0                                                                    # ms: how fast the level follows a string played without a stroke being heard
SHUT, OPEN = 1.5, 2.0                                                          # ms, twice each: damping the old string, letting the new one in
DISPERSE = np.array([0.0, 0.9, 2.3, 4.4, 1.1, 5.0, 3.2, 1.9, 5.7, 0.4])         # radians: the harmonics no longer peak all at once
pole = lambda ms: np.exp(-1000.0 / (ms * FD))
prod = lambda z: np.r_[0.0, z[1:] * np.conj(z[:-1])]
def smooth(y, ms, times=1):
    p = pole(ms)
    for _ in range(times): y = lfilter([1 - p], [1, -p], y)
    return y

def hold_note(sel, a, ages, rise=2.0, drop=6.0, free=80.0, back=80.0):
    """The bass stays on its string until another one is played: free to choose for `free` ms after a stroke; later the new band must have
    risen by `rise` dB within `back` ms (it was plucked), or the present one must lie `drop` dB below it (it died).
    A string of the chord that merely rings on used to pull the bass to it and back in the middle of a note: a wah."""
    L = 20 * np.log10(a + 1e-5); out = sel.copy(); c = sel[0]; w = max(1, int(back * FD / 1000 / T.HOP)); q = 0
    for i in range(len(sel)):
        s = sel[i]; t = ages[min(i * T.HOP, len(ages) - 1)] * 1000
        if s != c:
            lo = L[s, max(0, i - w):i + 1].min()
            if t < free or L[s, i] - lo > rise or L[s, i] - L[c, i] > drop: c = s
        out[i] = c
    return out

def bass(x, voice, thr=0.6, hold=26.0, pre=None, dbg=None, body=5.0, **ch):
    """One sound from the first cycle to the last. Its pitch is `turn`'s; the brightness is highest at the stroke and only falls; its level is the input's own envelope until the bands have filled."""
    v = VOICE[voice]; x, z, a, _ = pre or T.pieces(x, 180.0); n = z.shape[1]
    raw = C.crossover(x, 180.0); u = C.compress(raw, v["comp"])
    q = C.follow(np.abs(u), 1.0, 25.0); sl = C.follow(q, 25.0, 60.0); H = int(hold * FD / 1000)
    left, age = 0, 10 ** 6; att, ages = np.zeros(n, bool), np.empty(n)
    for i in range(n):
        if left < H // 2 and q[i] > 1.6 * sl[i] and q[i] > 0.01:
            left = H
            if age > 0.05 * FD: age = 0
        att[i] = left > 0; left = max(0, left - 1); age += 1; ages[i] = age / FD
    L = pitches(z, ages); note, loud = root(a, L, thr=thr, **ch); sel = hold_note(note, a, ages); zc = one(x, z, a, np.where(sel == note, loud, sel)); A = np.abs(C.compress(np.abs(zc), v["comp"])); sb = np.repeat(sel, T.HOP)[:n]
    E_ = smooth(C.follow(np.abs(u), 1.0, 60.0), 1.2, 2); A = A + smooth(np.maximum(E_ * v["fill"] * smooth(np.exp(-np.maximum(ages - 0.05, 0.0) / 0.05), 1.2) - A, 0.0), 1.2); ph, f0, jump, shut, hold, lone = turn(z, a, sb, L, ages); ph = ph / 2; A = steady(A, ages, hold, lone)
    # how hard the stroke was, -1 .. 1 for -8 .. +8 dB against the last ones; brighter when harder
    pk = C.follow(np.abs(raw), 1.0, 80.0); ref, cur, hard = 0.0, 0.0, np.empty(n)
    for i in range(1, n):
        if ages[i] >= 0.03 > ages[i - 1]:
            ref = pk[i] if ref == 0 else ref + 0.25 * (pk[i] - ref); cur = np.clip(20 * np.log10((pk[i] + 1e-6) / (ref + 1e-6)) / 8, -1, 1)
        hard[i] = cur
    hard[0] = 0.0
    T_, D_ = zip(*v["fall"]); fall = smooth(np.interp(ages, T_, D_), 3.0, 2); r = 0.4 + 0.4 * (smooth(np.clip((f0 / 2 - 41.0) / 41.0, 0, 1), 3.0) - 0.4)
    snap = smooth(np.exp(-ages / 0.120), 3.0, 2); out = np.zeros(n)
    if dbg is not None: dbg.update(f0=f0, jump=jump, mix=att.astype(float), sel=sb, ph=ph, ages=ages, A=A)
    # clearness: the harmonics tilt around the 6th, more outline above 700 Hz and no more middle. The register moves the colour by less than half
    # of what the tables say: at a change of note the colour jumped with it, and in the Jazz and the Hofner that was a wah at the start
    far = v.get("far"); t = body / 10 if far else 0.0; mix = lambda k: (1 - t) * np.array(v[k]) + t * np.array(far[k]) if far else v[k]
    if t: off = np.cumsum(np.pi * f0 * (2 ** (far["cents"] / 1200) - 1) / FD)                  # how far the second oscillator has run ahead
    for h, (lo, hi) in enumerate(zip(mix("lo"), mix("hi")), 1):
        up_ = max(0, h - 2)                                         # definition: the upper harmonics a little louder, and more so at the stroke
        g = lo + (hi - lo) * r + (0.0 if h < 3 else 1.44 * (h - 6) + 0.7 * v["clear"] + 0.4 * (v["bright"] + 0.7 * up_) * snap + v["touch"] * smooth(hard, 10.0))
        if dbg is not None: dbg.setdefault("gains", []).append(g + 0 * r)
        out += 10 ** (g / 20) * (np.cos(h * ph + DISPERSE[h - 1]) + (t * far["two"] * np.cos(h * (ph + off) + DISPERSE[h - 1]) if t and h > 1 else 0.0))   # the lowest harmonic stays one, or the bass would come and go
    A = A * hand(raw, ages)
    mute = (1.0 - 0.7 * smooth(jump, 0.75, 2)) * (1.0 - 0.95 * np.maximum(smooth(shut, SHUT, 2), smooth(shut, OPEN, 2)))
    if dbg is not None: dbg["gain"] = mute
    return fuller(C.up(out * A * mute * v["body"] * 10 ** (fall / 20), mix("tone")), voice, body)

if __name__ == "__main__":
    from div_eval import fast, score
    import study_lib as L
    pre = lambda x: C.compress(C.crossover(x[:len(x) // 48 * 48], 120.0), 0.6)
    W = {**{v: (lambda x, v=v: bass(x, v)) for v in ("jazz", "hofner")}, "heard": lambda x: C.up(fast(pre(x), even=0.4), 900.0), "precision": lambda x: bass(x, "precision"), "acoustic": lambda x: bass(x, "acoustic")}
    if sys.argv[1].startswith("score:"):
        key = sys.argv[1][6:]; x, nts = T.get(key)
        for tag, fn in W.items():
            o = score(x, nts, L.normalise(fn(x), -27.0)); print(key, tag, o["n"], o["right"], o["foreign"], sep="|", flush=True)
    if sys.argv[1] == "check":
        t = np.arange(int(1.2 * FS)) / FS; hp = butter(4, 3000, "high", fs=FS, output="sos")
        for tag, fn in W.items():
            for f in (82.4, 110.0, 146.8):
                y = fn(np.where(t > .2, .2 * np.sin(2 * np.pi * f * (t - .2)), 0.0)); n = int(FS / f * 2); e = np.sqrt(np.convolve(y ** 2, np.ones(n) / n)[:len(y)])
                s = y[int(.5 * FS):int(.9 * FS)]; w = np.hanning(len(s)); q = np.arange(len(s)) / FS; h = 20 * np.log10([abs(np.sum(s * w * np.exp(-1j * np.pi * f * k * q))) / w.sum() + 1e-7 for k in range(1, 9)])
                pk = e[int(.2 * FS):int(.4 * FS)].max(); print(f"{tag:10s} {f:5.0f} Hz  half level {(np.argmax(e > .5 * pk) / FS - .2) * 1000:3.0f} ms   harmonics", " ".join(f"{k:.0f}" for k in h - h.max()))
        for n_ in ("s6_rock142", "bossa_E"):
            x = T.get("seen:" + n_)[0]; print(n_, "above 3 kHz, peak re level:", {k: round(20 * np.log10(np.abs(sosfilt(hp, (y := fn(x)))).max() / np.sqrt(np.mean(y ** 2)))) for k, fn in W.items()})
    if sys.argv[1] == "tour":
        from tour import speak, cut
        from scipy.io import wavfile
        from scipy.signal import tf2sos
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chain_tour.py")).read(); exec(src[src.index("_PRE ="):src.index("r = lambda")])
        G = [("Batida de rock", "s6_rock142", 0, 5.0), ("Bossa nova", "bossa_E", 0, 6.0), ("Acordes lentos", "chords_E", 0, 6.0), ("Outro rock", "s6_rock90", 0, 5.0)]
        S = [("heard", "Encorpada de antes."), ("precision", "Precision."), ("acoustic", "Acústico.")]
        lev = lambda y, l: y * 10 ** ((l - lufs(y)) / 20); tmp, items, R = tempfile.mkdtemp(), [], {}
        for name, take, a, b in G:
            x = T.get("seen:" + take)[0]; items.append((name + ". Violão.", lev(cut(x, a, a + 3.0), -23)))
            for tag, say in S: R[take, tag] = W[tag](x); items.append((say, lev(cut(R[take, tag], a, b), -23)))
        for name, take, a, b in G[:3]:
            n = len(R[take, "precision"]); x = cut(T.get("seen:" + take)[0][:n], a, b)
            for tag, say in S[1:]: items.append((name + " com o violão junto. " + say, lev(x, -25) + lev(cut(R[take, tag], a, b), -25)))
        g = min(1.0, 0.89 / max(np.abs(y).max() for _, y in items)); gap = np.zeros(FS // 4); seq, idx = [], []
        for say, y in items:
            v = speak(say, tmp); seq += [v, gap]; s = sum(map(len, seq)) / FS; idx.append(f"{int(s//60)}:{int(s%60):02d}  {say}"); seq += [y * g, gap]
        z = np.concatenate(seq); w = f"{tmp}/t.wav"; wavfile.write(w, FS, np.round(z * 32767).astype(np.int16))
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", w, f"{sys.argv[2]}/precision-e-acustico.m4a"], check=True)
        print("\n".join(idx)); print("seconds", len(z) // FS, "peak", round(float(np.abs(z).max()), 2), "gain", round(g, 2))
