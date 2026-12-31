"""python -I pickups.py: harmonic levels of a Jazz Bass and a Hofner 500/1, from the Precision's by the difference their pickups' places make.

A pickup at the fraction p of the string (from the bridge) hears harmonic k as sin(k pi p); two pickups add with their signs. Places, from
the bassic.de table at agschaid.github.io/pickup-position-db (cm from the 12th fret): Precision E/A 28.2 of 34", Jazz 27.7 and 36.8 of 34",
Hofner 500/1 neck 23.5 of 30" (its bridge figure, 39.4, lies beyond the bridge: not used). Fretted, the string is shorter and p grows."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from voices import VOICE
p = lambda cm, inch: (inch * 2.54 / 2 - cm) / (inch * 2.54)
P, JN, JB, HN = p(28.2, 34), p(27.7, 34), p(36.8, 34), p(23.5, 30)
k = np.arange(1, 11)
def heard(places, stretch, level=(1.0, 1.0)):
    """Mean power over a few frets around `stretch`, so no harmonic falls into a perfect hole (fingers and strings vary)."""
    return np.sqrt(np.mean([sum(g * np.sin(k * np.pi * q * s) for q, g in zip(places, level)) ** 2 for s in stretch * np.linspace(0.9, 1.15, 9)], axis=0) + 0.004)
def shape(base, places, stretch, tilt=0.0, f=41.0, corner=300.0, level=(1.0, 1.0)):
    d = 20 * np.log10(heard(places, stretch, level) / heard([P], stretch)); d = np.clip(d - d[0], -9, 9)
    v = np.array(base, float) + d - tilt * np.log2(np.maximum(k * f / corner, 1.0)); return [int(q) for q in np.round(v - v.max())]
if __name__ == "__main__":
    b = VOICE["precision"]; print("places from the bridge", [round(q, 3) for q in (P, JN, JB, HN)])
    for n, pl, t, g in (("jazz", [JN, JB], -2.0, (0.45, 1.0)), ("hofner", [HN], 7.0, (1.0,))):      # Jazz: bridge pickup up, neck half down
        print(n, "lo", shape(b["lo"], pl, 1.1, t, 41.0, level=g), "hi", shape(b["hi"], pl, 1.4, t, 82.0, level=g))
