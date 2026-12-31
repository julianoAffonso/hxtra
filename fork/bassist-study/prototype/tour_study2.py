"""
The second narrated comparison of the study round (macOS: `say`, `afconvert`), at most 90 s, loudness set with
K-weighting (ITU-R BS.1770, gated), not RMS. Same bars in each group: a real electric bass playing the same part
(single FreePats notes, assembled), v6 as it is, v6 without voice EQ / amp / cab (to show what that chain does), voice A
(synthesised harmonics from the real bass's table) and A with a short clean attack (B). Then one passage with the guitar mixed in.
    python -I tour_study2.py [pairs dir] [output dir]
Writes emulador-vs-baixo-2.m4a and times2.txt. Narration: Brazilian Portuguese (the owner's language).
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

SHORT = {"efinger": "Baixo elétrico de verdade.", "v6": "Versão seis.", "v6_di": "Versão seis sem amplificador nem caixa.",
         "A_di": "Voz A, harmônicos sintetizados.", "B_di": "Voz A com ataque."}
GROUPS = [("Notas longas", "chords_E", 3.6, 6.3, ["efinger", "v6", "v6_di", "A_di", "B_di"]),
          ("Notas rápidas repetidas", "s6_rock90", 4.0, 6.7, ["efinger", "v6", "A_di", "B_di"]),
          ("Batida de rock", "rock_A", 0.0, 2.7, ["efinger", "v6", "A_di", "B_di"])]
MIXED = ("Agora com o violão junto", "rock_A", 0.0, 2.7, ["efinger", "v6", "B_di"])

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
    assert len(y) / FS <= 90.0, "over 90 s"
    wav = os.path.join(tmp, "o.wav")
    wavfile.write(wav, FS, np.round(y * 32767).astype(np.int16))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "192000", wav, os.path.join(OUT, "emulador-vs-baixo-2.m4a")], check=True)
    mm = lambda t: "%d:%04.1f" % (int(t) // 60, t % 60)
    with open(os.path.join(OUT, "times2.txt"), "w") as fh:
        for a, b, c, text in index:
            fh.write("%s  som %s-%s  %s\n" % (mm(a), mm(b), mm(c), text))
main()
