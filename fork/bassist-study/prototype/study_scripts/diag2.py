"""Sustained-part diagnosis: harmonic levels 1-20, harmonic-to-inharmonic ratio per band, 5-60 Hz roughness,
and what the exciter added. python -I diag2.py <take> -> prints a JSON line. Needs pairs/ (study_pairs, study_exp ex06)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.environ.get("SUBOCT_TOOLS", "."))
import study_lib as L
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, hilbert
FS = 48000
BANDS = [(100, 400), (400, 800), (800, 1600), (1600, 3200)]
def rd(p): return wavfile.read(p)[1] / 32768.0
def hnr(seg, f1, lo, hi):
    n = len(seg); nfft = 1 << 16
    sp = np.abs(np.fft.rfft(seg * np.hanning(n), nfft)) ** 2; fr = np.fft.rfftfreq(nfft, 1 / FS)
    m = (fr >= lo) & (fr < hi); k = np.round(fr / f1)
    on = m & (k >= 1) & (np.abs(fr - k * f1) < np.maximum(3.0, 0.02 * fr))
    a, b = sp[on].sum(), sp[m & ~on].sum()
    return 10 * np.log10((a + 1e-14) / (b + 1e-14)), 10 * np.log10(sp[m].sum() + 1e-14)
def rough(seg, lo=100, hi=800):
    b = sosfilt(butter(2, [lo, hi], btype="band", fs=FS, output="sos"), seg)
    e = np.abs(hilbert(b)); e = e[int(0.02 * FS):-int(0.02 * FS)]
    m = e.mean() + 1e-12
    f = np.fft.rfft((e - m) * np.hanning(len(e))); fr = np.fft.rfftfreq(len(e), 1 / FS)
    s = (fr >= 5) & (fr <= 60)
    return float(np.sqrt(2 * np.sum(np.abs(f[s]) ** 2)) / np.hanning(len(e)).sum() * 2 / m)   # modulation depth
def main(take, tags=("efinger", "v6", "ex06")):
    d = json.load(open("pairs/%s.json" % take)); ys = {k: rd("pairs/%s_%s.wav" % (take, k)) for k in tags}
    out = {k: {"h": [], "hnr": [], "rough": []} for k in tags}; out["added"] = []
    for e in d["events"]:
        if e["dur"] < 0.5: continue
        f1 = L.midi_hz(e["midi"]); a, b = e["t"] + 0.10, min(e["t"] + 0.40, e["t"] + e["dur"] - 0.02)
        for k in tags:
            seg = ys[k][int(a * FS):int(b * FS)]
            lv = L.partial_levels(ys[k], f1, a, b, nh=20)
            out[k]["h"].append((lv - lv.max()).tolist())
            out[k]["hnr"].append([hnr(seg, f1, lo, hi)[0] for lo, hi in BANDS])
            out[k]["rough"].append(rough(seg))
        diff = ys["ex06"][int(a * FS):int(b * FS)] - ys["v6"][int(a * FS):int(b * FS)]
        out["added"].append([hnr(diff, f1, lo, hi)[0] for lo, hi in BANDS])
    print(json.dumps(out))
if __name__ == "__main__": main(sys.argv[1])
