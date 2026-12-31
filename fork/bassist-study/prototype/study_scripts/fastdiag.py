"""Fast notes against slow notes: python -I fastdiag.py <take>  (prints a JSON line). Needs pairs/<take>.json (study_pairs.py)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.environ.get("SUBOCT_TOOLS", "."))
import study_lib as L, study_pairs as P
import suboct_exp as X
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
FS = 48000
CFG = dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0)
def env_h(y, t, f1, hs, pre=0.04, post=0.45, rel=0.08, ms=10.0):
    a = max(0, int((t - pre - 0.1) * FS)); b = min(len(y), int((t + post) * FS)); seg = y[a:b]; acc = np.zeros(len(seg))
    for h in hs:
        c = h * f1
        if c * (1 + rel) < FS / 2 * 0.9:
            acc += sosfilt(butter(2, [c * (1 - rel), c * (1 + rel)], btype="band", fs=FS, output="sos"), seg) ** 2
    n = int(ms * 1e-3 * FS); e = np.sqrt(np.convolve(acc, np.ones(n) / n, mode="same")); tt = (np.arange(len(seg)) + a) / FS - t
    m = (tt >= -pre) & (tt <= post); return tt[m], e[m]
def half(tt, e, sp):
    s0 = e[(tt >= -0.03) & (tt <= 0)].min() if ((tt >= -0.03) & (tt <= 0)).any() else e[0]
    m = (tt >= 0) & (tt <= min(sp, 0.4)); 
    if not m.any(): return np.nan
    pk = e[m].max()
    if pk < 1.5 * s0 or pk < 1e-6: return np.nan
    k = np.argmax((e >= s0 + 0.5 * (pk - s0)) & (tt >= -0.02)); return float(tt[k] * 1000)
def lvl(y, t0, t1, lo=60, hi=300):
    return L.level_db(y, t0, t1, lo, hi)
def main(take):
    d = json.load(open("pairs/%s.json" % take)); x, _ = P.load(take)
    yA, tp = X.suboct(x, return_taps=True, **CFG)
    ys = {"v6": wavfile.read("pairs/%s_v6.wav" % take)[1] / 32768.0, "A": yA, "guitar": wavfile.read("pairs/%s_guitar.wav" % take)[1] / 32768.0,
          "real": wavfile.read("pairs/%s_efinger.wav" % take)[1] / 32768.0}
    strokes = np.array([s[0] for s in tp["strokes"]]) / 6000.0
    rows = []
    for e in d["events"]:
        t, sp, f1 = e["t"], e["dur"], L.midi_hz(e["midi"])
        r = {"sp": sp, "reg": bool(np.any((strokes > t - 0.03) & (strokes < t + 0.06)))}
        i30, i80 = int((t + 0.03) * 6000), int((t + 0.08) * 6000)
        r["age30"] = float(tp["age"][min(i30, len(tp["age"]) - 1)] / 6.0); r["age80"] = float(tp["age"][min(i80, len(tp["age"]) - 1)] / 6.0)   # ms
        for k, y in ys.items():
            ff = f1 * (2 if k == "guitar" else 1)
            tt, en = env_h(y, t, ff, (1, 2, 3, 4)); r["t50_" + k] = half(tt, en, sp)
            if k != "guitar":
                tt, eh = env_h(y, t, ff, range(3, 13)); r["t50h_" + k] = half(tt, eh, sp)
                m = (tt >= 0) & (tt <= min(sp, 0.4))
                if m.sum() > 5:
                    r["hend_" + k] = float(20 * np.log10(eh[m][-3:].mean() + 1e-9) - 20 * np.log10(eh[m].max() + 1e-9))
            if sp >= 0.09:
                pk = lvl(y, t, t + min(0.15, sp)); r["fall_" + k] = lvl(y, t + sp - 0.03, t + sp - 0.005) - pk
        if sp >= 0.09:
            tt, f, a = L.inst_freq(ys["v6"], t, f1, h=2, pre=0.0, post=0.13, smooth_ms=3.0); tg, fg, ag = L.inst_freq(ys["guitar"], t, f1, h=2, pre=0.0, post=0.13, smooth_ms=3.0)
            tA, fA, aA = L.inst_freq(ys["A"], t, f1, h=2, pre=0.0, post=0.13, smooth_ms=3.0)
            n = min(len(tt), len(tg), len(tA)); ok = (a[:n] > .25 * a[:n].max()) & (ag[:n] > .25 * ag[:n].max()) & (tt[:n] < min(sp, 0.12))
            if ok.sum() > 40:
                r["pj_v6"] = float(np.sqrt(np.mean((1200 * np.log2(np.maximum(f[:n][ok], 1) / np.maximum(fg[:n][ok], 1))) ** 2)))
                r["pj_A"] = float(np.sqrt(np.mean((1200 * np.log2(np.maximum(fA[:n][ok], 1) / np.maximum(fg[:n][ok], 1))) ** 2)))
        rows.append(r)
    print(json.dumps(rows, default=float))
if __name__ == "__main__": main(sys.argv[1])
