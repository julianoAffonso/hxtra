"""
The narrated comparison of the study round (macOS: `say`, `afconvert`). Run:
    python -I tour_study.py [pairs dir] [output dir]
Reads the wav files study_pairs.py and study_exp.py wrote (pairs dir, default under SUBOCT_STUDY/work/pairs) and
writes emulador-vs-baixo.m4a (mono, at most 3 minutes) and times.txt. Every group plays the SAME bars three (or
four) times: a real bass playing the same part (single real notes, assembled), the block (v6), the block with the
exciter experiment (ex06); the real bass is the FreePats electric bass (fingers, CC0), in the first group the
Iowa double bass too. Every group is set to one RMS. The narration is Brazilian Portuguese (the owner's language).
"""
import os, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tour import speak, GAP, cut     # noqa: E402
import study_lib as L                 # noqa: E402
FS = 48000
P = sys.argv[1] if len(sys.argv) > 1 else os.path.join(L.STUDY, "work", "pairs")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(L.STUDY, "tour")
TARGET_DB = -21.0

def w(take, tag):
    fs, d = wavfile.read(os.path.join(P, "%s_%s.wav" % (take, tag)))
    return d.astype(np.float64) / 32768.0

SRC = {"baixo": "efinger", "contra": "real", "v6": "v6", "exp": "ex06"}
GROUPS = [
    ("Notas longas", "chords_E", 3.4, 9.4, ["contra", "baixo", "v6", "exp"],
     {"contra": "Contrabaixo acústico de verdade.", "baixo": "Baixo elétrico de verdade, tocado com os dedos.",
      "v6": "O nosso, versão seis.", "exp": "O nosso com o experimento de brilho."}),
    ("Notas rápidas e repetidas", "s6_rock90", 4.0, 9.0, ["baixo", "v6", "exp"],
     {"baixo": "Baixo elétrico de verdade.", "v6": "O nosso, versão seis.", "exp": "O nosso com o experimento de brilho."}),
    ("Mudanças de nota", "comp_Bb", 2.5, 8.5, ["baixo", "v6", "exp"],
     {"baixo": "Degraus e saltos. Baixo elétrico de verdade.", "v6": "O nosso, versão seis.", "exp": "O nosso com o experimento de brilho."}),
    ("Notas mais agudas", "comp_Bb", 8.2, 14.2, ["baixo", "v6", "exp"],
     {"baixo": "Baixo elétrico de verdade.", "v6": "O nosso, versão seis.", "exp": "O nosso com o experimento de brilho."}),
    ("Batida de rock", "rock_A", 0.0, 5.0, ["baixo", "v6", "exp"],
     {"baixo": "Baixo elétrico de verdade, tocando a nota de baixo de cada acorde.", "v6": "O nosso, versão seis.", "exp": "O nosso com o experimento de brilho."}),
]

def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp()
    gap = np.zeros(int(GAP * FS))
    seq, index, pos = [gap], [], GAP
    clips = []
    for name, take, t0, t1, order, say in GROUPS:
        ys = [cut(w(take, SRC[k]), t0, t1) for k in order]
        ref = ys[1] if len(ys) > 2 else ys[0]
        # one RMS for the group: that of the block's v6 clip, set to TARGET_DB
        v6 = ys[order.index("v6")]
        k = 10 ** (TARGET_DB / 20) / np.sqrt(np.mean(v6 ** 2) + 1e-20)
        for key, y in zip(order, ys):
            clips.append((say[key], y * k * np.sqrt(np.mean(v6 ** 2) / (np.mean(y ** 2) + 1e-20)), name))
    peak = max(np.max(np.abs(y)) for _, y, _ in clips)
    gain = 0.89 / peak
    print("common gain %+.1f dB" % (20 * np.log10(gain)))
    last = None
    for text, y, name in clips:
        y = y * gain
        if name != last:
            text = name + ". " + text
            last = name
        s = speak(text, tmp)
        t_snd = pos + len(s) / FS + GAP
        index.append((pos, t_snd, t_snd + len(y) / FS, text))
        pos = t_snd + len(y) / FS + GAP
        seq += [s, gap, y, gap]
        n = int(0.5 * FS)
        quiet = min(10 * np.log10(np.mean(y[i:i + n] ** 2) + 1e-20) for i in range(0, len(y) - n, n // 2))
        print("   %-60s %5.2f s peak %+6.1f rms %6.1f quietest0.5s %6.1f" % (text[:60], len(y) / FS, 20 * np.log10(np.max(np.abs(y))), 10 * np.log10(np.mean(y ** 2)), quiet))
    y = np.concatenate(seq)
    print("total %.1f s peak %+.1f dBFS" % (len(y) / FS, 20 * np.log10(np.max(np.abs(y)))))
    assert len(y) / FS <= 180.0
    wav = os.path.join(tmp, "o.wav")
    wavfile.write(wav, FS, np.round(y * 32767).astype(np.int16))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "192000", wav, os.path.join(OUT, "emulador-vs-baixo.m4a")], check=True)
    mm = lambda t: "%d:%04.1f" % (int(t) // 60, t % 60)
    with open(os.path.join(OUT, "times.txt"), "w") as fh:
        for a, b, c, text in index:
            fh.write("%s  som %s-%s  %s\n" % (mm(a), mm(b), mm(c), text))
main()
