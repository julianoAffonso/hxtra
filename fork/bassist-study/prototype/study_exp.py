"""
python -I study_exp.py <take> <variant> <outdir>: run an experiment variant of suboct_exp on one take and measure it
against the events of the matched pairs (study_pairs.py must have written <outdir>/<take>.json).
Variants are named in VARIANTS. Writes <outdir>/<take>_<variant>.wav and <outdir>/<take>_<variant>.json.
"""
import json, os, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study_lib as L, study_events as E, study_pairs as P
import suboct_exp as X

VARIANTS = {
    "base": {},
    "li10": dict(li_level=1.0),
    "li10c6": dict(li_level=1.0, li_cap=6.0),
    "li07": dict(li_level=0.7),
    "ex05": dict(excite=0.5),
    "ex10": dict(excite=1.0),
    "ex20": dict(excite=2.0),
    "li10ex10": dict(li_level=1.0, excite=1.0),
    "ex06": dict(excite=0.6),
    "v6_di": dict(eq_on=False, amp_on=False, cab_on=False, tone=1.0),
    "v6f_di": dict(voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0),
    "A": dict(voice_a=1.0, voice="finger"),
    "A_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0),
    "B": dict(voice_a=1.0, voice="finger", atk=2.0),
    "B_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, atk=2.0),
    "T_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_rel_ms=12.0, t_dip=0.9, t_dip_ms=10.0, t_age=True, t_kick=2.0),
    "Tk_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_kick=2.0),
    "Tdk_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_dip=0.9, t_dip_ms=10.0, t_kick=2.0),
    "Tr_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_rel_ms=12.0),
    "Td_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_dip=0.9, t_dip_ms=10.0),
    "Ta_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_age=True),
    "Tsh_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_short=1.0),
    "S_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, sparse=2.0),
    "TSp_di": dict(voice_a=1.0, voice="finger", eq_on=False, amp_on=False, cab_on=False, tone=1.0, t_rel_ms=12.0, t_dip=0.9, t_dip_ms=10.0, t_age=True, t_kick=2.0, sparse=2.0),
    "nostick": dict(chord_sticky=False),
    "nostick_ex06": dict(chord_sticky=False, excite=0.6),
}


def clicks(y, fs=48000):
    h = sosfiltfilt(butter(4, 1500, btype="high", fs=fs, output="sos"), y)
    n = fs // 100
    e = np.sqrt(np.mean(h[:len(h) // n * n].reshape(-1, n) ** 2, axis=1))
    d = 20 * np.log10(e / (np.std(y) + 1e-12) + 1e-9)
    return int((d > -45).sum())


def main(take, variant, out):
    x, nts = P.load(take)
    d = json.load(open(os.path.join(out, take + ".json")))
    kw = VARIANTS[variant]
    base_kw = {k: v for k, v in kw.items() if not k.startswith("ex")}
    y, taps = X.suboct(x, return_taps=True, **kw)
    ynoex = X.suboct(x, **base_kw) if "excite" in kw else y
    rows = []
    for e in d["events"]:
        t, f1 = e["t"], L.midi_hz(e["midi"])
        r = {"kinds": e["kinds"], "dur": e["dur"]}
        r["t50"] = L.t50(y, t, f1)
        r["hi2_first30"] = L.band_ratio(y, t, t + 0.03, 700, 3000)
        r["hi2_100_200"] = L.band_ratio(y, t + 0.1, min(t + 0.2, t + e["dur"]), 700, 3000) if e["dur"] > 0.22 else np.nan
        r["peak"] = L.level_db(y, t, t + 0.15)
        tt, en = L.note_env(y, t, f1, post=0.4, pre=0.04)
        if len(tt) > 10 and e["dur"] > 0.3:
            m = (tt >= 0) & (tt <= min(e["dur"], 0.4))
            db = 20 * np.log10(en[m] + 1e-9)
            r["peak_ms"] = float(tt[m][np.argmax(db)] * 1000)
            r["at50"] = float(np.interp(0.05, tt[m], db) - db.max())
            r["at400"] = float(np.interp(min(e["dur"], 0.4) - 0.01, tt[m], db) - db.max())
        rows.append(r)
    g = np.array([ev["guitar"]["peak"] for ev in d["events"]])
    v = np.array([r["peak"] for r in rows])
    res = {"take": take, "variant": variant, "events": rows, "clicks": clicks(ynoex), "peak": float(np.abs(y).max()),
           "rms_db": float(10 * np.log10(np.mean(y ** 2) + 1e-14)), "corr": float(np.corrcoef(g, v)[0, 1]), "sd": float(v.std()),
           "deficit": [float(q) for q in (v - g - np.median(v - g))]}
    json.dump(res, open(os.path.join(out, f"{take}_{variant}.json"), "w"), default=lambda o: None if (isinstance(o, float) and np.isnan(o)) else float(o))
    wavfile.write(os.path.join(out, f"{take}_{variant}.wav"), 48000, np.round(np.clip(y, -1, 1) * 32767).astype(np.int16))
    print(take, variant, "clicks", res["clicks"], "peak %.2f" % res["peak"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
