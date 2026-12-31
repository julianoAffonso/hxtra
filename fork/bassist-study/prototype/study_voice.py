"""
The additive voice table of experiment A: harmonic amplitudes 1..20 of a real electric bass (FreePats Yamaha RBX, CC0), at
four ages after the stroke, averaged over the notes E1..C2 (midi 28-36). Offline analysis; the result is a 4 x 20 table
(80 words) that the block would hold as constants, interpolated in dB between the ages.
    python -I study_voice.py [finger|pick]   prints the table as Python
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study_lib as L

AGES = (0.0, 0.03, 0.10, 0.30)      # seconds after the attack; each measured in an 60 ms window starting there
NH = 20

def table(kind="finger"):
    lib = L.ElectricLibrary(kind)
    rows = []
    for m in range(28, 37):
        y = lib.notes[m]
        f1 = L.midi_hz(m) * 1.0
        # the sample's true f1 (the notes are tuned a few cents off): refine
        f1 = L.refine(y[2400:2400 + 24000], f1)
        r = []
        for a in AGES:
            lv = L.partial_levels(y, f1, a + 0.002, a + 0.062, nh=NH)          # dB, 60 ms window
            r.append(lv)
        rows.append(r)
    A = np.array(rows)                       # notes x ages x harmonics, dB
    T = np.median(A, axis=0)                 # median over notes, per harmonic number
    T = T - T[2].max()                       # re the strongest harmonic at 100 ms
    return T

if __name__ == "__main__":
    kind = sys.argv[1] if len(sys.argv) > 1 else "finger"
    T = table(kind)
    np.set_printoptions(precision=1, suppress=True, linewidth=200)
    print("AGES =", AGES)
    print("TABLE_DB =", np.round(T, 1).tolist())
