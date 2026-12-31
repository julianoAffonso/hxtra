"""
python -I study_pairs.py <take> <outdir>   one take: v6 output, the real-note line of the same part, per-event measures.
Takes: the 7 of render.REAL (without A_string) and strum.ALL. Writes <outdir>/<take>.json and <take>_{guitar,v6,real}.wav
(under SUBOCT_STUDY, never in the repository).
"""
import json, os, sys
import numpy as np
from scipy.io import wavfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real, strum, study_lib as L, study_events as E
from render import REAL, src
from suboct import suboct

def load(name):
    if name in REAL:
        tr, which, t0, t1 = REAL[name]
        x = src(name)
        nts = real.notes(tr, t0, t1, None)            # all strings: what is sounding
        return x, nts
    x, ts, nts = strum.take(name)
    return x, (nts if name in strum.SIX else None)

def main(name, out):
    os.makedirs(out, exist_ok=True)
    x, nts = load(name)
    total = len(x) / 48000
    y6 = suboct(x)
    part = E.part_from_annotation(nts, total) if nts is not None else E.part_from_output(y6)
    lib = L.Library()
    yr, dyns = E.real_line(lib, x, part, total)
    notes_ = [(t, te, m) for t, f, m, te in part]
    ye = {k: L.assemble(L.ElectricLibrary(k), notes_, total) for k in ("finger", "pick")}
    res = []
    for i, ev in enumerate(part):
        row = {"i": i, "t": ev[0], "midi": ev[2], "dur": ev[3] - ev[0], "kinds": E.kinds(part, i, dyns[i]), "dyn": dyns[i]}
        for tag, y in (("real", yr), ("v6", y6), ("guitar", x), ("efinger", ye["finger"]), ("epick", ye["pick"])):
            if tag == "guitar":       # the guitar's own pitch is f0 = 2 f1: its fundamental
                m = E.measures(x, (ev[0], ev[1] * 2, ev[2] + 12, ev[3]), i, [(p[0], p[1] * 2, p[2] + 12, p[3]) for p in part])
            else:
                m = E.measures(y, ev, i, part)
            row[tag] = m
        res.append(row)
    seg6 = L.segment(y6)
    json.dump({"take": name, "total": total, "events": res, "seg6": seg6, "annotated": nts is not None},
              open(os.path.join(out, name + ".json"), "w"), default=lambda o: None if (isinstance(o, float) and np.isnan(o)) else float(o) if isinstance(o, np.floating) else int(o) if isinstance(o, np.integer) else str(o))
    for tag, y in (("guitar", x), ("v6", y6), ("real", yr), ("efinger", ye["finger"]), ("epick", ye["pick"])):
        wavfile.write(os.path.join(out, f"{name}_{tag}.wav"), 48000, np.round(np.clip(y, -1, 1) * 32767).astype(np.int16))
    print(name, len(part), "events", flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
