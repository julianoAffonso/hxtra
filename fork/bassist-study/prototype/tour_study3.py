"""
The third narrated comparison of the study round (macOS: `say`, `afconvert`), at most 75 s, loudness set with K-weighting
(ITU-R BS.1770, gated). Fast notes only: repeated notes, a fast single-note line (simulated guitar notes: there is no
recording of one), a fast rock strum and the same strum with the guitar mixed in. Sources: a real electric bass playing
the same part, voice A, T (tight), S (sparse), T+S.
    python -I tour_study3.py [pairs dir] [output dir]
Writes emulador-vs-baixo-3.m4a and times3.txt. Narration: Brazilian Portuguese (the owner's language).
"""
import os, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, tf2sos
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tour import speak, cut           # noqa: E402
import study_lib as L                 # noqa: E402
FS = 48000
GAP = 0.3
P = sys.argv[1] if len(sys.argv) > 1 else os.path.join(L.STUDY, "work", "pairs")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(L.STUDY, "tour")
TARGET_LUFS = -23.0

_PRE = tf2sos([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
_RLB = tf2sos([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])

def lufs(y):
    z = sosfilt(_RLB, sosfilt(_PRE, y))
    n, h = int(0.4 * FS), int(0.1 * FS)
    p = np.array([np.mean(z[i:i + n] ** 2) for i in range(0, max(1, len(z) - n), h)])
    l = -0.691 + 10 * np.log10(p + 1e-12)
    k = l > -70
    if not k.any():
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(p[k])) - 10
    k = l > max(-70, rel)
    return -0.691 + 10 * np.log10(np.mean(p[k]))

def w(take, tag):
    fs, d = wavfile.read(os.path.join(P, "%s_%s.wav" % (take, tag)))
    return d.astype(np.float64) / 32768.0

SHORT = {"efinger": "Baixo elétrico de verdade.", "A_di": "Voz A.", "T_di": "T, o apertado.", "S_di": "S, o esparso.", "TSp_di": "T mais S."}
GROUPS = [("Notas rápidas repetidas", "s6_rock90", 4.0, 6.6, ["efinger", "A_di", "T_di"]),
          ("Linha rápida de uma nota, com notas de violão simuladas", "synthline", 0.3, 2.9, ["efinger", "A_di", "T_di"]),
          ("Batida de rock rápida", "s6_rock142", 3.0, 5.6, ["efinger", "A_di", "T_di", "S_di", "TSp_di"])]
MIXED = ("Agora com o violão junto", "s6_rock142", 3.0, 5.6, ["efinger", "A_di", "TSp_di"])

def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp()
    items = []                         # (text, signal)
    for name, take, t0, t1, order in GROUPS:
        for i, k in enumerate(order):
            y = cut(w(take, k), t0, t1)
            y = y * 10 ** ((TARGET_LUFS - lufs(y)) / 20)
            items.append(((name + ". " if i == 0 else "") + SHORT[k], y))
    name, take, t0, t1, order = MIXED
    g = cut(w(take, "guitar"), t0, t1)
    g = g * 10 ** ((TARGET_LUFS - 4 - lufs(g)) / 20)
    for i, k in enumerate(order):
        y = cut(w(take, k), t0, t1)
        y = y * 10 ** ((TARGET_LUFS - lufs(y)) / 20)
        m = y + g
        m = m * 10 ** ((TARGET_LUFS + 2 - lufs(m)) / 20)
        items.append(((name + ". " if i == 0 else "") + SHORT[k], m))
    peak = max(np.abs(y).max() for _, y in items)
    gain = min(1.0, 0.89 / peak)
    gap = np.zeros(int(GAP * FS))
    seq, index, pos = [gap], [], GAP
    for text, y in items:
        y = y * gain
        s = speak(text, tmp)
        t_snd = pos + len(s) / FS + GAP
        index.append((pos, t_snd, t_snd + len(y) / FS, text))
        pos = t_snd + len(y) / FS + GAP
        seq += [s, gap, y, gap]
        print("   %-55s %4.1f s peak %+6.1f dBFS  K-weighted %6.1f LUFS" % (text[:55], len(y) / FS, 20 * np.log10(np.abs(y).max()), lufs(y)))
    y = np.concatenate(seq)
    print("total %.1f s, common gain %+.1f dB, peak %+.1f dBFS" % (len(y) / FS, 20 * np.log10(gain), 20 * np.log10(np.abs(y).max())))
    assert len(y) / FS <= 75.0, "over 75 s"
    wav = os.path.join(tmp, "o.wav")
    wavfile.write(wav, FS, np.round(y * 32767).astype(np.int16))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "192000", wav, os.path.join(OUT, "emulador-vs-baixo-3.m4a")], check=True)
    mm = lambda t: "%d:%04.1f" % (int(t) // 60, t % 60)
    with open(os.path.join(OUT, "times3.txt"), "w") as fh:
        for a, b, c, text in index:
            fh.write("%s  som %s-%s  %s\n" % (mm(a), mm(b), mm(c), text))
main()
