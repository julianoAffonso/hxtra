"""
Build the narrated tour of version 6 for the owner (macOS only: `say` and `afconvert`). Run:
    python -I tour6.py [output directory]
(default: tour6/ next to this file, which git ignores). Writes
    emulador-de-baixo-v6.m4a      stereo, under 3 minutes
    times.txt                     what is at each time
and prints, for every take, its length, peak and level.

Bass alone, on REAL guitar: a 6-string (GuitarSet) and a 12-string (Internet Archive, CC0 / public domain), see
strum.py and fetch_strum.py. Order: v5 and v6 side by side on the same bars, a real double bass note against ours,
the three Sustain settings by name on chords, a low line and strumming (6 and 12 strings), then the guitar on the
LEFT and the bass on the RIGHT (v5, v6) so the delay can be heard. Every group is set to one RMS.

The narration is Brazilian Portuguese (the owner's language); everything else in this repository is English.
"""

import os
import subprocess
import sys
import tempfile
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import suboct_v5 as v5        # noqa: E402
import real                   # noqa: E402
import strum                  # noqa: E402
from suboct import suboct, FS   # noqa: E402
from render import src        # noqa: E402
from tour import like, cut, speak, GAP   # noqa: E402

SUSTAIN = (("curta", 0.0), ("média", 0.5), ("longa", 1.0))
TARGET_DB = -21.0      # the bass of the first take of every group is set to this RMS, the rest of the group by the same factor


def level(group):
    """The group's takes scaled together so that the bass of the first one has RMS TARGET_DB."""
    r = group[0][2]
    k = 10 ** (TARGET_DB / 20) / np.sqrt(np.mean(r ** 2) + 1e-20)
    out = []
    for t, l, rr in group:
        a = l * k
        out.append((t, a, a if l is rr else rr * k))
    return out


def takes():
    """(announcement, left, right)."""
    ch, low, lowb = src("chords_E"), src("low_strings_E"), src("low_strings_Eb")
    s6, s12, s12b = strum.take("s6_rock117")[0], strum.take("s12_padayon")[0], strum.take("s12_land")[0]
    up_e = real.bass("Bass.pizz.mf.sulE.E1B1.wav")
    e0, e1 = real.note_spans(up_e)[0]
    mono = lambda text, y: (text, y, y)
    V6 = lambda x, s=0.5: suboct(x, sustain=s)
    out, groups = [], []

    def pair(name, x, t0, t1):
        a, b = cut(v5.suboct(x), t0, t1), cut(V6(x), t0, t1)
        groups.append([mono(name + " Versão cinco.", a), mono("Versão seis.", like(b, a))])

    def trio(name, x, t0, t1):
        ys = [cut(V6(x, s), t0, t1) for _, s in SUSTAIN]
        groups.append(list(mono((name + ", " if i == 0 else "") + "sustentação " + n + ".", like(y, ys[1])) for i, ((n, _), y) in enumerate(zip(SUSTAIN, ys))))

    pair("Violão de seis cordas, levada de rock.", s6, 0.0, 6.0)
    pair("Violão de doze cordas.", s12, 0.0, 6.0)
    ours = cut(V6(low), 3.50, 5.35)
    groups.append([mono("Baixo acústico de verdade, nota mi.", like(cut(up_e, e0, min(e1, e0 + 2.2)), ours)), mono("O nosso, versão seis.", ours)])
    trio("Acordes", ch, 3.3, 8.3)
    trio("Linha nas cordas graves", lowb, 0.5, 5.5)
    trio("Levada de seis cordas", s6, 0.0, 5.0)
    trio("Levada de doze cordas", s12b, 0.0, 5.0)
    a, b = cut(s6, 0.0, 6.0), cut(v5.suboct(s6), 0.0, 6.0)
    groups.append([("Violão na esquerda, baixo na direita. Versão cinco.", a, b), ("Versão seis.", a, like(cut(V6(s6), 0.0, 6.0), b))])
    return [t for g in groups for t in level(g)]


def main(out):
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp()
    lst = takes()
    peak = max(max(np.max(np.abs(l)), np.max(np.abs(r))) for _, l, r in lst)
    gain = 0.89 / peak
    print(f"common gain {20 * np.log10(gain):+.1f} dB")
    gap = np.zeros(int(GAP * FS))
    left, right = [gap], [gap]
    index, pos = [], GAP
    for text, l, r in lst:
        for tag, y in (("L", l), ("R", r)) if l is not r else (("LR", l),):
            y = y * gain
            n = int(0.5 * FS)
            quiet = min(10 * np.log10(np.mean(y[i:i + n] ** 2) + 1e-20) for i in range(0, len(y) - n, n // 2))
            print(f"   {text[:50]:50s} {tag:2s} {len(y) / FS:5.2f} s  peak {20 * np.log10(np.max(np.abs(y))):+6.1f} dBFS  rms {10 * np.log10(np.mean(y ** 2)):6.1f}  quietest 0.5 s {quiet:6.1f}")
        s = speak(text, tmp)
        t_snd = pos + len(s) / FS + GAP
        index.append((pos, t_snd, t_snd + len(l) / FS, text))
        pos = t_snd + len(l) / FS + GAP
        left += [s, gap, l * gain, gap]
        right += [s, gap, r * gain, gap]
    y = np.stack([np.concatenate(left), np.concatenate(right)], axis=1)
    print(f"   total {len(y) / FS:.1f} s, peak {20 * np.log10(np.max(np.abs(y))):+.1f} dBFS")
    assert len(y) / FS <= 180.0, "the tour must stay short"
    assert np.max(np.abs(y)) < 0.999
    wav = os.path.join(tmp, "out.wav")
    wavfile.write(wav, FS, np.round(y * 32767).astype(np.int16))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", wav, os.path.join(out, "emulador-de-baixo-v6.m4a")], check=True)
    mmss = lambda t: f"{int(t) // 60}:{t % 60:04.1f}"
    with open(os.path.join(out, "times.txt"), "w") as fh:
        for a, b, c, text in index:
            fh.write(f"{mmss(a)}  sound {mmss(b)}-{mmss(c)}  {text}\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "tour6"))
