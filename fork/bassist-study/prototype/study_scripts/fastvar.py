"""Fast notes, per variant: python -I fastvar.py <take> <variant,...>; reads pairs/<take>_<variant>.wav (+ efinger, v6). Prints one JSON line."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.environ.get("SUBOCT_TOOLS", "."))
sys.path.insert(0, os.path.join(os.environ.get("SUBOCT_TOOLS", "."), "study_scripts"))
import study_lib as L
from fastdiag import env_h, half, lvl, FS
from scipy.io import wavfile
def rd(p): return wavfile.read(p)[1] / 32768.0
def main(take, variants):
    d = json.load(open("pairs/%s.json" % take)); ev = d["events"]
    srcs = {"real": "pairs/%s_efinger.wav" % take, "v6": "pairs/%s_v6.wav" % take}
    for v in variants: srcs[v] = "pairs/%s_%s.wav" % (take, v)
    out = {}
    for k, p in srcs.items():
        if not os.path.exists(p): continue
        y = rd(p); rows = []
        for i, e in enumerate(ev):
            t, sp, f1 = e["t"], e["dur"], L.midi_hz(e["midi"]); r = {"sp": sp}
            tt, en = env_h(y, t, f1, (1, 2, 3, 4)); r["t50"] = half(tt, en, sp)
            tt, eh = env_h(y, t, f1, range(3, 13)); r["t50h"] = half(tt, eh, sp)
            if sp >= 0.09:
                pk = lvl(y, t + 0.02, t + 0.07)
                fr = [lvl(y, a, a + 0.005) for a in np.arange(t + 0.5 * sp, t + sp + 0.01, 0.005)]
                r["gap"] = float(min(fr) - pk)                       # deepest 5 ms frame in the second half of the spacing, re the note's own start
                r["end"] = lvl(y, t + sp - 0.02, t + sp) - pk
                seg = y[int((t + sp - 0.07) * FS):int((t + sp) * FS)]
                if len(seg) > 1000 and np.abs(seg).max() > 1e-4:
                    sc = L.comb_scores(seg); fm = L._GRID[int(np.argmax(sc))]; dm = 12 * np.log2(fm / f1)
                    r["right"] = bool(abs(dm) < 0.6)
                    if i > 0 and abs(12 * np.log2(f1 / L.midi_hz(ev[i - 1]["midi"]))) > 0.6:
                        r["old"] = bool(abs(12 * np.log2(fm / L.midi_hz(ev[i - 1]["midi"]))) < 0.6)
                else: r["right"] = False
            rows.append(r)
        out[k] = rows
    print(json.dumps(out, default=float))
if __name__ == "__main__": main(sys.argv[1], sys.argv[2].split(","))
