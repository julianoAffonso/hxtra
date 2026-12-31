import os,sys; sys.path.insert(0,os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct'))
import numpy as np
import block_c as _B
from voices import VOICE, FS, FD, smooth
def bass(x,voice,pre=None,dbg=None,**k):
    y=_B.bass(x,voice,dbg=dbg,**k)
    if dbg is not None: dbg["jump"]=np.zeros(len(dbg["f0"]))
    return y
