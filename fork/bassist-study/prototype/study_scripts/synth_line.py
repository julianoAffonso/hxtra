"""A fast single-note line from simulated guitar plucks (there is no recording of one): writes pairs/synthline_{guitar,efinger,A_di,T_di,S_di}.wav
and prints how many notes S skipped. python -I synth_line.py <pairs dir>   (SUBOCT_TOOLS = the folder with study_lib.py)"""
import json, os, sys
import numpy as np
from scipy.io import wavfile
sys.path.insert(0, os.environ["SUBOCT_TOOLS"]); sys.path.insert(0, os.path.join(os.environ["SUBOCT_TOOLS"], "study_scripts"))
import study_lib as L, study_exp as SE, suboct_exp as X
from synth_fast import pluck
FS = 48000
out = sys.argv[1]
rng = np.random.RandomState(7)
midis = [40, 43, 45, 47, 45, 43, 40, 43, 45, 47, 50, 47, 45, 43, 40, 43, 45, 43, 40, 40, 43, 45, 47, 45]   # guitar E2 .. D3, 24 notes
sp = [0.17, 0.15, 0.16, 0.14] * 6
t0 = 0.3; ts = [t0 + sum(sp[:i]) for i in range(len(midis))]
total = ts[-1] + 1.2
g = np.zeros(int(total * FS))
for t, m in zip(ts, midis):
    f = 440 * 2 ** ((m - 69) / 12); amp = 0.7 + 0.3 * rng.rand(); s = pluck(f, total - t) * amp
    i0 = int(t * FS); g[i0:i0 + len(s)] += s[:len(g) - i0]
g = 0.5 * g / np.abs(g).max()
notes = [(t, t + (sp[i] if i < len(sp) else 1.0), m - 12) for i, (t, m) in enumerate(zip(ts, midis))]
real = L.assemble(L.ElectricLibrary("finger"), notes, total)
json.dump({"t": ts, "midi": midis}, open(os.path.join(out, "synthline.json"), "w"))
def wr(tag, y): wavfile.write(os.path.join(out, "synthline_%s.wav" % tag), FS, np.round(np.clip(y, -1, 1) * 32767).astype(np.int16))
wr("guitar", g); wr("efinger", 0.5 * real / np.abs(real).max())
for v in ("A_di", "T_di", "S_di", "TSp_di"):
    y, tp = X.suboct(g, return_taps=True, **SE.VARIANTS[v]); wr(v, y)
    print(v, "notes", len(midis), "strokes seen", len(tp["strokes"]), "skipped", len(tp["skipped"]))
