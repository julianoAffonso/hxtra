import os,sys,warnings,ctypes
warnings.simplefilter("ignore")
H=os.path.expanduser('~/Desktop/hxtra/local/bassist-refine'); W=os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct'); sys.path.insert(0,W)
import numpy as np, track as T, study_events as E
TUNE=['00_Rock3-117-Bb_comp','00_SS1-68-E_comp','01_SS3-84-Bb_comp','00_SS2-107-Ab_comp','00_BN1-129-Eb_comp']
HELD=['00_Rock1-130-A_comp','01_Rock2-142-D_comp','02_Rock1-90-C#_comp','00_BN3-154-E_comp']
SEEN={'00_Rock3-117-Bb_comp':['s6_rock117'],'00_SS1-68-E_comp':['chords_E'],'01_SS3-84-Bb_comp':['comp_Bb'],'00_SS2-107-Ab_comp':['s6_ss107'],'00_BN1-129-Eb_comp':['bossa_Eb'],
 '00_Rock1-130-A_comp':['rock_A'],'01_Rock2-142-D_comp':['s6_rock142'],'02_Rock1-90-C#_comp':['s6_rock90'],'00_BN3-154-E_comp':['bossa_E']}
def keys(recs,ext=True):
    k=['new:'+r for r in recs]
    for r in recs:
        for s in SEEN[r]:
            if ext or s=='chords_E': k.append('seen:'+s)
    return k
