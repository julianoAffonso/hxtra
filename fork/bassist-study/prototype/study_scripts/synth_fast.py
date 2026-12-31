"""Synthetic truth for fast notes: plucked-string-like guitar notes of known pitch and timing.
(1) the block's own tail after a string is damped; (2) a fast line of 10 notes at a given spacing, strings either ringing on
or damped at the next stroke: is each note the right one, is the old note gone, how deep is the gap."""
import os, sys
import numpy as np
sys.path.insert(0, os.environ.get("SUBOCT_TOOLS", "."))
import study_lib as L
import suboct, suboct_exp as X
FS = 48000
def pluck(f0, dur, amp=1.0, k_dec=1.5):
    t = np.arange(int(dur * FS)) / FS; y = np.zeros_like(t)
    for k in range(1, 9):
        y += amp / k ** 1.1 * np.exp(-(1.0 + k_dec * k) * t) * np.sin(2 * np.pi * k * f0 * t * (1 + 1e-4 * k * k))
    y[:int(0.002 * FS)] *= np.linspace(0, 1, int(0.002 * FS)); return y
def line(freqs, spacing, damp, total_tail=0.6):
    n = len(freqs); T = spacing * n + total_tail; y = np.zeros(int(T * FS))
    for i, f in enumerate(freqs):
        a = int(i * spacing * FS); seg = pluck(f, T - i * spacing)
        if damp and i < n:
            e = int(spacing * FS); seg = seg.copy(); seg[e:] = 0; nf = int(0.004 * FS); seg[e - nf:e] *= np.linspace(1, 0, nf)
        y[a:a + len(seg)] += seg[:len(y) - a]
    return 0.5 * y / np.abs(y).max()
def lvl(y, t0, t1): return L.level_db(y, t0, t1, 25, 300)
VAR = {"v6": lambda x: suboct.suboct(x),
       "A_di": lambda x: X.suboct(x, voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0)}
extra = [a for a in sys.argv[1:]]
if __name__ == "__main__":
    import importlib
    for a in extra:
        name, kw = a.split("=", 1); VAR[name] = (lambda kw: (lambda x: X.suboct(x, **eval(kw))))(kw)
    print("(1) one note E2 (bass E1), string damped at 0.30 s (4 ms): output level re the level just before, dB, at +20 / +40 / +80 / +150 ms; the ringing string for comparison")
    x = np.concatenate([pluck(82.4, 0.3), np.zeros(int(0.9 * FS))]); xr = pluck(82.4, 1.2)
    for k, f in VAR.items():
        for lab, inp in (("damped", x), ("rings", xr)):
            y = f(0.5 * inp / np.abs(inp).max()); b = lvl(y, 0.25, 0.30)
            print("   %-6s %-6s %s" % (k, lab, " ".join("%+6.1f" % (lvl(y, 0.30 + d, 0.30 + d + 0.02) - b) for d in (0.0, 0.02, 0.06, 0.13))))
    seq = [82.4, 110.0, 98.0, 123.5, 82.4, 110.0, 146.8, 98.0, 82.4, 123.5]          # E2 A2 G2 B2 ... guitar notes
    bass = np.array(seq) / 2
    print("(2) a fast line, 10 notes; per spacing: share of notes whose pitch (80 ms frame ending at the next stroke, comb on the true bass note) is the true one / old note still the loud one")
    for sp in (0.20, 0.15, 0.12, 0.10):
        for damp in (False, True):
            x = line(seq, sp, damp)
            for k, f in VAR.items():
                y = f(x); ok = old = 0; gaps = []
                for i in range(1, len(seq) - 1):
                    t1 = (i + 1) * sp
                    seg = y[int((t1 - 0.07) * FS):int(t1 * FS)]
                    sc = L.comb_scores(seg)
                    j = int(np.argmax(sc)); fm = L._GRID[j]
                    ok += abs(12 * np.log2(fm / bass[i])) < 0.6; old += abs(12 * np.log2(fm / bass[i - 1])) < 0.6 and abs(12 * np.log2(bass[i] / bass[i - 1])) > 0.6
                    pk = lvl(y, i * sp + 0.02, i * sp + 0.06); dip = lvl(y, (i + 1) * sp - 0.02, (i + 1) * sp); gaps.append(dip - pk)
                print("   spacing %3d ms %-6s %-6s right %d/8  old-note-wins %d  level at the end of the note re its start %+.1f dB" % (sp * 1000, "damped" if damp else "rings", k, ok, old, np.median(gaps)))
