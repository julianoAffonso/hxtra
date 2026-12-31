"""
Render the listening files of version 5 (bass alone). Run:
    python -I render.py [output directory]
(default: wav/ next to this file, which git ignores). Writes NN_*.wav, 48 kHz
mono 16 bit, one common gain. The real-guitar files need the recordings
fetched by fetch_real.py.
"""

import os
import sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import signals as sg          # noqa: E402
import real                   # noqa: E402
import suboct_v2 as v2        # noqa: E402
import suboct_v3 as v3        # noqa: E402
import suboct_v4 as v4        # noqa: E402
import suboct as so           # noqa: E402
from suboct import suboct, FS   # noqa: E402

REAL = {
    "chords_E": ("00_SS1-68-E_comp", None, 0, 18),
    "rock_A": ("00_Rock1-130-A_comp", None, 0, 14),
    "bossa_Eb": ("00_BN1-129-Eb_comp", None, 0, 14),
    "bossa_E": ("00_BN3-154-E_comp", None, 0, 14),
    "comp_Bb": ("01_SS3-84-Bb_comp", None, 0, 16),
    "low_strings_E": ("00_SS1-68-E_comp", (0, 1), 0, 18),
    "low_strings_Eb": ("00_BN1-129-Eb_comp", (0, 1), 0, 14),
    "A_string": ("00_Rock1-130-A_comp", (1,), 6.8, 8.7),
}
_cache = {}


def src(name):
    """A real take by its key in REAL, or a synthesized one ("synth:material[:12]")."""
    if name not in _cache:
        if name.startswith("synth:"):
            parts = name.split(":")
            x, _ = sg.make(parts[1], len(parts) > 2)
            x = x * (0.6 / np.max(np.abs(x)))
        else:
            tr, which, t0, t1 = REAL[name]
            x = real.mix(tr, t0, t1) if which is None else real.strings(tr, which, t0, t1)
        _cache[name] = x
    return _cache[name]


V2C = lambda x: v2.suboct(x, tracking="precise", voicing="upright", dry_db=None)
V2A = lambda x: v2.suboct(x, tracking="precise", voicing="finger", dry_db=None)

FILES = []
n = 1
for key in [q for q in REAL if q != "A_string"]:
    FILES += [(n, f"real_{key}_guitar", key, None),
              (n + 1, f"real_{key}_v3", key, lambda x: v3.suboct(x, mix=1.0)),
              (n + 2, f"real_{key}_v4", key, lambda x: v4.suboct(x)),
              (n + 3, f"real_{key}_v5", key, lambda x: suboct(x))]
    n += 4
FILES += [(30 + i, f"voice_{vo}_low_strings_E", "low_strings_E", lambda x, vo=vo: suboct(x, voice=vo))
          for i, vo in enumerate(so.VOICE_LIST)]
FILES += [(35 + i, f"voice_{vo}_chords_E", "chords_E", lambda x, vo=vo: suboct(x, voice=vo))
          for i, vo in enumerate(so.VOICE_LIST)]
FILES += [(40 + i, f"tone_{int(10 * t):02d}_low_strings_E", "low_strings_E", lambda x, t=t: suboct(x, tone=t))
          for i, t in enumerate((0.0, 0.25, 0.5, 0.75, 1.0))]
FILES += [(46, "voice_from_static_table_low_strings_E", "low_strings_E", lambda x: suboct(x, borrow=False)),
          (47, "voice_from_brightness_follower_low_strings_E", "low_strings_E", lambda x: suboct(x, borrow="follower")),
          (48, "range_250_chords_E", "chords_E", lambda x: suboct(x, range_hz=250.0))]
FILES += [(52 + i, f"poly_{int(10 * q):02d}_chords_E", "chords_E", lambda x, q=q: suboct(x, poly=q))
          for i, q in enumerate((0.0, 0.25, 0.5, 1.0))]
FILES += [(56 + i, f"poly_{int(10 * q):02d}_rock_A", "rock_A", lambda x, q=q: suboct(x, poly=q))
          for i, q in enumerate((0.0, 0.25, 0.5, 1.0))]
FILES += [
    (60, "drive_3_low_strings_E", "low_strings_E", lambda x: suboct(x, drive=0.3)),
    (62, "amp_cab_off_low_strings_E", "low_strings_E", lambda x: suboct(x, amp_on=False, cab_on=False)),
    (70, "synth_bass_line_guitar", "synth:bass_line", None),
    (71, "synth_bass_line_v4", "synth:bass_line", lambda x: v4.suboct(x)),
    (72, "synth_bass_line_v5", "synth:bass_line", lambda x: suboct(x)),
    (75, "synth_12str_chords_guitar", "synth:open_chords:12", None),
    (77, "synth_12str_chords_v5", "synth:open_chords:12", lambda x: suboct(x)),
    (79, "synth_12str_fast_strum_v5", "synth:fast_strum:12", lambda x: suboct(x)),
]


def main(out):
    os.makedirs(out, exist_ok=True)
    rendered = [(num, name, src(key) if fx is None else fx(src(key))) for num, name, key, fx in FILES]
    peak = max(np.max(np.abs(y)) for _, _, y in rendered)
    gain = 0.89 / peak
    print(f"common gain {20 * np.log10(gain):+.1f} dB (largest peak before gain {20 * np.log10(peak):+.1f} dBFS)")
    for num, name, y in rendered:
        wavfile.write(os.path.join(out, f"{num:02d}_{name}.wav"), FS, np.round(y * gain * 32767).astype(np.int16))
        rms = 20 * np.log10(np.sqrt(np.mean((y * gain) ** 2)) + 1e-12)
        print(f"{num:02d}_{name}.wav  {len(y) / FS:5.1f} s  rms {rms:6.1f} dBFS  peak {20 * np.log10(np.max(np.abs(y * gain))):+5.1f} dBFS")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "wav"))
