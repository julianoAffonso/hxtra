"""
Build the narrated tour of version 5 for the owner (macOS only: `say` and
`afconvert`). Run:
    python -I tour.py [output directory]
(default: tour/ next to this file, which git ignores). Writes
    emulador-de-baixo-v5.m4a      stereo, under 2 minutes
    times.txt                     what is at each time
and prints, for every take, its length, peak and level.

Bass alone throughout, on REAL guitar (GuitarSet). First a REAL double bass
note (University of Iowa samples) and ours at the same pitch, back to back,
set to the same RMS; then a line, a fast strum, a bossa nova and a slow
comping, v4 then v5 of the same bars at the same RMS; then the guitar on
the LEFT channel and the bass on the RIGHT, standing for the two outputs of
the split. Sources: fetch_real.py.

The narration is Brazilian Portuguese (the owner's language); everything
else in this repository is English.
"""

import os
import subprocess
import sys
import tempfile
import warnings
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import timbre as tb           # noqa: E402
import suboct_v4 as v4        # noqa: E402
import real                   # noqa: E402
from suboct import suboct, FS   # noqa: E402
from render import src        # noqa: E402

VOICE = "Luciana"
GAP = 0.4            # seconds of silence around each announcement

V4 = lambda x: v4.suboct(x)
V5 = lambda x: suboct(x)


def like(y, ref):
    """y at the RMS of ref."""
    return y * np.sqrt(np.mean(ref ** 2) / (np.mean(y ** 2) + 1e-20))


def cut(y, t0, t1):
    """y[t0:t1] with 30 ms fades."""
    y = y[int(t0 * FS):int(t1 * FS)].copy()
    nf = int(0.03 * FS)
    y[:nf] *= np.linspace(0, 1, nf)
    y[-nf:] *= np.linspace(1, 0, nf)
    return y


def speak(text, tmp):
    aiff, wav = os.path.join(tmp, "s.aiff"), os.path.join(tmp, "s.wav")
    subprocess.run(["say", "-v", VOICE, "-r", "200", "-o", aiff, text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@48000", "-c", "1", aiff, wav], check=True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")            # afconvert adds a chunk scipy does not know
        fs, d = wavfile.read(wav)
    assert fs == FS
    d = d.astype(np.float64) / 32768.0
    return d * (10 ** (-24.0 / 20) / (np.sqrt(np.mean(d ** 2)) + 1e-9))     # every announcement at -24 dBFS RMS


def takes():
    """(announcement, left, right)."""
    ch, rock, low, lowb, a_str = src("chords_E"), src("rock_A"), src("low_strings_E"), src("low_strings_Eb"), src("A_string")
    bossa, comp = src("bossa_Eb"), src("comp_Bb")
    up_e, up_a = real.bass("Bass.pizz.mf.sulE.E1B1.wav"), real.bass("Bass.pizz.mf.sulA.A1B1.wav")
    e0, e1 = real.note_spans(up_e)[0]
    a0, a1 = real.note_spans(up_a)[0]
    mono = lambda text, y: (text, y, y)

    def pair(name, x, t0, t1):
        """The same bars, v4 (set to the RMS of v5) and then v5."""
        new = cut(V5(x), t0, t1)
        return [mono(name + " Versão quatro.", like(cut(V4(x), t0, t1), new)), mono("Versão cinco.", new)]

    ours_e, old_e = cut(V5(low), 3.50, 5.35), cut(V4(low), 3.50, 5.35)
    ours_a = cut(V5(a_str), 0.05, 1.75)
    return [
        mono("Baixo acústico de verdade, nota mi.", like(cut(up_e, e0, min(e1, e0 + 2.2)), ours_e)),
        mono("O nosso, mesma nota, versão cinco.", ours_e),
        mono("Versão quatro.", like(old_e, ours_e)),
        mono("De verdade, nota lá.", like(cut(up_a, a0, min(a1, a0 + 2.0)), ours_a)),
        mono("O nosso, versão cinco.", ours_a),
        *pair("Cordas graves.", low, 0.0, 5.3),
        *pair("Batida rápida.", rock, 1.3, 6.3),
        *pair("Bossa nova.", bossa, 8.5, 13.5),
        # these bars have notes at 209-229 Hz, over the default Range of 200 Hz
        mono("Versão cinco, com alcance até duzentos e cinquenta hertz.", cut(suboct(bossa, range_hz=250.0), 8.5, 13.5)),
        *pair("Acordes, levada lenta.", comp, 0.0, 5.0),
        ("Violão na esquerda, baixo na direita. Acordes.", cut(ch, 3.3, 10.3), cut(V5(ch), 3.3, 10.3)),
        ("Linha nas cordas graves.", cut(lowb, 0.0, 6.5), cut(V5(lowb), 0.0, 6.5)),
    ]


def main(out):
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp()
    lst = takes()
    peak = max(max(np.max(np.abs(l)), np.max(np.abs(r))) for _, l, r in lst)
    gain = 0.89 / peak                      # one gain for everything: level differences are real
    print(f"common gain {20 * np.log10(gain):+.1f} dB")
    gap = np.zeros(int(GAP * FS))
    left, right = [gap], [gap]
    index, pos = [], GAP                    # (start of the announcement, start of the sound, end, text)
    for text, l, r in lst:
        for tag, y in (("L", l), ("R", r)) if l is not r else (("LR", l),):
            y = y * gain
            n = int(0.5 * FS)
            quiet = min(10 * np.log10(np.mean(y[i:i + n] ** 2) + 1e-20) for i in range(0, len(y) - n, n // 2))
            print(f"   {text[:44]:44s} {tag:2s} {len(y) / FS:5.2f} s  peak {20 * np.log10(np.max(np.abs(y))):+6.1f} dBFS  rms {10 * np.log10(np.mean(y ** 2)):6.1f}"
                  f"  100 Hz-2 kHz {tb.band_db(y, 100, 2000):6.1f}  quietest 0.5 s {quiet:6.1f}")
        s = speak(text, tmp)
        t_snd = pos + len(s) / FS + GAP
        index.append((pos, t_snd, t_snd + len(l) / FS, text))
        pos = t_snd + len(l) / FS + GAP
        left += [s, gap, l * gain, gap]
        right += [s, gap, r * gain, gap]
    y = np.stack([np.concatenate(left), np.concatenate(right)], axis=1)
    print(f"   total {len(y) / FS:.1f} s, peak {20 * np.log10(np.max(np.abs(y))):+.1f} dBFS")
    assert len(y) / FS <= 150.0, "the tour must stay short"
    assert np.max(np.abs(y)) < 0.999
    wav = os.path.join(tmp, "out.wav")
    wavfile.write(wav, FS, np.round(y * 32767).astype(np.int16))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", wav, os.path.join(out, "emulador-de-baixo-v5.m4a")], check=True)
    mmss = lambda t: f"{int(t) // 60}:{t % 60:04.1f}"
    with open(os.path.join(out, "times.txt"), "w") as fh:
        for a, b, c, text in index:
            fh.write(f"{mmss(a)}  sound {mmss(b)}-{mmss(c)}  {text}\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "tour"))
